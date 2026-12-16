"""Clío ordena un padre: la llamada al modelo del Paso 2 y sus comprobaciones.

Lo usan el script que compara modelos y el que procesa todo el corpus.

Uso, para ver lo que un modelo devuelve con un padre:
    python src/clio.py <id_padre>             con el modelo MODELO
    python src/clio.py <id_padre> <modelo>    con otro modelo: de Ollama, o de la API de Claude (claude-…)

Del id basta el principio, si no hay otro padre que empiece igual.

Un modelo cuyo nombre empieza por «claude-» se pide a la API de Claude, con la clave
API_CLAUDE de .env; cualquier otro, a Ollama en este ordenador.

Los modelos de la API de Claude no se nombran en el código: se distinguen por su tamaño
y el identificador de cada uno se lee de .env, que no va al repositorio (ver .env.example).
"""

import contextlib
import functools
import hashlib
import json
import re
import sys
import time

import jsonschema
import ollama
from dotenv import dotenv_values

import prompts
from muestra_clio import leer_padres
from troceado import RAIZ


def de_env(variable):
    """Valor de una variable de .env, o cadena vacía si no está. Solo se lee esa: la clave no pasa por aquí."""
    return dotenv_values(RAIZ / ".env").get(variable) or ""


SEMILLA = 20261215      # con temperatura 0.1 y sin semilla, dos llamadas iguales no dan lo mismo
CONTEXTO = 4096         # tokens que el modelo ve de una vez: prompt y respuesta juntos
MAX_SALIDA = 2048       # tope de la respuesta: corta a un modelo que se queda repitiendo
EN_MEMORIA = "10m"      # tiempo que Ollama mantiene cargado el modelo tras una llamada
# En la API de Claude no se pueden fijar la temperatura ni la semilla, ni quitar el razonamiento
MAX_SALIDA_CLAUDE = 8000  # tope de la respuesta, que allí incluye el razonamiento
ESFUERZO = "medium"       # cuánto razona: el valor por defecto del modelo mayor
# Los modelos de la API de Claude no se nombran en el código: aquí se distinguen por su tamaño
# y el identificador de cada uno se lee de .env, que no va al repositorio (ver .env.example).
DE_LA_API = {"mayor": de_env("MODELO_API_CLAUDE"),
             "intermedio": de_env("MODELO_API_CLAUDE_INTERMEDIO"),
             "menor": de_env("MODELO_API_CLAUDE_MENOR")}
# Dólares por millón de tokens de entrada y de salida, según la lista de precios de la
# API a 3 de noviembre de 2026. Se comprueban antes de una pasada larga.
POR_TAMANO = {"mayor": (4.0, 20.0), "intermedio": (2.0, 10.0), "menor": (0.10, 0.50)}
PRECIOS = {DE_LA_API[tamano]: precio for tamano, precio in POR_TAMANO.items() if DE_LA_API[tamano]}
REBAJA_LOTE = 0.5         # las peticiones enviadas en un lote cuestan la mitad
# El modelo que hace de Clío: el mayor de la API. Elegido con la comparación de siete modelos
# sobre la muestra (evaluation/comparacion_clio.csv): el único sin cifras señaladas y con el
# 99,9 % de las entidades copiadas tal cual. Es de pago; si en su lugar .env nombra un modelo
# de Ollama, todo se hace en local.
MODELO = DE_LA_API["mayor"]
SIN_MODELO = "Falta MODELO_API_CLAUDE en .env: es el identificador del modelo que hace de Clío (ver .env.example)."

NUMERO = re.compile(r"\d+(?:[.,]\d+)*")
PALABRA = re.compile(r"[a-záéíóúüñ]+")
# Palabras muy frecuentes que solo existen en uno de los dos idiomas
SOLO_ES = {"el", "los", "las", "del", "que", "y", "en", "un", "una", "por", "con", "para", "se", "su"}
SOLO_EN = {"the", "of", "and", "to", "in", "that", "for", "with", "was", "were", "by", "on", "is", "which"}


class RespuestaInvalida(Exception):
    """El modelo ha contestado, pero su respuesta no sirve."""


class FalloDelServicio(Exception):
    """No se ha podido preguntar al modelo: falta la clave o el paquete, no hay red, no hay saldo…"""


def es_de_claude(modelo):
    return modelo.startswith("claude-")


