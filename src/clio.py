"""Clío ordena un padre: la llamada al modelo del Paso 2 y sus comprobaciones.

Lo usan el script que compara modelos y el que procesa todo el corpus.

Uso, para ver lo que un modelo devuelve con un padre:
    python src/clio.py <id_padre>             con el modelo MODELO
    python src/clio.py <id_padre> <modelo>    con otro modelo de Ollama

Del id basta el principio, si no hay otro padre que empiece igual.
"""

import hashlib
import json
import re
import sys
import time

import jsonschema
import ollama

import prompts
from muestra_clio import leer_padres

MODELO = "llama3.2:3b"  # provisional: el de pruebas, hasta que la comparación elija uno
SEMILLA = 20261215      # con temperatura 0.1 y sin semilla, dos llamadas iguales no dan lo mismo
CONTEXTO = 4096         # tokens que el modelo ve de una vez: prompt y respuesta juntos
MAX_SALIDA = 2048       # tope de la respuesta: corta a un modelo que se queda repitiendo
EN_MEMORIA = "10m"      # tiempo que Ollama mantiene cargado el modelo tras una llamada

NUMERO = re.compile(r"\d+(?:[.,]\d+)*")
PALABRA = re.compile(r"[a-záéíóúüñ]+")
# Palabras muy frecuentes que solo existen en uno de los dos idiomas
SOLO_ES = {"el", "los", "las", "del", "que", "y", "en", "un", "una", "por", "con", "para", "se", "su"}
SOLO_EN = {"the", "of", "and", "to", "in", "that", "for", "with", "was", "were", "by", "on", "is", "which"}


class RespuestaInvalida(Exception):
    """El modelo ha contestado, pero su respuesta no sirve."""


def montar_prompt(padre):
    return prompts.PROMPT_ORGANIZAR_CHUNK.format(cabecera=prompts.cabecera(padre), texto=padre["texto"])


def opciones():
    return {"temperature": prompts.TEMPERATURA, "seed": SEMILLA, "num_ctx": CONTEXTO, "num_predict": MAX_SALIDA}


def huella(padre):
    """Identifica lo que se le pide al modelo para un padre.

    Cambia si cambian el prompt, el texto del padre, el esquema o las opciones: una
    respuesta guardada con otra huella ya no vale como «hecha».
    """
    pedido = json.dumps([montar_prompt(padre), prompts.ESQUEMA_CHUNK, opciones()], ensure_ascii=False, sort_keys=True)
    return hashlib.sha1(pedido.encode("utf-8")).hexdigest()[:16]


def organizar(padre, modelo=MODELO):
    """Pide al modelo los seis campos de un padre.

    Devuelve (datos, tecnica): los seis campos, ya comprobados, y cuánto ha costado.
    Lanza RespuestaInvalida si la respuesta se corta, no es JSON o no cumple el esquema.
    """
    inicio = time.perf_counter()
    respuesta = ollama.chat(
        model=modelo,
        messages=[{"role": "user", "content": montar_prompt(padre)}],
        format=prompts.ESQUEMA_CHUNK,
        options=opciones(),
        think=False,
        keep_alive=EN_MEMORIA,
    )
    tecnica = {
        "modelo": modelo,
        "segundos": round(time.perf_counter() - inicio, 1),
        # Parte de esos segundos que Ollama ha gastado en cargar el modelo en memoria
        "segundos_carga": round((respuesta.get("load_duration") or 0) / 1e9, 1),
        "tokens_prompt": respuesta.get("prompt_eval_count") or 0,
        "tokens_salida": respuesta.get("eval_count") or 0,
    }
    if respuesta.get("done_reason") != "stop":
        raise RespuestaInvalida(f"respuesta cortada a los {tecnica['tokens_salida']} tokens "
                                f"(motivo: {respuesta.get('done_reason')})")
    if tecnica["tokens_prompt"] + tecnica["tokens_salida"] > CONTEXTO:
        raise RespuestaInvalida(f"prompt y respuesta suman {tecnica['tokens_prompt'] + tecnica['tokens_salida']} "
                                f"tokens y el contexto es de {CONTEXTO}: el modelo no ha visto todo el prompt")
    try:
        datos = json.loads(respuesta["message"]["content"])
    except json.JSONDecodeError as error:
        raise RespuestaInvalida(f"la respuesta no es JSON ({error})") from error
    comprobar(datos)
    return datos, tecnica


