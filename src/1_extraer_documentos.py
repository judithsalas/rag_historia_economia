"""Paso 1c: descarga los documentos del corpus que no son de Wikipedia y los trocea en
padres e hijas.

Lee qué documentos tocan en data/catalog/corpus.csv, guarda cada fichero tal cual en
data/raw/documentos/ (con su apunte en descargas.json) y escribe en data/processed/ sus
padres, sus hijas y un informe, aparte de los de Wikipedia.

Tipos que sabe leer: páginas web (html) de los sitios de SITIOS, PDF con ficha en PDFS y
texto plano (txt) de los sitios de TEXTOS. Un tipo nuevo se añade en LECTORES; un sitio web
nuevo, en SITIOS; un PDF nuevo, en PDFS; un sitio nuevo de textos planos, en TEXTOS.

Uso: python src/1_extraer_documentos.py [--actualizar]
"""

import argparse
import copy
import csv
import io
import json
import re
import sys
import time
from collections import Counter
from datetime import datetime
from urllib.parse import urlsplit

from bs4 import BeautifulSoup
from pypdf import PdfReader
from pypdf.errors import PyPdfError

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
# Qué páginas del fichero entran de cada PDF (primera y última, contando desde 1): fuera
# quedan portada, índices y anejos. Un PDF nuevo se añade aquí, después de mirarlo.
PDFS = {
    "bde_crisis_2008_2014": {"paginas": (17, 241)},
}
# Cómo se lee cada sitio que publica texto plano: la línea que abre el texto y la que lo
# cierra (lo de fuera es la licencia del editor) y la línea que separa las piezas de una
# recopilación. Un sitio nuevo se añade aquí, después de mirar uno de sus ficheros.
TEXTOS = {
    "gutenberg.pglaf.org": {"principio": "*** START OF THE PROJECT GUTENBERG EBOOK",
                            "final": "*** END OF THE PROJECT GUTENBERG EBOOK",
                            "separador": "***"},
}
MAX_TITULO = 25      # palabras: un primer bloque más largo que esto no es el título de un discurso
SALTO_PARRAFO = 1.5  # más de 1,5 interlineados entre dos líneas de una página: párrafo nuevo
SANGRIA = 5          # puntos a la derecha del margen desde los que una línea cuenta como sangrada
CONTROL = re.compile(r"[\x00-\x09\x0b-\x1f]")  # caracteres de control que algunos PDF meten entre palabras
ACABA_FRASE = re.compile(r"[.:?!»”)]$")
CIFRA_Y_GUION = re.compile(r"\d-$")            # «2010-» a final de línea: el guion es del texto
LETRA_Y_GUION = re.compile(r"[^\W\d]-$")       # «coe-» a final de línea: palabra partida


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
    return "\n".join(lineas), None  # una página web no tiene páginas que citar


def trozos_del_pdf(lector, primera, ultima):
    """Cada trozo de texto de esas páginas, con su página, su tamaño de letra y su posición."""
    trozos = []
    for pagina in range(primera, ultima + 1):
        def apuntar(texto, cm, tm, fuente, tamano, pagina=pagina):
            # Dónde empieza el trozo: el origen del texto (tm) llevado a la página por su matriz (cm)
            x = tm[4] * cm[0] + tm[5] * cm[2] + cm[4]
            y = tm[4] * cm[1] + tm[5] * cm[3] + cm[5]
            trozos.append({"pag": pagina, "tam": round(tamano * abs(tm[3]) if tm[3] else tamano, 1),
                           "x": round(x, 1), "y": round(y, 1), "texto": CONTROL.sub(" ", texto)})
        lector.pages[pagina - 1].extract_text(visitor_text=apuntar)
    return trozos


def en_lineas(trozos):
    """Junta los trozos seguidos que están a la misma altura. Devuelve (tamaño del cuerpo,
    líneas del cuerpo, las demás líneas).

    El cuerpo es el tamaño de letra con más palabras. Lo demás son títulos, notas al pie,
    recuadros, encabezados y gráficos: no entran en el texto, pero entre ellas se buscan
    los títulos.
    """
    palabras = Counter()
    for trozo in trozos:
        palabras[trozo["tam"]] += len(trozo["texto"].split())
    cuerpo = palabras.most_common(1)[0][0] if palabras else None
    del_cuerpo, demas = [], []
    for trozo in trozos:
        lineas = del_cuerpo if trozo["tam"] == cuerpo else demas
        ultima = lineas[-1] if lineas else None
        hay_texto = bool(trozo["texto"].strip())
        if (ultima and ultima["pag"] == trozo["pag"] and ultima["tam"] == trozo["tam"]
                and abs(ultima["y"] - trozo["y"]) < 1):
            if hay_texto:
                # Un guion que llega solo, al final de la línea, es el de una palabra partida
                ultima["guion"] = trozo["texto"] == "-"
            ultima["texto"] += trozo["texto"]
        elif hay_texto:
            lineas.append({**trozo, "guion": False})
    return cuerpo, del_cuerpo, demas