def etiqueta(modelo):
    """Nombre de un modelo en las tablas que van al repositorio: los de la API de Claude, por su tamaño."""
    if not es_de_claude(modelo):
        return modelo
    return "api-claude-" + next((tamano for tamano, suyo in DE_LA_API.items() if suyo == modelo), "otro")


def nombre_de(modelo):
    """Nombre de un modelo ante quien usa la aplicación: los de la API de Claude no se distinguen."""
    return "API de Claude" if es_de_claude(modelo) else modelo


def montar_prompt(padre):
    return prompts.PROMPT_ORGANIZAR_CHUNK.format(cabecera=prompts.cabecera(padre), texto=padre["texto"],
                                                 aviso_ingles=prompts.aviso_ingles(padre))


def opciones():
    return {"temperature": prompts.TEMPERATURA, "seed": SEMILLA, "num_ctx": CONTEXTO, "num_predict": MAX_SALIDA}


def opciones_claude():
    return {"max_tokens": MAX_SALIDA_CLAUDE, "effort": ESFUERZO}


def huella(padre, modelo=MODELO):
    """Identifica lo que se le pide a un modelo para un padre.

    Cambia si cambian el prompt, el texto del padre, el esquema o las opciones: una
    respuesta guardada con otra huella ya no vale como «hecha».
    """
    las_suyas = opciones_claude() if es_de_claude(modelo) else opciones()
    pedido = json.dumps([montar_prompt(padre), prompts.ESQUEMA_CHUNK, las_suyas], ensure_ascii=False, sort_keys=True)
    return hashlib.sha1(pedido.encode("utf-8")).hexdigest()[:16]


def pedir_a_ollama(padre, modelo):
    """Respuesta de un modelo local: (texto, por qué no vale o None, consumo)."""
    respuesta = ollama.chat(
        model=modelo,
        messages=[{"role": "user", "content": montar_prompt(padre)}],
        format=prompts.ESQUEMA_CHUNK,
        options=opciones(),
        think=False,
        keep_alive=EN_MEMORIA,
    )
    consumo = {
        # Parte de los segundos que Ollama ha gastado en cargar el modelo en memoria
        "segundos_carga": round((respuesta.get("load_duration") or 0) / 1e9, 1),
        "tokens_prompt": respuesta.get("prompt_eval_count") or 0,
        "tokens_salida": respuesta.get("eval_count") or 0,
    }
    pega = None
    if respuesta.get("done_reason") != "stop":
        pega = f"respuesta cortada a los {consumo['tokens_salida']} tokens (motivo: {respuesta.get('done_reason')})"
    elif consumo["tokens_prompt"] + consumo["tokens_salida"] > CONTEXTO:
        pega = (f"prompt y respuesta suman {consumo['tokens_prompt'] + consumo['tokens_salida']} tokens y el "
                f"contexto es de {CONTEXTO}: el modelo no ha visto todo el prompt")
    return respuesta["message"]["content"], pega, consumo


def esquema_cerrado(esquema):
    """Copia del esquema con «additionalProperties: false» en cada objeto: la API de Claude lo exige."""
    if isinstance(esquema, list):
        return [esquema_cerrado(parte) for parte in esquema]
    if not isinstance(esquema, dict):
        return esquema
    copia = {nombre: esquema_cerrado(parte) for nombre, parte in esquema.items()}
    if copia.get("type") == "object":
        copia["additionalProperties"] = False
    return copia


@functools.lru_cache
def cliente_claude():
    """Cliente de la API de Claude. La clave se lee de .env y se le pasa a él: no queda en ninguna variable global."""
    try:
        import anthropic
    except ImportError as error:
        raise FalloDelServicio("falta el paquete anthropic (se instala con «pip install anthropic»)") from error
    clave = dotenv_values(RAIZ / ".env").get("API_CLAUDE")
    if not clave:
        raise FalloDelServicio("falta la clave API_CLAUDE en el fichero .env")
    return anthropic.Anthropic(api_key=clave)


def pedido_claude(padre, modelo):
    """Lo que se le envía a la API de Claude para un padre: igual en una llamada suelta que dentro de un lote."""
    return {
        "model": modelo,
        "max_tokens": MAX_SALIDA_CLAUDE,
        "messages": [{"role": "user", "content": montar_prompt(padre)}],
        "output_config": {
            "effort": ESFUERZO,
            "format": {"type": "json_schema", "schema": esquema_cerrado(prompts.ESQUEMA_CHUNK)},
        },
    }


