"""Paso 1c: descarga los documentos del corpus que no son de Wikipedia y los trocea en
padres e hijas.

Lee qué documentos tocan en data/catalog/corpus.csv, guarda cada fichero tal cual en
data/raw/documentos/ (con su apunte en descargas.json) y escribe en data/processed/ sus
padres, sus hijas y un informe, aparte de los de Wikipedia.

Tipos que sabe leer: páginas web (html) de los sitios de SITIOS. Un tipo nuevo se añade
en LECTORES; un sitio web nuevo, en SITIOS.

Uso: python src/1_extraer_documentos.py [--actualizar]
"""

import argparse
import copy
import csv
import json
import sys
import time
from datetime import datetime
from urllib.parse import urlsplit

from bs4 import BeautifulSoup

import descargas
import troceado
from troceado import RAIZ

CATALOGO = RAIZ / "data" / "catalog"
BRUTOS = RAIZ / "data" / "raw" / "documentos"
PROCESADOS = RAIZ / "data" / "processed"
PAUSA = 2            # segundos entre descargas, por cortesía con cada sitio
MIN_PALABRAS = 100   # con menos texto que esto no es el documento: es un aviso o una página de error
# Datos del documento que, con la sección y el número de padre, forman el id de un padre.
# La huella hace el papel de la revisión de Wikipedia: si el fichero cambia, cambian los ids.
IDENTIDAD = ("documento_id", "huella")
PARA_CITAR = ("titulo", "autor", "url", "huella", "fecha_extraccion")
# Cómo se lee cada sitio web (selectores CSS): en qué bloque está el texto y qué marca
# envuelve un título de sección (None si sus páginas no los tienen).
# Un sitio nuevo se añade aquí, después de mirar su HTML.
SITIOS = {
    "history.state.gov": {"bloque": "div.hsg-main", "titulo": "span.strong"},
    "www.presidency.ucsb.edu": {"bloque": "div.field-docs-content", "titulo": None},
    "www.g7.utoronto.ca": {"bloque": "div.BodyText", "titulo": "h4"},
}


# ---------- Lectores: del bruto al texto ----------
# Cada lector devuelve el texto con la forma del de Wikipedia: un párrafo por línea y los
# títulos de sección como «== Título ==». Así el troceado es el mismo para todas las fuentes.

def en_una_linea(elemento):
    """El texto de un elemento, con el de sus enlaces y cursivas, y un solo espacio entre palabras."""
    return " ".join(elemento.get_text().split())


def sin_parrafos_dentro(parrafo):
    """El párrafo sin los párrafos que lleve dentro: su texto propio.

    Una página que abre <p> y no lo cierra deja cada párrafo dentro del anterior. Si se
    leyera entero, el texto de los de dentro saldría repetido en todos los de fuera.
    """
    if parrafo.find("p") is None:
        return parrafo             # lo normal: no lleva ninguno dentro
    propio = copy.copy(parrafo)    # copia suelta: la página no se toca
    while (dentro := propio.find("p")) is not None:
        dentro.decompose()
    return propio