def marcadores_de(lector, primera, ultima):
    """Los títulos del índice interno del PDF que caen en esas páginas: (nivel, título, página)."""
    def recorrer(nodos, nivel=1):
        for nodo in nodos:
            if isinstance(nodo, list):
                yield from recorrer(nodo, nivel + 1)  # una lista dentro: los hijos del anterior
            else:
                pagina = lector.get_destination_page_number(nodo)
                if pagina is not None:
                    yield nivel, nodo.title, pagina + 1
    dentro = [marcador for marcador in recorrer(lector.outline) if primera <= marcador[2] <= ultima]
    menor = min((nivel for nivel, _, _ in dentro), default=1)
    return [(nivel - menor + 1, titulo, pagina) for nivel, titulo, pagina in dentro]


def sin_espacios(texto):
    return "".join(texto.split()).upper()


def altura_del_titulo(titulo, pagina, demas):
    """A qué altura de su página está impreso un título (None si no aparece).

    El marcador dice la página, no el punto exacto: se busca la línea que empieza como el
    título. Se compara en mayúsculas y sin espacios, y basta la primera línea si ocupa varias.
    """
    buscado = sin_espacios(titulo)
    alturas = [linea["y"] for linea in demas
               if linea["pag"] == pagina
               and len(sin_espacios(linea["texto"])) >= min(8, len(buscado))
               and buscado.startswith(sin_espacios(linea["texto"]))]
    return max(alturas) if alturas else None  # la y crece hacia arriba: la mayor es la primera


