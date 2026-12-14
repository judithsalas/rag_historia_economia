"""Paso 1a: descarga artículos de Wikipedia y guarda la respuesta tal cual.

Uso: python src/1_extraer_wikipedia.py <pageid>
"""

import json
import os
import sys
import time
from pathlib import Path

import requests
from dotenv import load_dotenv

RAIZ = Path(__file__).resolve().parent.parent
BRUTOS = RAIZ / "data" / "raw" / "wikipedia"
API = "https://es.wikipedia.org/w/api.php"
VERSION = "0.1"
INTENTOS = 4

load_dotenv(RAIZ / ".env")


def cabeceras():
    """User-Agent identificativo: programa, versión y contacto. Wikipedia lo exige."""
    correo = os.environ.get("CORREO_CONTACTO")
    if not correo:
        sys.exit("Falta CORREO_CONTACTO en el fichero .env (mira .env.example).")
    return {"User-Agent": f"memoria-economica/{VERSION} ({correo}) requests/{requests.__version__}"}


def descargar(pageid):
    """Pide a la API el texto plano, la revisión y la URL de un artículo."""
    parametros = {
        "action": "query", "format": "json", "formatversion": "2",
        "prop": "extracts|revisions|info",
        "explaintext": "1", "exsectionformat": "wiki",  # texto plano, secciones como == Título ==
        "rvprop": "ids|timestamp",                      # revid y fecha de la revisión
        "inprop": "url",                                # URL del artículo
        "curtimestamp": "1",                            # hora del servidor: fecha de extracción
        "pageids": pageid,
    }
    cabecera = cabeceras()
    for intento in range(1, INTENTOS + 1):
        respuesta = requests.get(API, params=parametros, headers=cabecera, timeout=30)
        if respuesta.status_code in (429, 503) and intento < INTENTOS:
            # Wikipedia limita las peticiones: dice cuántos segundos esperar en Retry-After
            espera = respuesta.headers.get("Retry-After", "")
            espera = int(espera) if espera.isdigit() else 10 * intento
            print(f"  HTTP {respuesta.status_code}: espero {espera} s (intento {intento} de {INTENTOS})")
            time.sleep(espera)
            continue
        respuesta.raise_for_status()
        return respuesta.json()


def guardar_bruto(datos, pageid):
    """Guarda la respuesta sin tocarla. Lo que hay en data/raw/ nunca se edita a mano."""
    pagina = datos["query"]["pages"][0]
    if pagina.get("missing") or not pagina.get("extract"):
        sys.exit(f"El artículo {pageid} no existe o no trae texto.")
    BRUTOS.mkdir(parents=True, exist_ok=True)
    ruta = BRUTOS / f"{pageid}.json"
    ruta.write_text(json.dumps(datos, ensure_ascii=False, indent=2), encoding="utf-8")
    return ruta


if __name__ == "__main__":
    pageid = sys.argv[1]
    datos = descargar(pageid)
    ruta = guardar_bruto(datos, pageid)
    pagina = datos["query"]["pages"][0]
    revision = pagina["revisions"][0]
    print(f"{pagina['title']} (pageid {pagina['pageid']})")
    print(f"  revisión {revision['revid']} del {revision['timestamp'][:10]}")
    print(f"  {len(pagina['extract'].split())} palabras | extraído el {datos['curtimestamp'][:10]}")
    print(f"  {pagina['fullurl']}")
    print(f"  guardado en {ruta.relative_to(RAIZ)} ({ruta.stat().st_size / 1000:.0f} KB)")
