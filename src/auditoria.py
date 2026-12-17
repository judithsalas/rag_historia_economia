"""Paso 6: puntuar a mano, y a ciegas, las respuestas de una pasada de la batería.

Uso:
    python src/auditoria.py                abre en http://localhost:8001 la página para puntuar
    python src/auditoria.py --resultado    cuenta las notas y dice de qué modelo era cada respuesta
    python src/auditoria.py --quien modelo --resultado    lo mismo con las notas que puso un modelo de lenguaje

El programa ya sabe si una respuesta cita, si se abstiene o cuánto tarda. No sabe si lo que
dice es verdad: eso hay que leerlo. Se usan los cuatro criterios del enunciado
(exactitud, fidelidad, relevancia y completitud) con la escala de la guía: 0 incorrecto o
ausente, 1 parcial, 2 correcto.

Qué se puntúa: POR_GRUPO preguntas de cada grupo, al azar con semilla, entre las que los dos
modelos contestan con texto. Así cada pregunta compara dos respuestas a lo mismo. Las
abstenciones no se puntúan aquí: ya las cuenta 6_evaluar.py. Por eso las notas dicen cómo son
las respuestas que se dan, no cuántas veces se responde.

A ciegas: las respuestas se llaman A y B, en un orden al azar en cada pregunta, y la página no
recibe el nombre del modelo. La longitud puede delatarlo: es un límite conocido.

Las notas se guardan al pulsarlas en evaluation/auditoria_<pasada>.csv, sin el modelo. Cada fila
lleva la huella de su respuesta: si la respuesta cambia, sus notas dejan de valer y el script para.
Con --resultado se escribe evaluation/auditoria_<pasada>_resultado.csv, con el modelo.

Las notas de una persona y las de un modelo de lenguaje no valen lo mismo, así que no comparten hoja: las de un
modelo van en evaluation/auditoria_<pasada>_por_modelo.csv y se cuentan con --quien modelo.
"""

import argparse
import csv
import hashlib
import json
import os
import random
import re
import sys
import threading

import uvicorn
from starlette.applications import Starlette
from starlette.responses import FileResponse, JSONResponse
from starlette.routing import Mount, Route
from starlette.staticfiles import StaticFiles

import clio
from muestra_clio import RAIZ, leer_padres

PASADA = "segunda"
POR_GRUPO = 4
SEMILLA = 20261217
CRITERIOS = ("exactitud", "fidelidad", "relevancia", "completitud")
COLUMNAS = ["pregunta", "letra", "huella", *CRITERIOS, "observaciones"]
MAX_OBSERVACIONES = 2000
PUERTO = 8001
BATERIA = RAIZ / "evaluation" / "preguntas_control.csv"
GUARDANDO = threading.Lock()
CITA = re.compile(r"\[\d+\]")


def rutas(pasada, quien="persona"):
    """Las respuestas de una pasada, la hoja de notas de quien puntúa y la hoja con su resultado."""
    hoja = f"auditoria_{pasada}" + ("_por_modelo" if quien == "modelo" else "")
    return (RAIZ / "data" / "processed" / f"06_respuestas_{pasada}.jsonl",
            RAIZ / "evaluation" / f"{hoja}.csv", RAIZ / "evaluation" / f"{hoja}_resultado.csv")


def leer_csv(ruta):
    with ruta.open(encoding="utf-8-sig", newline="") as fichero:
        return list(csv.DictReader(fichero))


def escribir_csv(ruta, columnas, filas):
    """Escribe en un fichero aparte y lo cambia de golpe: un corte a medias no estropea las notas."""
    provisional = ruta.with_suffix(".tmp")
    with provisional.open("w", encoding="utf-8-sig", newline="") as fichero:
        escritor = csv.DictWriter(fichero, columnas, lineterminator="\n")
        escritor.writeheader()
        escritor.writerows(filas)
    os.replace(provisional, ruta)


def huella(respuesta):
    return hashlib.sha1(respuesta.encode("utf-8")).hexdigest()[:12]