def leer_pdf(contenido, documento):
    """Texto de un PDF: el cuerpo de las páginas de su ficha, de corrido y por secciones.

    Devuelve además la página de cada palabra del cuerpo, para poder citarla.
    """
    quien = documento["documento_id"]
    if quien not in PDFS:
        sys.exit(f"{quien}: no tiene ficha en PDFS. Mira el PDF y apunta qué páginas entran.")
    primera, ultima = PDFS[quien]["paginas"]
    try:
        lector = PdfReader(io.BytesIO(contenido))
        n_paginas = len(lector.pages)
    except PyPdfError as error:
        sys.exit(f"{quien}: el fichero no se puede leer como PDF ({error}).")
    if not 1 <= primera <= ultima <= n_paginas:
        sys.exit(f"{quien}: su ficha pide las páginas {primera} a {ultima} y el PDF tiene {n_paginas}.")

    cuerpo, lineas, demas = en_lineas(trozos_del_pdf(lector, primera, ultima))
    if len(lineas) < 2:
        sys.exit(f"{quien}: esas páginas no traen texto. Puede que el PDF sea una imagen escaneada.")
    if lineas != sorted(lineas, key=lambda linea: (linea["pag"], -linea["y"])):
        sys.exit(f"{quien}: las líneas no vienen de arriba abajo (¿dos columnas?). "
                 "Este lector no sirve para este PDF.")
    # Interlineado y margen izquierdo: los valores más repetidos en el propio documento
    saltos = Counter(round(a["y"] - b["y"], 1) for a, b in zip(lineas, lineas[1:]) if a["pag"] == b["pag"])
    interlineado = saltos.most_common(1)[0][0]
    margen = Counter(linea["x"] for linea in lineas).most_common(1)[0][0]

    # Los títulos salen de los marcadores; su sitio en la página, de buscarlos entre las demás líneas
    marcadores = marcadores_de(lector, primera, ultima)
    if not marcadores:
        sys.exit(f"{quien}: el PDF no trae marcadores en esas páginas, y de ellos salen las secciones.")
    sucesos = [(linea["pag"], linea["y"], None, linea) for linea in lineas]
    for nivel, titulo, pagina in marcadores:
        altura = altura_del_titulo(titulo, pagina, demas)
        if altura is None:
            sys.exit(f"{quien}: no encuentro en la página {pagina} el título «{titulo}».")
        iguales = "=" * (nivel + 1)  # nivel 1 → «== Título ==», como en Wikipedia
        sucesos.append((pagina, altura, f"{iguales} {titulo} {iguales}", None))

    # De líneas a párrafos, en orden de lectura. Cada bloque es un título (texto) o un
    # párrafo: (sus palabras, la página de cada una).
    bloques, anterior, unidas = [], None, 0
    for pagina, _, titulo, linea in sorted(sucesos, key=lambda suceso: (suceso[0], -suceso[1])):
        if titulo:
            bloques.append(titulo)
            anterior = None
            continue
        palabras = linea["texto"].split()
        if anterior is None:
            nuevo = True  # primera línea tras un título
        elif anterior["pag"] == pagina:
            nuevo = anterior["y"] - linea["y"] > SALTO_PARRAFO * interlineado
        else:
            # Al cambiar de página no hay salto que medir: abre párrafo si está sangrada
            # y la línea anterior acababa una frase
            acaba = not anterior["guion"] and ACABA_FRASE.search(anterior["texto"].rstrip())
            nuevo = linea["x"] > margen + SANGRIA and bool(acaba)
        if nuevo:
            bloques.append((palabras, [pagina] * len(palabras)))
        else:
            del_parrafo, sus_paginas = bloques[-1]
            if CIFRA_Y_GUION.search(del_parrafo[-1]):
                del_parrafo[-1] += palabras.pop(0)                    # «2010-» + «2013»: con su guion
                unidas += 1
            elif anterior["guion"] or LETRA_Y_GUION.search(del_parrafo[-1]):
                del_parrafo[-1] = del_parrafo[-1][:-1] + palabras.pop(0)  # palabra partida: sin guion
                unidas += 1
            del_parrafo += palabras
            sus_paginas += [pagina] * len(palabras)
        anterior = linea

    # Contraste: no se pierde ni se inventa ninguna palabra al juntar las líneas
    parrafos = [bloque for bloque in bloques if not isinstance(bloque, str)]
    en_las_lineas = sum(len(linea["texto"].split()) for linea in lineas)
    if sum(len(palabras) for palabras, _ in parrafos) != en_las_lineas - unidas:
        sys.exit(f"{quien}: las palabras de los párrafos no cuadran con las de las líneas.")
    print(f"    PDF, páginas {primera}–{ultima}: letra del cuerpo {cuerpo}, {len(lineas)} líneas, "
          f"{len(parrafos)} párrafos, {unidas} palabras unidas por guion, {len(marcadores)} títulos")
    texto = "\n".join(bloque if isinstance(bloque, str) else " ".join(bloque[0]) for bloque in bloques)
    return texto, [pagina for _, sus_paginas in parrafos for pagina in sus_paginas]


def poner_paginas(padres, paginas):
    """Devuelve los padres con la página del fichero en que empiezan y en que acaban.

    `paginas` trae la página de cada palabra del cuerpo, en orden (None si el documento no
    tiene páginas). Un padre lleva esas palabras y, además, las líneas de título de
    subsección que pone el troceado: esas no se cuentan.
    """
    def con_paginas(padre, inicial, final):  # las páginas, delante del texto
        return {**{campo: valor for campo, valor in padre.items() if campo != "texto"},
                "pagina_inicial": inicial, "pagina_final": final, "texto": padre["texto"]}
    if paginas is None:
        return [con_paginas(padre, None, None) for padre in padres]
    cuentas = []
    for padre in padres:
        titulos = {subseccion.split(" > ")[-1] for subseccion in padre["subsecciones"]}
        cuentas.append(sum(len(linea.split()) for linea in padre["texto"].split("\n") if linea not in titulos))
    if sum(cuentas) != len(paginas):
        sys.exit(f"«{padres[0]['titulo']}»: los padres suman {sum(cuentas)} palabras de cuerpo y el lector "
                 f"dio página a {len(paginas)}. No se pueden repartir las páginas.")
    resultado, hechas = [], 0
    for padre, cuenta in zip(padres, cuentas):
        resultado.append(con_paginas(padre, paginas[hechas], paginas[hechas + cuenta - 1]))
        hechas += cuenta
    return resultado


