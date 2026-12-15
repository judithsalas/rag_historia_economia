"""Descargas: peticiones con un User-Agent identificativo y con reintentos, y brutos
guardados byte a byte con su apunte en un registro.

Lo usa 1_extraer_documentos.py. Los scripts de Wikipedia y de series llevan todavía sus
propias versiones de estas funciones.
"""

import hashlib
import json
import os
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import requests
from dotenv import load_dotenv

RAIZ = Path(__file__).resolve().parent.parent
VERSION = "0.1"
INTENTOS = 4

load_dotenv(RAIZ / ".env")


# ---------- Peticiones ----------

def cabeceras():
    """User-Agent identificativo: programa, versión y contacto."""
    correo = os.environ.get("CORREO_CONTACTO")
    if not correo:
        sys.exit("Falta CORREO_CONTACTO en el fichero .env (mira .env.example).")
    return {"User-Agent": f"memoria-economica/{VERSION} ({correo}) requests/{requests.__version__}"}


def pedir(url, parametros=None):
    """Hace la petición. Reintenta si el servidor no contesta o pide esperar."""
    cabecera = cabeceras()
    for intento in range(1, INTENTOS + 1):
        ultimo = intento == INTENTOS
        try:
            respuesta = requests.get(url, params=parametros, headers=cabecera, timeout=30)
        except (requests.exceptions.Timeout, requests.exceptions.ConnectionError) as error:
            if ultimo:
                sys.exit(f"Sin respuesta de {url} tras {INTENTOS} intentos ({type(error).__name__}).")
            print(f"  sin respuesta ({type(error).__name__}): espero {5 * intento} s "
                  f"(intento {intento} de {INTENTOS})")
            time.sleep(5 * intento)
            continue
        if respuesta.status_code in (429, 503) and not ultimo:
            espera = respuesta.headers.get("Retry-After", "")
            espera = int(espera) if espera.isdigit() else 10 * intento
            print(f"  HTTP {respuesta.status_code}: espero {espera} s (intento {intento} de {INTENTOS})")
            time.sleep(espera)
            continue
        if not respuesta.ok:
            sys.exit(f"HTTP {respuesta.status_code} de {url}: {respuesta.text[:200]}")
        return respuesta


# ---------- Brutos y registro de descargas ----------
# `carpeta` es la de los brutos de un paso (data/raw/documentos): dentro lleva descargas.json.

def leer_registro(carpeta):
    """El registro apunta, para cada bruto, de qué URL salió, cuándo y su huella SHA-1."""
    registro = carpeta / "descargas.json"
    return json.loads(registro.read_text(encoding="utf-8")) if registro.exists() else {}


def guardar_bruto(ruta, respuesta, carpeta):
    """Guarda la respuesta byte a byte y la apunta en el registro."""
    ruta.parent.mkdir(parents=True, exist_ok=True)
    ruta.write_bytes(respuesta.content)
    # Si el servidor redirige a otra dirección, se apunta la que se pidió.
    pedida = respuesta.history[0] if respuesta.history else respuesta
    registro = leer_registro(carpeta)
    registro[ruta.relative_to(carpeta).as_posix()] = {
        "url": pedida.url,
        # hora UTC con la forma de las fechas de Wikipedia: 2026-12-15T13:26:40Z
        "fecha_descarga": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "bytes": len(respuesta.content),
        "sha1": hashlib.sha1(respuesta.content).hexdigest(),
    }
    (carpeta / "descargas.json").write_text(
        json.dumps(registro, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def leer_bruto(ruta, carpeta):
    """Devuelve el contenido de un bruto y su apunte; None si falta o no está apuntado.

    Si el fichero ya no tiene la huella que se apuntó al descargarlo, alguien lo ha
    cambiado: el script se para, porque los brutos no se editan.
    """
    apunte = leer_registro(carpeta).get(ruta.relative_to(carpeta).as_posix())
    if apunte is None or not ruta.exists():
        return None
    contenido = ruta.read_bytes()
    if hashlib.sha1(contenido).hexdigest() != apunte["sha1"]:
        sys.exit(f"{ruta.relative_to(RAIZ)} no es el fichero que se descargó: su huella SHA-1 ha "
                 "cambiado. Vuelve a descargarlo con --actualizar.")
    return contenido, apunte