def elegir(respuestas, bateria):
    """Las preguntas que se puntúan y, en cada una, qué respuesta es la A y cuál la B.

    Devuelve [(fila de la batería, {letra: respuesta})]. Se quedan fuera las que no tienen respuesta en la
    base: ahí lo correcto es abstenerse, y eso ya está medido.
    """
    de = {}
    for respuesta in respuestas:
        if respuesta["llamada"] and not respuesta["abstencion"] and CITA.search(partes_de(respuesta["respuesta"])[0]):
            de.setdefault(respuesta["id"], {})[respuesta["modelo_pedido"]] = respuesta
    modelos = {modelo for suyas in de.values() for modelo in suyas}
    azar = random.Random(SEMILLA)
    elegidas = []
    for grupo in dict.fromkeys(fila["grupo"] for fila in bateria):
        posibles = [fila for fila in bateria if fila["grupo"] == grupo and fila["tipo"] != "sin_respuesta"
                    and set(de.get(fila["id"], {})) == modelos]
        elegidas += sorted(azar.sample(posibles, min(POR_GRUPO, len(posibles))), key=bateria.index)
    parejas = []
    for fila in elegidas:
        orden = sorted(modelos)
        azar.shuffle(orden)
        parejas.append((fila, {letra: de[fila["id"]][modelo] for letra, modelo in zip("AB", orden)}))
    return parejas


def partes_de(respuesta):
    """El texto que escribió el modelo, las cifras que añadió el programa y las referencias."""
    texto, _, referencias = respuesta.partition("\n\nReferencias:\n")
    texto, hay, cifras = texto.partition("Cifras (")
    return texto.strip(), (hay + cifras).strip(), referencias.split("\n")


def para_la_pagina(parejas, padres):
    """Lo que ve quien puntúa. El nombre del modelo no sale de aquí."""
    preguntas = []
    for numero, (fila, suyas) in enumerate(parejas, start=1):
        respuestas = []
        for letra, respuesta in suyas.items():
            texto, cifras, referencias = partes_de(respuesta["respuesta"])
            evidencias = [{"n": evidencia["n"], "titulo": evidencia["titulo"], "lugar": evidencia["lugar"], "url": evidencia["url"],
                           "texto": padres[evidencia["id_padre"]]["texto"]}
                          for evidencia in respuesta["evidencias"] if evidencia["citada"]]
            respuestas.append({"letra": letra, "texto": texto, "cifras": cifras, "evidencias": evidencias,
                               "referencias": [linea for linea in referencias if "— serie " in linea]})
        preguntas.append({"numero": numero, "id": fila["id"], "pregunta": fila["pregunta"],
                          "esperada": fila["respuesta_esperada"], "respuestas": respuestas})
    return preguntas


def leer_notas(ruta, parejas):
    """Las notas guardadas: (pregunta, letra) → fila. Las que faltan salen vacías."""
    notas = {(fila["id"], letra): {"pregunta": fila["id"], "letra": letra, "huella": huella(respuesta["respuesta"]),
                                   **dict.fromkeys(CRITERIOS, ""), "observaciones": ""}
             for fila, suyas in parejas for letra, respuesta in suyas.items()}
    if not ruta.exists():
        return notas
    for fila in leer_csv(ruta):
        clave = fila["pregunta"], fila["letra"]
        if clave not in notas or fila["huella"] != notas[clave]["huella"]:
            sys.exit(f"{ruta.name} tiene notas de una respuesta que ya no es la misma ({' '.join(clave)}). "
                     f"Guarda ese fichero con otro nombre y vuelve a empezar.")
        if any(fila[criterio] not in ("", "0", "1", "2") for criterio in CRITERIOS):
            sys.exit(f"{ruta.name}: las notas de {' '.join(clave)} tienen que ser 0, 1 o 2.")
        notas[clave] = {columna: fila[columna] for columna in COLUMNAS}
    return notas


def aplicacion_de(preguntas, notas, ruta):
    """La página y la dirección a la que envía cada nota."""
    async def datos(peticion):
        return JSONResponse({"preguntas": preguntas, "criterios": CRITERIOS, "notas": list(notas.values())})

    async def anotar(peticion):
        # Solo JSON: un formulario de otra página web no puede enviar este tipo de contenido sin permiso.
        if not peticion.headers.get("content-type", "").startswith("application/json"):
            return JSONResponse({"error": "La nota se envía como JSON."}, status_code=415)
        try:
            nota = await peticion.json()
            fila, campo, valor = notas[(nota["pregunta"], nota["letra"])], nota["campo"], str(nota["valor"])
        except (ValueError, KeyError, TypeError):
            return JSONResponse({"error": "Esa nota no es de ninguna respuesta."}, status_code=400)
        if not (campo in CRITERIOS and valor in ("0", "1", "2") or campo == "observaciones" and len(valor) <= MAX_OBSERVACIONES):
            return JSONResponse({"error": "La nota tiene que ser 0, 1 o 2."}, status_code=400)
        with GUARDANDO:
            fila[campo] = valor
            escribir_csv(ruta, COLUMNAS, notas.values())
        return JSONResponse({"guardada": True})

    return Starlette(routes=[
        Route("/", lambda peticion: FileResponse(RAIZ / "src" / "auditoria.html", headers={"Cache-Control": "no-cache"})),
        Route("/api/datos", datos),
        Route("/api/nota", anotar, methods=["POST"]),
        Mount("/web", StaticFiles(directory=RAIZ / "web")),
    ])


