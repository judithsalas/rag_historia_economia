"""Paso 5: servidor local de la aplicación web.

Sirve la página de `web/` y responde las preguntas que la página le envía con el sistema
completo: las series, los documentos y el modelo que redacta, que se elige en la página entre
los de `consulta.MODELOS` (uno por la API y uno local). Solo escucha en este ordenador.
Cada respuesta queda apuntada en el registro de consultas (`registro.py`).

Uso:
    python src/5_servir.py                 y abrir http://localhost:8000 en el navegador
    python src/5_servir.py --puerto 8080   si el 8000 está ocupado

La página pide dos cosas:
    GET  /api/estado      qué modelos se pueden elegir y si ya está todo cargado
    POST /api/preguntar   {"pregunta": "...", "modelo": "..."}; la respuesta llega por líneas, un
                          objeto JSON en cada una: primero una por etapa (lo que
                          `consulta.responder` avisa) y al final la de etapa «respuesta» o la de
                          etapa «error». Sin «modelo», redacta `consulta.MODELO`.
    GET  /api/exportar    las últimas respuestas del registro, en una hoja de cálculo
"""

import argparse
import contextlib
import io
import json
import queue
import threading
from pathlib import Path

import anyio
import ollama
import uvicorn
from starlette.applications import Starlette
from starlette.responses import JSONResponse, Response, StreamingResponse
from starlette.routing import Mount, Route
from starlette.staticfiles import StaticFiles

import clio
import consulta
import prompts
import registro
import series
import troceado

RAIZ = Path(__file__).resolve().parent.parent
WEB = RAIZ / "web"
PUERTO = 8000
MAX_PREGUNTA = 600          # caracteres: se espera una pregunta, no un documento
TURNO = threading.Lock()    # una pregunta cada vez: el modelo local y la tarjeta gráfica son uno
ESTADO = {"listo": False}
EXCEL = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"


def preparar():
    """Carga lo que tarda (embeddings, colecciones, padres, índice de palabras y series).

    Se hace al arrancar y con el turno cogido: así la primera pregunta no paga la carga ni
    coincide con ella. El modelo local no se carga aquí (son unos 10 GB de memoria): si se
    elige, la primera pregunta tarda unos 3 s más.
    """
    with TURNO:
        consulta.recursos()
        consulta.indice_de_palabras()
        series.cargar()
        consulta.interpretar("¿Cuál fue el paro de España en 2013?")   # primer uso del modelo de embeddings
        ESTADO["listo"] = True


@contextlib.asynccontextmanager
async def al_arrancar(aplicacion):
    threading.Thread(target=preparar, daemon=True).start()
    yield


def mirar_modelo(modelo):
    """Ficha de un modelo para la página: cómo se llama, dónde corre y, si ahora no se puede usar, por qué.

    No gasta ni carga nada: del modelo de la API comprueba que están el paquete y la clave; del
    local, que Ollama responde y lo tiene descargado.
    """
    local = not clio.es_de_claude(modelo)
    motivo = ""
    try:
        if not local:
            clio.cliente_claude()   # no llama a la API
        elif modelo not in {instalado.model for instalado in ollama.list().models}:
            motivo = "Ollama no tiene descargado este modelo"
    except clio.FalloDelServicio as error:
        motivo = str(error)
    except (ollama.ResponseError, ConnectionError):
        motivo = "Ollama está cerrado"
    # «nombre» va dentro de una frase («Redactando con…»); «opcion» es el texto del desplegable
    nombre = clio.nombre_de(modelo)
    return {"id": modelo, "nombre": nombre if local else f"la {nombre}",
            "opcion": f"{nombre}, en este ordenador" if local else nombre, "local": local, "motivo": motivo}


def ficha_de(evidencia, citadas):
    """Una evidencia para la página: de dónde sale, cuánto se parece a la pregunta y, si se pasó al modelo, su texto.

    El texto va partido en tres: lo de antes, el fragmento por el que se encontró (la hija)
    y lo de después. Juntos son el padre entero, que es lo que recibe el modelo.
    """
    padre = evidencia["padre"]
    ficha = {"n": evidencia["n"], "similitud": evidencia["similitud"], "por_palabras": evidencia["por_palabras"],
             "valida": evidencia["valida"], "citada": evidencia["n"] in citadas,
             "titulo": padre["titulo"], "lugar": consulta.lugar_de(padre),
             "procedencia": consulta.procedencia_de(padre), "url": padre["url"]}
    if ficha["valida"]:
        texto = padre["texto"]
        principio, final = troceado.tramo_de_hija(texto, evidencia["n_hija"])
        ficha.update(antes=texto[:principio], fragmento=texto[principio:final], despues=texto[final:])
    return ficha


def para_la_pagina(resultado):
    """Lo que la página necesita de una respuesta, en tipos que caben en JSON."""
    llamada = resultado["llamada"]
    # «enviado»: el prompt tal como salió hacia el modelo, o None si no se llamó a ninguno.
    enviado = llamada and {"prompt": llamada["prompt"], "tokens_prompt": llamada.get("tokens_prompt"),
                           "tokens_salida": llamada.get("tokens_salida")}
    return {"respuesta": resultado["respuesta"], "abstencion": resultado["abstencion"],
            "tipo": resultado["lectura"]["tipo"], "modelo": resultado["modelo"],
            "segundos": resultado["segundos"], "motivo": resultado["motivo"],
            "evidencias": [ficha_de(evidencia, resultado["citadas"]) for evidencia in resultado["evidencias"]],
            "minimo": prompts.UMBRAL_SIMILITUD, "tablas": resultado["tablas"], "enviado": enviado}