def leer_html(contenido, documento):
    """Texto de una página web: los párrafos (<p>) del bloque que lleva el contenido."""
    quien = documento["documento_id"]
    sitio = SITIOS.get(urlsplit(documento["url"]).hostname)
    if sitio is None:
        sys.exit(f"{quien}: no sé leer las páginas de {urlsplit(documento['url']).hostname}. "
                 "Mira su HTML y añade el sitio a SITIOS.")
    try:
        pagina = contenido.decode("utf-8")
    except UnicodeDecodeError:
        sys.exit(f"{quien}: la página no está en UTF-8; hay que decirle al lector su codificación.")
    bloque = BeautifulSoup(pagina, "html.parser").select_one(sitio["bloque"])
    if bloque is None:
        sys.exit(f"{quien}: la página no tiene el bloque «{sitio['bloque']}». "
                 "Puede que el sitio haya cambiado su diseño.")
    # Un salto de línea (<br>) separa palabras igual que un espacio: sin esto,
    # «future.<br>Thank you» saldría como «future.Thank you»
    for salto in bloque.find_all("br"):
        salto.replace_with(" ")
    parrafos = bloque.find_all("p")
    lineas, palabras = [], []
    for parrafo in parrafos:
        propio = sin_parrafos_dentro(parrafo)
        texto = en_una_linea(propio)
        if not texto:
            continue
        palabras += texto.split()
        # Un párrafo cuyo texto entero va dentro de la marca de título es un título de sección
        marca = propio.select_one(sitio["titulo"]) if sitio["titulo"] else None
        if marca is not None and en_una_linea(marca) == texto:
            texto = f"== {texto} =="
        lineas.append(texto)
    # Contraste: lo que sale son las letras de los párrafos de la página, las mismas y en su
    # orden. Los de fuera (los que no van dentro de otro) ya contienen a todos los demás. Se
    # compara sin espacios porque «uno<p>dos» son dos párrafos aunque no haya espacio entre ellos.
    todos = {id(parrafo) for parrafo in parrafos}
    de_fuera = [parrafo for parrafo in parrafos if not any(id(padre) in todos for padre in parrafo.parents)]
    if "".join(palabras) != "".join(en_una_linea(parrafo) for parrafo in de_fuera).replace(" ", ""):
        sys.exit(f"{quien}: al separar los párrafos que la página no cierra, el texto no sale "
                 "en el orden de la página. Este lector no sirve para ella.")
    return "\n".join(lineas)


# tipo del inventario: (función que lee el bruto, extensión con la que se guarda)
LECTORES = {"html": (leer_html, "html")}


# ---------- Corpus ----------

def leer_corpus():
    """Une corpus.csv con el inventario y se queda con lo que no es de Wikipedia."""
    with (CATALOGO / "documentos.csv").open(encoding="utf-8-sig", newline="") as archivo:
        inventario = {fila["documento_id"]: fila for fila in csv.DictReader(archivo)}
    with (CATALOGO / "corpus.csv").open(encoding="utf-8-sig", newline="") as archivo:
        elegidos = [fila["documento_id"] for fila in csv.DictReader(archivo)]
    desconocidos = [documento_id for documento_id in elegidos if documento_id not in inventario]
    if desconocidos:
        sys.exit(f"corpus.csv nombra documentos que no están en el inventario: {desconocidos}")
    # Los artículos de Wikipedia son del paso 1a (1_extraer_wikipedia.py)
    documentos = [inventario[i] for i in elegidos if inventario[i]["tipo"] != "wikipedia"]
    otros = [d["documento_id"] for d in documentos if d["tipo"] not in LECTORES]
    if otros:
        sys.exit(f"Este paso solo sabe leer los tipos {tuple(LECTORES)}; no puede con: {otros}")
    return documentos


# ---------- Informe ----------

def resumir(articulo, apunte, padres, hijas, descargado):
    """Fila del informe para un documento."""
    palabras = articulo["texto"].split()
    return {
        "documento_id": articulo["documento_id"],
        "titulo": articulo["titulo"],
        "tipo": articulo["tipo"],
        "idioma": articulo["idioma"],
        "huella": apunte["sha1"],
        "bytes": apunte["bytes"],
        "fecha_descarga": apunte["fecha_descarga"],
        "descargado_ahora": descargado,
        "secciones": len({padre["n_seccion"] for padre in padres}),
        "palabras": sum(padre["n_palabras"] for padre in padres),
        "padres": len(padres),
        "hijas": len(hijas),
        "padres_cortos": sum(padre["n_palabras"] < troceado.MIN_COLA for padre in padres),
        # para comprobar a ojo que el bloque elegido es el texto y no un menú
        "empieza": " ".join(palabras[:10]),
        "acaba": " ".join(palabras[-10:]),
    }


def imprimir_informe(filas):
    columnas = ("secciones", "palabras", "padres", "hijas", "padres_cortos")
    print(f"\n  {'documento':44} {'secc.':>5} {'palabras':>8} {'padres':>6} {'hijas':>6} {'cortos':>6}")
    for fila in filas + [{"titulo": "TOTAL", **{c: sum(f[c] for f in filas) for c in columnas}}]:
        print(f"  {fila['titulo'][:44]:44} {fila['secciones']:>5} {fila['palabras']:>8} "
              f"{fila['padres']:>6} {fila['hijas']:>6} {fila['padres_cortos']:>6}")
    print("\nCómo empieza y cómo acaba cada texto (para ver que no ha entrado ningún menú):")
    for fila in filas:
        print(f"  {fila['documento_id']}\n    empieza: {fila['empieza']}\n    acaba:   {fila['acaba']}")