def comprobar(datos):
    """Lanza RespuestaInvalida si los datos no cumplen prompts.ESQUEMA_CHUNK."""
    try:
        jsonschema.validate(datos, prompts.ESQUEMA_CHUNK)
    except jsonschema.ValidationError as error:
        donde = "/".join(str(parte) for parte in error.absolute_path) or "raíz"
        raise RespuestaInvalida(f"no cumple el esquema en «{donde}»: {error.message}") from error


def en_una_linea(texto):
    return " ".join(texto.casefold().split())


def idioma_de(texto):
    """«es», «en» o «?»: cuál de los dos idiomas pone más palabras frecuentes."""
    palabras = PALABRA.findall(texto.casefold())
    es, en = (sum(palabra in lista for palabra in palabras) for lista in (SOLO_ES, SOLO_EN))
    return "es" if es > en else "en" if en > es else "?"


def medir(padre, datos):
    """Indicadores que se calculan sin leer: señales de alarma, no una nota.

    - entidades_literales: entidades que están tal cual en el fragmento.
    - cifras_ajenas: números del título, los resúmenes y los pares que no están ni en
      el fragmento ni en su cabecera. No ve los números escritos con letras.
    """
    fragmento = en_una_linea(padre["texto"])
    numeros_dados = set(NUMERO.findall(prompts.cabecera(padre) + " " + padre["texto"]))
    resumenes = datos["resumen_tecnico"] + " " + datos["resumen_didactico"]
    redactado = " ".join([datos["titulo_tema"], resumenes]
                         + [par["pregunta"] + " " + par["respuesta"] for par in datos["qa_pares"]])
    entidades = [en_una_linea(entidad) for entidad in datos["entidades_clave"]]
    return {
        "entidades": len(entidades),
        # Una entidad vacía no cuenta: la cadena vacía «está» en cualquier texto
        "entidades_literales": sum(bool(entidad) and entidad in fragmento for entidad in entidades),
        "cifras_ajenas": sorted(set(NUMERO.findall(redactado)) - numeros_dados),
        "idioma_resumenes": idioma_de(resumenes),
        "resumenes_vacios": sum(not datos[campo].strip() for campo in ("resumen_tecnico", "resumen_didactico")),
        "ecuaciones": len(datos["ecuaciones_relevantes"]),
        "pares": len(datos["qa_pares"]),
    }


def buscar_padre(principio):
    padres = [padre for padre in leer_padres() if padre["id_padre"].startswith(principio)]
    if len(padres) != 1:
        sys.exit(f"Hay {len(padres)} padres cuyo id empieza por «{principio}»: tiene que haber uno solo. "
                 "Los ids están en evaluation/muestra_clio.csv y en data/processed/01_padres*.json.")
    return padres[0]


def mostrar(padre, datos, tecnica):
    print(prompts.cabecera(padre))
    print(f"{padre['n_palabras']} palabras, idioma {padre['idioma']}, id {padre['id_padre']}")
    print("\nFragmento:")
    for linea in padre["texto"].split("\n"):
        print(f"    {linea}")
    print(f"\nRespuesta de {tecnica['modelo']} en {tecnica['segundos']} s "
          f"({tecnica['tokens_prompt']} tokens de prompt y {tecnica['tokens_salida']} de respuesta):")
    print(f"  titulo_tema: {datos['titulo_tema']}")
    print(f"  entidades_clave: {' | '.join(datos['entidades_clave'])}")
    print(f"  resumen_tecnico: {datos['resumen_tecnico']}")
    print(f"  resumen_didactico: {datos['resumen_didactico']}")
    print(f"  ecuaciones_relevantes: {datos['ecuaciones_relevantes']}")
    print("  qa_pares:")
    for par in datos["qa_pares"]:
        print(f"    - {par['pregunta']}\n      → {par['respuesta']}")
    print("\nIndicadores:")
    for nombre, valor in medir(padre, datos).items():
        print(f"  {nombre}: {valor}")


if __name__ == "__main__":
    if len(sys.argv) not in (2, 3):
        sys.exit(__doc__)
    padre = buscar_padre(sys.argv[1])
    modelo = sys.argv[2] if len(sys.argv) == 3 else MODELO
    try:
        datos, tecnica = organizar(padre, modelo)
    except RespuestaInvalida as error:
        sys.exit(f"{modelo} no ha dado una respuesta válida: {error}.")
    except ollama.ResponseError as error:
        sys.exit(f"Ollama ha rechazado la llamada: {error.error}. Los modelos instalados salen con «ollama list».")
    except ConnectionError:
        sys.exit("No hay respuesta de Ollama en http://localhost:11434: abre la aplicación y repite.")
    mostrar(padre, datos, tecnica)