def responder_avisando(pregunta, modelo, eventos):
    """Responde en un hilo aparte y deja en la cola cada etapa, el resultado y, al final, None."""
    try:
        with TURNO:
            resultado = consulta.responder(pregunta, modelo,
                                           avisar=lambda etapa, **datos: eventos.put({"etapa": etapa, **datos}))
            try:
                registro.apuntar(pregunta, resultado)
                sin_registrar = ""
            except OSError as error:
                # La respuesta se entrega igual, pero se dice: sin apunte no saldrá en la hoja de cálculo.
                sin_registrar = f"Esta respuesta no se ha podido guardar en el registro de consultas ({error})."
        eventos.put({"etapa": "respuesta", **para_la_pagina(resultado), "sin_registrar": sin_registrar})
    except clio.FalloDelServicio as error:
        eventos.put({"etapa": "error", "mensaje": f"No hay respuesta: {error}. "
                                                  f"Puedes elegir otro modelo y volver a preguntar."})
    except (ollama.ResponseError, ConnectionError) as error:
        eventos.put({"etapa": "error", "mensaje": f"Ollama no ha respondido ({error}). Comprueba que está abierto y "
                                                  f"que tiene el modelo {modelo}, o elige otro modelo, y vuelve a preguntar."})
    except Exception as error:   # la página tiene que enterarse de cualquier fallo: si no, se queda esperando
        eventos.put({"etapa": "error", "mensaje": f"No se ha podido responder: {type(error).__name__}: {error}"})
    finally:
        eventos.put(None)


async def estado(peticion):
    # Se mira en cada petición: si se abre Ollama con el servidor ya arrancado, basta recargar la página.
    modelos = [await anyio.to_thread.run_sync(mirar_modelo, modelo) for modelo in consulta.MODELOS]
    disponibles = [ficha["id"] for ficha in modelos if not ficha["motivo"]]
    registradas = len(await anyio.to_thread.run_sync(registro.leer))   # con alguna, la página ofrece exportarlas
    return JSONResponse({"modelo": disponibles[0] if disponibles else None, "modelos": modelos,
                         "registradas": registradas, **ESTADO})


async def exportar(peticion):
    """Las últimas respuestas del registro (`registro.ULTIMAS`) en una hoja de cálculo que se descarga."""
    apuntes = await anyio.to_thread.run_sync(registro.ultimas)
    if not apuntes:
        return JSONResponse({"error": "Todavía no hay ninguna respuesta en el registro."}, status_code=404)
    salida = io.BytesIO()
    registro.libro_de(apuntes).save(salida)
    return Response(salida.getvalue(), media_type=EXCEL,
                    headers={"Content-Disposition": 'attachment; filename="respuestas.xlsx"'})


async def preguntar(peticion):
    # Solo JSON: un formulario de otra página web no puede enviar este tipo de contenido sin permiso.
    if not peticion.headers.get("content-type", "").startswith("application/json"):
        return JSONResponse({"error": "La pregunta se envía como JSON."}, status_code=415)
    try:
        datos = await peticion.json()
    except ValueError:
        return JSONResponse({"error": "El cuerpo de la petición no es JSON."}, status_code=400)
    pregunta = " ".join(str(datos.get("pregunta", "")).split()) if isinstance(datos, dict) else ""
    if not pregunta:
        return JSONResponse({"error": "Escribe una pregunta."}, status_code=400)
    if len(pregunta) > MAX_PREGUNTA:
        return JSONResponse({"error": f"La pregunta tiene más de {MAX_PREGUNTA} caracteres."}, status_code=400)
    # El modelo llega de la página: solo vale uno de la lista, nunca un nombre cualquiera.
    modelo = datos.get("modelo") or consulta.MODELO
    if modelo not in consulta.MODELOS:
        return JSONResponse({"error": "Ese modelo no está entre los que ofrece la aplicación."}, status_code=400)

    eventos = queue.Queue()
    threading.Thread(target=responder_avisando, args=(pregunta, modelo, eventos), daemon=True).start()

    async def lineas():
        # `eventos.get` espera: se hace en otro hilo para no parar el servidor mientras tanto.
        while (evento := await anyio.to_thread.run_sync(eventos.get)) is not None:
            yield json.dumps(evento, ensure_ascii=False) + "\n"

    return StreamingResponse(lineas(), media_type="application/x-ndjson")


class Pagina(StaticFiles):
    """Los ficheros de web/. El navegador tiene que preguntar si han cambiado antes de usar su copia:
    si no, después de actualizar la página se seguía viendo la anterior."""

    async def get_response(self, path, scope):
        respuesta = await super().get_response(path, scope)
        respuesta.headers["Cache-Control"] = "no-cache"
        return respuesta


aplicacion = Starlette(lifespan=al_arrancar, routes=[
    Route("/api/estado", estado),
    Route("/api/preguntar", preguntar, methods=["POST"]),
    Route("/api/exportar", exportar),
    Mount("/", app=Pagina(directory=WEB, html=True)),   # lo demás son los ficheros de la página
])


def main():
    lector = argparse.ArgumentParser(description="Servidor local de la aplicación web.")
    lector.add_argument("--puerto", type=int, default=PUERTO, help=f"puerto en el que escucha (por defecto, {PUERTO})")
    puerto = lector.parse_args().puerto
    print(f"La memoria económica: abre http://localhost:{puerto} en el navegador (Ctrl+C para parar).")
    # 127.0.0.1: solo se puede entrar desde este ordenador, no desde la red.
    uvicorn.run(aplicacion, host="127.0.0.1", port=puerto, log_level="warning")


if __name__ == "__main__":
    main()