def es_titulo_interno(bloque):
    """Un bloque de una sola línea, toda en mayúsculas y sin punto final: «THE TARIFF»."""
    linea = bloque[0]
    return (len(bloque) == 1 and linea == linea.upper() and any(letra.isalpha() for letra in linea)
            and not linea.endswith("."))


def leer_txt(contenido, documento):
    """Texto de un fichero de texto plano: un párrafo es lo que va entre dos líneas en blanco."""
    quien = documento["documento_id"]
    sitio = TEXTOS.get(urlsplit(documento["url"]).hostname)
    if sitio is None:
        sys.exit(f"{quien}: no sé leer los textos de {urlsplit(documento['url']).hostname}. "
                 "Mira uno de sus ficheros y añade el sitio a TEXTOS.")
    try:
        lineas = contenido.decode("utf-8").replace("\r\n", "\n").split("\n")
    except UnicodeDecodeError:
        sys.exit(f"{quien}: el fichero no está en UTF-8; hay que decirle al lector su codificación.")
    # 1. El texto va entre dos líneas de marca: lo de fuera es la licencia del editor
    principio = [n for n, linea in enumerate(lineas) if linea.startswith(sitio["principio"])]
    final = [n for n, linea in enumerate(lineas) if linea.startswith(sitio["final"])]
    if len(principio) != 1 or len(final) != 1 or principio[0] > final[0]:
        sys.exit(f"{quien}: el fichero no trae una línea «{sitio['principio']}…» y, después, una "
                 f"«{sitio['final']}…». No se sabe dónde empieza y dónde acaba el texto.")
    # 2. Bloques: los renglones seguidos son un mismo párrafo; una línea en blanco lo cierra
    bloques, renglones = [], []
    for linea in lineas[principio[0] + 1:final[0]] + [""]:
        if linea.strip():
            renglones.append(" ".join(linea.split()))
        elif renglones:
            bloques.append(renglones)
            renglones = []
    # 3. Piezas: en una recopilación, cada línea separadora abre un discurso y lo de antes de
    #    la primera es el índice; un fichero sin separadores es un solo discurso
    separador = [sitio["separador"]]
    bloques = bloques[bloques.index(separador):] if separador in bloques else [separador] + bloques
    piezas = []
    for bloque in bloques:
        if bloque == separador:
            piezas.append([])
        else:
            piezas[-1].append(bloque)
    # 4. De cada pieza, el primer bloque es su título; dentro, una línea en mayúsculas es un
    #    título de apartado y lo demás, párrafos
    texto = []
    for pieza in piezas:
        if len(pieza) < 2:
            sys.exit(f"{quien}: hay una pieza sin texto ({pieza[0] if pieza else 'dos separadores seguidos'}). "
                     "Mira el fichero antes de seguir.")
        titulo = ", ".join(pieza[0])
        if len(titulo.split()) > MAX_TITULO:
            sys.exit(f"{quien}: una pieza no empieza por un título sino por un párrafo "
                     f"(«{titulo[:60]}…»). Este lector no sirve para ese fichero.")
        texto.append(f"== {titulo} ==")
        texto += [f"=== {bloque[0]} ===" if es_titulo_interno(bloque) else " ".join(bloque) for bloque in pieza[1:]]
    return "\n".join(texto), None  # un texto plano no tiene páginas que citar


# tipo del inventario: (función que lee el bruto, extensión con la que se guarda).
# Cada lector devuelve (texto, página de cada palabra del cuerpo o None).
LECTORES = {"html": (leer_html, "html"), "pdf": (leer_pdf, "pdf"), "txt": (leer_txt, "txt")}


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
        print(f"  {'descargado' if descargado else 'ya estaba'}: {documento['titulo'][:70]}")
        texto, paginas = leer(contenido, documento)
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
            "texto": texto,
        }
        palabras = len(articulo["texto"].split())
        if palabras < MIN_PALABRAS:
            sys.exit(f"{documento['documento_id']}: solo salen {palabras} palabras. El bruto no parece "
                     "el documento; míralo antes de seguir.")
        sus_padres, sus_hijas = troceado.trocear(articulo, documento["temas"].split("|"), IDENTIDAD)
        for padre in sus_padres:
            if padre["n_seccion"] == 0:
                # El troceado llama «Introducción» a lo que va antes del primer título (la entradilla
                # de Wikipedia). Aquí es texto sin título encima: no hay sección que citar.
                padre["seccion"] = ""
        sus_padres = poner_paginas(sus_padres, paginas)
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