def escribir_json(nombre, datos):
    PROCESADOS.mkdir(parents=True, exist_ok=True)
    (PROCESADOS / nombre).write_text(json.dumps(datos, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


# ---------- Programa ----------

def procesar(actualizar):
    documentos = leer_corpus()
    print(f"Paso 1c: {len(documentos)} documentos que no son de Wikipedia en data/catalog/corpus.csv")
    padres, hijas, filas = [], [], []
    for documento in documentos:
        leer, extension = LECTORES[documento["tipo"]]
        ruta = BRUTOS / f"{documento['documento_id']}.{extension}"
        descargado = actualizar or descargas.leer_bruto(ruta, BRUTOS) is None
        if descargado:
            descargas.guardar_bruto(ruta, descargas.pedir(documento["url"]), BRUTOS)
            time.sleep(PAUSA)
        contenido, apunte = descargas.leer_bruto(ruta, BRUTOS)
        articulo = {
            "documento_id": documento["documento_id"],
            "huella": apunte["sha1"],
            "titulo": documento["titulo"],
            "autor": documento["autor"],
            "anio": documento["anio"],
            "tipo": documento["tipo"],
            "idioma": documento["idioma"],
            "url": documento["url"],
            "fecha_extraccion": apunte["fecha_descarga"],
            "texto": leer(contenido, documento),
        }
        palabras = len(articulo["texto"].split())
        if palabras < MIN_PALABRAS:
            sys.exit(f"{documento['documento_id']}: solo salen {palabras} palabras. El bruto no parece "
                     "el documento; míralo antes de seguir.")
        print(f"  {'descargado' if descargado else 'ya estaba'}: {documento['titulo'][:70]}")
        sus_padres, sus_hijas = troceado.trocear(articulo, documento["temas"].split("|"), IDENTIDAD)
        for padre in sus_padres:
            if padre["n_seccion"] == 0:
                # El troceado llama «Introducción» a lo que va antes del primer título (la entradilla
                # de Wikipedia). Aquí es texto sin título encima: no hay sección que citar.
                padre["seccion"] = ""
        padres += sus_padres
        hijas += sus_hijas
        filas.append(resumir(articulo, apunte, sus_padres, sus_hijas, descargado))

    errores = troceado.comprobar(padres, hijas, IDENTIDAD, PARA_CITAR)
    if errores:
        print("\n".join(errores[:20]))
        sys.exit(f"{len(errores)} errores en las comprobaciones: no se ha escrito ningún fichero.")
    print(f"\nComprobaciones correctas: {len(padres) + len(hijas)} ids distintos, ningún padre de más de "
          f"{troceado.MAX_PADRE} palabras y cada hija es un tramo de su padre.")

    imprimir_informe(filas)
    escribir_json("01_padres_documentos.json", padres)
    escribir_json("01_hijas_documentos.json", hijas)
    escribir_json("01_informe_documentos.json", {
        "generado": datetime.now().isoformat(timespec="seconds"),
        "parametros": {"max_padre": troceado.MAX_PADRE, "min_cola": troceado.MIN_COLA,
                       "ventana": troceado.VENTANA, "paso": troceado.PASO, "largo_id": troceado.LARGO_ID},
        "totales": {"documentos": len(filas), "padres": len(padres), "hijas": len(hijas)},
        "documentos": filas,
    })
    print(f"\nEscritos en data/processed/: 01_padres_documentos.json ({len(padres)} padres), "
          f"01_hijas_documentos.json ({len(hijas)} hijas) y 01_informe_documentos.json")


if __name__ == "__main__":
    analizador = argparse.ArgumentParser(description="Paso 1c: descarga y trocea los documentos del corpus.")
    analizador.add_argument("--actualizar", action="store_true",
                            help="vuelve a descargar aunque el bruto ya exista; si el fichero ha "
                                 "cambiado, cambian todos los ids de ese documento")
    procesar(analizador.parse_args().actualizar)
