"""Paso 1a: descarga los artículos de Wikipedia del corpus (en español o en inglés) y los
trocea en padres e hijas.

Lee qué artículos tocan en data/catalog/corpus.csv, guarda cada respuesta tal cual en
data/raw/wikipedia/ y escribe en data/processed/ los padres, las hijas y un informe.

Uso: python src/1_extraer_wikipedia.py [--actualizar]
"""

import argparse
import csv
import json
import os
import sys
import time
from collections import Counter
from datetime import datetime

import requests
from dotenv import load_dotenv

import troceado
from troceado import BRUTOS, RAIZ

CATALOGO = RAIZ / "data" / "catalog"
PROCESADOS = RAIZ / "data" / "processed"
API = "https://{idioma}.wikipedia.org/w/api.php"  # cada idioma es un servidor distinto
VERSION = "0.1"
INTENTOS = 4
PAUSA = 2  # segundos entre descargas, por cortesía con Wikipedia

load_dotenv(RAIZ / ".env")


# ---------- Descarga ----------

def cabeceras():
    """User-Agent identificativo: programa, versión y contacto. Wikipedia lo exige."""
    correo = os.environ.get("CORREO_CONTACTO")
    if not correo:
        sys.exit("Falta CORREO_CONTACTO en el fichero .env (mira .env.example).")
    return {"User-Agent": f"memoria-economica/{VERSION} ({correo}) requests/{requests.__version__}"}


def descargar(pageid, idioma):
    """Pide a la Wikipedia de ese idioma el texto plano, la revisión y la URL de un artículo."""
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
        respuesta = requests.get(API.format(idioma=idioma), params=parametros, headers=cabecera, timeout=30)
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


# ---------- Corpus ----------

def leer_corpus():
    """Une corpus.csv con el inventario: la fila de documentos.csv de cada artículo elegido."""
    with (CATALOGO / "documentos.csv").open(encoding="utf-8-sig", newline="") as archivo:
        inventario = {fila["documento_id"]: fila for fila in csv.DictReader(archivo)}
    with (CATALOGO / "corpus.csv").open(encoding="utf-8-sig", newline="") as archivo:
        elegidos = [fila["documento_id"] for fila in csv.DictReader(archivo)]
    desconocidos = [documento_id for documento_id in elegidos if documento_id not in inventario]
    if desconocidos:
        sys.exit(f"corpus.csv nombra documentos que no están en el inventario: {desconocidos}")
    # Los documentos que no son de Wikipedia son del paso 1c (1_extraer_documentos.py)
    documentos = [inventario[documento_id] for documento_id in elegidos
                  if inventario[documento_id]["tipo"] == "wikipedia"]
    otros = [d["documento_id"] for d in documentos if d["idioma"] not in troceado.IDIOMAS]
    if otros:
        sys.exit(f"Este paso solo sabe leer Wikipedia en los idiomas {troceado.IDIOMAS}; no puede con: {otros}")
    # El pageid es propio de cada Wikipedia y da nombre al bruto: dos artículos con el
    # mismo número, uno en cada idioma, se pisarían el fichero
    veces = Counter(d["pageid"] for d in documentos)
    repetidos = [d["documento_id"] for d in documentos if veces[d["pageid"]] > 1]
    if repetidos:
        sys.exit(f"Estos documentos comparten pageid y se pisarían el bruto: {repetidos}")
    return documentos


# ---------- Informe ----------

def resumir(articulo, documento, padres, hijas, descargado):
    """Fila del informe para un artículo."""
    return {
        "documento_id": documento["documento_id"],
        "titulo": articulo["titulo"],
        "idioma": articulo["idioma"],
        "revid": articulo["revid"],
        "revid_inventario": int(documento["revid_verificado"]),
        "descargado_ahora": descargado,
        "secciones_utiles": len(troceado.secciones_utiles(articulo["texto"])),
        "palabras": sum(padre["n_palabras"] for padre in padres),
        "padres": len(padres),
        "hijas": len(hijas),
        "padres_cortos": sum(padre["n_palabras"] < troceado.MIN_COLA for padre in padres),
        "avisos": troceado.avisos_de(articulo["texto"]),
    }