def leer_mensaje(mensaje):
    """De un mensaje de la API de Claude: (texto, por qué no vale o None, consumo)."""
    detalle = getattr(mensaje.usage, "output_tokens_details", None)
    consumo = {
        "segundos_carga": 0.0,
        "tokens_prompt": mensaje.usage.input_tokens,
        # Incluye los tokens del razonamiento: se cobran como salida
        "tokens_salida": mensaje.usage.output_tokens,
        "tokens_razonamiento": getattr(detalle, "thinking_tokens", None),
    }
    pega = None
    if mensaje.stop_reason == "max_tokens":
        pega = f"respuesta cortada a los {consumo['tokens_salida']} tokens (motivo: max_tokens)"
    elif mensaje.stop_reason == "refusal":
        pega = "el modelo se ha negado a responder"
    elif mensaje.stop_reason != "end_turn":
        pega = f"el modelo ha parado por un motivo inesperado ({mensaje.stop_reason})"
    texto = next((bloque.text for bloque in mensaje.content if bloque.type == "text"), "")
    return texto, pega, consumo


@contextlib.contextmanager
def avisos_de_claude():
    """Convierte los errores del paquete anthropic en FalloDelServicio. Se usa después de cliente_claude()."""
    import anthropic
    try:
        yield
    except anthropic.APIStatusError as error:
        raise FalloDelServicio(f"la API de Claude ha contestado con un error {error.status_code}: {error.message}") from error
    except anthropic.APIConnectionError as error:
        raise FalloDelServicio("no se ha podido conectar con la API de Claude") from error


def pedir_a_claude(padre, modelo):
    """Respuesta de un modelo de la API de Claude: (texto, por qué no vale o None, consumo)."""
    cliente = cliente_claude()
    with avisos_de_claude():
        return leer_mensaje(cliente.messages.create(**pedido_claude(padre, modelo)))


def datos_de(texto, pega):
    """Los seis campos que hay en el texto de una respuesta, ya comprobados.

    Lanza RespuestaInvalida si la respuesta se cortó (pega), no es JSON o no cumple el esquema.
    """
    if pega:
        raise RespuestaInvalida(pega)
    try:
        datos = json.loads(texto)
    except json.JSONDecodeError as error:
        raise RespuestaInvalida(f"la respuesta no es JSON ({error})") from error
    comprobar(datos)
    return datos


def organizar(padre, modelo=MODELO):
    """Pide al modelo los seis campos de un padre.

    Devuelve (datos, tecnica): los seis campos, ya comprobados, y cuánto ha costado.
    Lanza RespuestaInvalida si la respuesta se corta, no es JSON o no cumple el esquema,
    y FalloDelServicio si no se ha podido preguntar a la API de Claude.
    """
    inicio = time.perf_counter()
    texto, pega, consumo = (pedir_a_claude if es_de_claude(modelo) else pedir_a_ollama)(padre, modelo)
    tecnica = {"modelo": modelo, "segundos": round(time.perf_counter() - inicio, 1), **consumo}
    return datos_de(texto, pega), tecnica


def dolares(tecnica, en_lote=False):
    """Lo que ha costado una respuesta, o None si el modelo es local."""
    if tecnica["modelo"] not in PRECIOS:
        return None
    entrada, salida = PRECIOS[tecnica["modelo"]]
    return (tecnica["tokens_prompt"] * entrada + tecnica["tokens_salida"] * salida) / 1e6 * (REBAJA_LOTE if en_lote else 1)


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
    tiempo = "en un lote" if tecnica["segundos"] is None else f"en {tecnica['segundos']} s"
    print(f"\nRespuesta de {tecnica['modelo']} {tiempo} "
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
    if not modelo:
        sys.exit(SIN_MODELO)
    try:
        datos, tecnica = organizar(padre, modelo)
    except RespuestaInvalida as error:
        sys.exit(f"{modelo} no ha dado una respuesta válida: {error}.")
    except FalloDelServicio as error:
        sys.exit(f"No se ha podido preguntar a {modelo}: {error}.")
    except ollama.ResponseError as error:
        sys.exit(f"Ollama ha rechazado la llamada: {error.error}. Los modelos instalados salen con «ollama list».")
    except ConnectionError:
        sys.exit("No hay respuesta de Ollama en http://localhost:11434: abre la aplicación y repite.")
    mostrar(padre, datos, tecnica)