def resumir(parejas, notas):
    """Filas con el modelo de cada respuesta, y por modelo la media de cada criterio. Para si falta alguna nota."""
    faltan = [f"{pregunta} {letra}" for (pregunta, letra), fila in notas.items() if "" in (fila[criterio] for criterio in CRITERIOS)]
    if faltan:
        sys.exit(f"Faltan notas en {len(faltan)} de {len(notas)} respuestas: {', '.join(faltan)}.")
    filas = [{**notas[(fila["id"], letra)], "grupo": fila["grupo"], "modelo": clio.etiqueta(respuesta["modelo_pedido"])}
             for fila, suyas in parejas for letra, respuesta in suyas.items()]
    medias = {}
    for modelo in sorted({fila["modelo"] for fila in filas}):
        suyas = [fila for fila in filas if fila["modelo"] == modelo]
        medias[modelo] = {criterio: sum(int(fila[criterio]) for fila in suyas) / len(suyas) for criterio in CRITERIOS}
    return filas, medias


def comparar(filas):
    """En cuántas preguntas suma más cada modelo, y en cuántas empatan."""
    sumas = {}
    for fila in filas:
        sumas.setdefault(fila["pregunta"], {})[fila["modelo"]] = sum(int(fila[criterio]) for criterio in CRITERIOS)
    gana = dict.fromkeys([*sorted({fila["modelo"] for fila in filas}), "empate"], 0)
    for suyas in sumas.values():
        mejor = max(suyas.values())
        primeros = [modelo for modelo, suma in suyas.items() if suma == mejor]
        gana[primeros[0] if len(primeros) == 1 else "empate"] += 1
    return gana


def main():
    lector = argparse.ArgumentParser(description="Puntuar a mano las respuestas de una pasada.")
    lector.add_argument("--pasada", default=PASADA, help=f"nombre de la pasada (por defecto, {PASADA})")
    lector.add_argument("--quien", choices=("persona", "modelo"), default="persona", help="de quién son las notas")
    lector.add_argument("--resultado", action="store_true", help="cuenta las notas en vez de abrir la página")
    lector.add_argument("--puerto", type=int, default=PUERTO, help=f"puerto en el que escucha (por defecto, {PUERTO})")
    opciones = lector.parse_args()
    de_respuestas, de_notas, de_resultado = rutas(opciones.pasada, opciones.quien)
    if not de_respuestas.exists():
        sys.exit(f"Falta {de_respuestas.relative_to(RAIZ)}: ejecuta antes src/6_evaluar.py --pasada {opciones.pasada}.")
    respuestas = [json.loads(linea) for linea in de_respuestas.read_text(encoding="utf-8").splitlines()]
    parejas = elegir(respuestas, leer_csv(BATERIA))
    notas = leer_notas(de_notas, parejas)

    if opciones.resultado:
        filas, medias = resumir(parejas, notas)
        escribir_csv(de_resultado, ["modelo", "grupo", *COLUMNAS], filas)
        print(f"{'modelo':<20}" + "".join(f"{criterio:>13}" for criterio in CRITERIOS) + "   (media de 0 a 2)")
        for modelo, suyas in medias.items():
            print(f"{modelo:<20}" + "".join(f"{suyas[criterio]:>13.2f}" for criterio in CRITERIOS))
        print("\nPreguntas en las que suma más: " + ", ".join(f"{quien} {cuantas}" for quien, cuantas in comparar(filas).items()))
        print(f"\nEscrito {de_resultado.relative_to(RAIZ)}")
        return
    preguntas = para_la_pagina(parejas, {padre["id_padre"]: padre for padre in leer_padres()})
    print(f"{len(preguntas)} preguntas con dos respuestas cada una. Abre http://localhost:{opciones.puerto} (Ctrl+C para parar).\n"
          f"Las notas se guardan solas en {de_notas.relative_to(RAIZ)}.")
    uvicorn.run(aplicacion_de(preguntas, notas, de_notas), host="127.0.0.1", port=opciones.puerto, log_level="warning")


if __name__ == "__main__":
    main()