def imprimir_informe(filas):
    print(f"\n  {'artículo':38} {'secciones':>9} {'palabras':>8} {'padres':>6} {'hijas':>6} {'cortos':>6}")
    columnas = ("secciones_utiles", "palabras", "padres", "hijas", "padres_cortos")
    for fila in filas + [{"titulo": "TOTAL", **{c: sum(f[c] for f in filas) for c in columnas}}]:
        print(f"  {fila['titulo'][:38]:38} {fila['secciones_utiles']:>9} {fila['palabras']:>8} "
              f"{fila['padres']:>6} {fila['hijas']:>6} {fila['padres_cortos']:>6}")
    print()
    for idioma in sorted({fila["idioma"] for fila in filas}, reverse=True):
        suyas = [fila for fila in filas if fila["idioma"] == idioma]
        print(f"  En «{idioma}»: {len(suyas)} artículos, {sum(f['padres'] for f in suyas)} padres "
              f"y {sum(f['hijas'] for f in suyas)} hijas")
    print("\nAvisos (no son errores; conviene mirarlos):")
    nombres = {"sin_texto": "secciones con título y sin texto",
               "acaban_en_dos_puntos": "secciones que acaban en «:»",
               "parecen_lista": "secciones que parecen una lista"}
    hay = False
    for fila in filas:
        if fila["revid"] != fila["revid_inventario"]:
            hay = True
            print(f"  {fila['titulo']}: la revisión {fila['revid']} no es la del inventario "
                  f"({fila['revid_inventario']})")
        for clave, nombre in nombres.items():
            if fila["avisos"][clave]:
                hay = True
                print(f"  {fila['titulo']}: {nombre} ({len(fila['avisos'][clave])}): "
                      + "; ".join(fila["avisos"][clave]))
    if not hay:
        print("  ninguno")


def escribir_json(nombre, datos):
    PROCESADOS.mkdir(parents=True, exist_ok=True)
    (PROCESADOS / nombre).write_text(json.dumps(datos, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


# ---------- Programa ----------

def procesar(actualizar):
    documentos = leer_corpus()
    print(f"Paso 1a: {len(documentos)} artículos en data/catalog/corpus.csv")
    padres, hijas, filas = [], [], []
    for documento in documentos:
        pageid = documento["pageid"]
        descargado = actualizar or not (BRUTOS / f"{pageid}.json").exists()
        if descargado:
            guardar_bruto(descargar(pageid, documento["idioma"]), pageid)
            time.sleep(PAUSA)
        articulo = troceado.leer_articulo(pageid)
        if articulo["idioma"] != documento["idioma"]:  # el bruto es de otra Wikipedia
            sys.exit(f"El bruto {pageid}.json está en «{articulo['idioma']}» y el inventario dice "
                     f"«{documento['idioma']}» para {documento['documento_id']}.")
        print(f"  {'descargado' if descargado else 'ya estaba'}: {articulo['titulo']} (revisión {articulo['revid']})")
        sus_padres, sus_hijas = troceado.trocear(articulo, documento["temas"].split("|"))
        padres += sus_padres
        hijas += sus_hijas
        filas.append(resumir(articulo, documento, sus_padres, sus_hijas, descargado))

    errores = troceado.comprobar(padres, hijas)
    if errores:
        print("\n".join(errores[:20]))
        sys.exit(f"{len(errores)} errores en las comprobaciones: no se ha escrito ningún fichero.")
    print(f"\nComprobaciones correctas: {len(padres) + len(hijas)} ids distintos, ningún padre de más de "
          f"{troceado.MAX_PADRE} palabras y cada hija es un tramo de su padre.")

    imprimir_informe(filas)
    escribir_json("01_padres.json", padres)
    escribir_json("01_hijas.json", hijas)
    escribir_json("01_informe.json", {
        "generado": datetime.now().isoformat(timespec="seconds"),
        "parametros": {"max_padre": troceado.MAX_PADRE, "min_cola": troceado.MIN_COLA,
                       "ventana": troceado.VENTANA, "paso": troceado.PASO, "largo_id": troceado.LARGO_ID},
        "totales": {"articulos": len(filas), "padres": len(padres), "hijas": len(hijas)},
        "articulos": filas,
    })
    print(f"\nEscritos en data/processed/: 01_padres.json ({len(padres)} padres), "
          f"01_hijas.json ({len(hijas)} hijas) y 01_informe.json")


if __name__ == "__main__":
    analizador = argparse.ArgumentParser(description="Paso 1a: descarga y trocea los artículos del corpus.")
    analizador.add_argument("--actualizar", action="store_true",
                            help="vuelve a descargar aunque el bruto ya exista; si Wikipedia ha editado "
                                 "el artículo, cambian todos sus ids")
    procesar(analizador.parse_args().actualizar)
