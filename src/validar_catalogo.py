"""Comprueba que los CSV del catálogo (series, inventario de fuentes de texto y corpus)
cumplen las reglas de data/catalog/README.md y data/catalog/README_inventario.md.

Uso: python src/validar_catalogo.py
"""

import csv
import math
import re
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
CATALOGO = RAIZ / "data" / "catalog"
OBSERVACIONES = RAIZ / "data" / "processed" / "observaciones.csv"

COLUMNAS = {
    "fuentes.csv": ["fuente_id", "nombre", "institucion", "url", "acceso", "licencia", "cita"],
    "ambitos.csv": ["codigo_ambito", "nombre_es", "nombre_en", "sinonimos", "tipo", "composicion", "aproxima"],
    "indicadores.csv": [
        "indicador_id", "concepto", "nombre_es", "nombre_en", "sinonimos", "definicion_es", "unidad",
        "tipo_medida", "precios", "frecuencia", "ajuste_estacional", "fuente_id", "codigo_fuente",
        "ambitos", "agregacion", "url_serie", "notas",
    ],
    "observaciones.csv": ["indicador_id", "codigo_ambito", "periodo", "valor", "fecha_extraccion"],
    "temas.csv": ["tema_id", "nombre_es", "nombre_en", "anio_inicio", "anio_fin", "descripcion_es"],
    "documentos.csv": [
        "documento_id", "titulo", "autor", "anio", "tipo", "idioma", "url", "licencia", "temas",
        "prioridad", "pageid", "revid_verificado", "notas",
    ],
    "corpus.csv": ["documento_id", "tanda"],
}
# Por fichero y no por columna: «tipo» existe en ambitos.csv y en documentos.csv,
# con valores distintos en cada uno.
VALORES_PERMITIDOS = {
    "indicadores.csv": {
        "tipo_medida": {"nivel", "tasa_variacion", "ratio", "indice"},
        "precios": {"reales", "nominales", "no_aplica"},
        "frecuencia": {"anual", "trimestral", "mensual"},
        "ajuste_estacional": {"si", "no"},
        # Cómo calcula la fuente el dato de un agregado; vacío si la serie no lista ninguno.
        "agregacion": {"", "media_ponderada", "total", "mediana", "no_aplica"},
    },
    "ambitos.csv": {"tipo": {"pais", "agregado"}},
    "documentos.csv": {
        "tipo": {"wikipedia", "html", "pdf", "txt", "repositorio"},
        "idioma": {"es", "en"},
        "prioridad": {"1", "2", "3"},
    },
    "corpus.csv": {"tanda": {"1", "2", "3", "4", "5", "6", "7", "8", "9"}},
}
# pageid y revid_verificado solo se rellenan en Wikipedia, y agregacion, composicion y aproxima
# solo cuando hay agregados: eso se comprueba en validar().
OPCIONALES = {"notas", "pageid", "revid_verificado", "agregacion", "composicion", "aproxima"}
CODIGO = re.compile(r"^[A-Z]{3}$")
ID = re.compile(r"^[a-z0-9_]+$")
TEMA = re.compile(r"^T\d{2}$")
ANIO = re.compile(r"^\d{4}$")
MES = re.compile(r"^\d{4}-(0[1-9]|1[0-2])$")
FECHA = re.compile(r"^\d{4}-\d{2}-\d{2}$")
# El periodo de una observación depende de la frecuencia de su serie.
FORMA_PERIODO = {"anual": (ANIO, "AAAA"), "mensual": (MES, "AAAA-MM")}


def leer(ruta, errores):
    """Devuelve las filas completas de un CSV y apunta en `errores` lo que incumple."""
    columnas = COLUMNAS[ruta.name]
    permitidos = VALORES_PERMITIDOS.get(ruta.name, {})
    with ruta.open(encoding="utf-8-sig", newline="") as archivo:
        lector = csv.DictReader(archivo)
        if lector.fieldnames != columnas:
            errores.append(f"{ruta.name}: columnas {lector.fieldnames}; se esperaban {columnas}")
            return []
        filas = list(lector)
    completas = []
    for numero, fila in enumerate(filas, 2):
        lugar = f"{ruta.name}, fila {numero}"
        if None in fila or None in fila.values():
            # Le faltan o le sobran campos: se denuncia y no se devuelve, porque las
            # comprobaciones siguientes leerían campos que no existen.
            errores.append(f"{lugar}: número de columnas distinto de la cabecera")
            continue
        completas.append(fila)
        for columna, valor in fila.items():
            if valor != valor.strip():
                errores.append(f"{lugar}, {columna}: espacios al principio o al final")
            if not valor and columna not in OPCIONALES:
                errores.append(f"{lugar}, {columna}: vacío")
            if columna in permitidos and valor not in permitidos[columna]:
                errores.append(f"{lugar}, {columna}: '{valor}' no está en {sorted(permitidos[columna])}")
            if columna.startswith("url") and not valor.startswith("https://"):
                errores.append(f"{lugar}, {columna}: debe empezar por https://")
            if columna == "sinonimos" and any(not s.strip() for s in valor.split("|")):
                errores.append(f"{lugar}, sinonimos: hay un sinónimo vacío entre '|'")
    return completas


def unicos(filas, claves, nombre, errores):
    vistos = set()
    for fila in filas:
        clave = tuple(fila[c] for c in claves)
        if clave in vistos:
            errores.append(f"{nombre}: clave repetida {clave}")
        vistos.add(clave)
    return {clave[0] for clave in vistos} if len(claves) == 1 else vistos


def validar_inventario(errores):
    """Inventario de fuentes de texto y corpus: temas.csv, documentos.csv y corpus.csv."""
    temas_filas = leer(CATALOGO / "temas.csv", errores)
    temas = unicos(temas_filas, ["tema_id"], "temas.csv", errores)
    for fila in temas_filas:
        lugar = f"temas.csv, {fila['tema_id']}"
        if not TEMA.match(fila["tema_id"]):
            errores.append(f"{lugar}: tema_id debe ser T y dos cifras (T01)")
        if not (ANIO.match(fila["anio_inicio"]) and ANIO.match(fila["anio_fin"])):
            errores.append(f"{lugar}: anio_inicio y anio_fin deben ser AAAA")
        elif int(fila["anio_inicio"]) > int(fila["anio_fin"]):
            errores.append(f"{lugar}: anio_inicio es posterior a anio_fin")

    documentos = leer(CATALOGO / "documentos.csv", errores)
    unicos(documentos, ["documento_id"], "documentos.csv", errores)
    unicos(documentos, ["url"], "documentos.csv", errores)
    temas_usados = set()
    for fila in documentos:
        lugar = f"documentos.csv, {fila['documento_id']}"
        if not ID.match(fila["documento_id"]):
            errores.append(f"{lugar}: ids solo con minúsculas, números y _")
        if not ANIO.match(fila["anio"]):
            errores.append(f"{lugar}: anio '{fila['anio']}' debe ser AAAA")

        # Clave ajena múltiple: cada tema de la lista tiene que existir en temas.csv.
        lista = fila["temas"].split("|")
        if len(set(lista)) != len(lista):
            errores.append(f"{lugar}: tema repetido en '{fila['temas']}'")
        for tema in lista:
            if tema not in temas:
                errores.append(f"{lugar}: tema '{tema}' no está en temas.csv")
        temas_usados.update(lista)

        # pageid y revid_verificado: obligatorios en Wikipedia, vacíos en el resto.
        if fila["tipo"] == "wikipedia":
            if not (fila["pageid"].isdigit() and fila["revid_verificado"].isdigit()):
                errores.append(f"{lugar}: Wikipedia necesita pageid y revid_verificado numéricos")
            if fila["documento_id"] != f"wiki_{fila['idioma']}_{fila['pageid']}":
                errores.append(f"{lugar}: el id debería ser wiki_{fila['idioma']}_{fila['pageid']}")
            if not fila["url"].startswith(f"https://{fila['idioma']}.wikipedia.org/wiki/"):
                errores.append(f"{lugar}: la URL no es de {fila['idioma']}.wikipedia.org")
        elif fila["pageid"] or fila["revid_verificado"]:
            errores.append(f"{lugar}: pageid y revid_verificado son solo para Wikipedia")

    for tema in sorted(temas - temas_usados):
        errores.append(f"temas.csv, {tema}: ningún documento lo cubre")

    # Corpus de trabajo: los documentos del inventario que se descargan y se procesan.
    # Clave ajena: cada documento_id tiene que existir en documentos.csv.
    corpus = leer(CATALOGO / "corpus.csv", errores)
    unicos(corpus, ["documento_id"], "corpus.csv", errores)
    inventario = {fila["documento_id"] for fila in documentos}
    for fila in corpus:
        if fila["documento_id"] not in inventario:
            errores.append(f"corpus.csv, {fila['documento_id']}: no está en documentos.csv")


def comprobar_observaciones(observaciones, series):
    """Errores de unas observaciones frente a las series del catálogo; lista vacía si no hay.

    Sirve igual para las filas recién formadas (antes de escribir el CSV) que para las
    leídas de observaciones.csv. Todos los valores son texto, como en el fichero.
    """
    errores = []
    unicos(observaciones, ["indicador_id", "codigo_ambito", "periodo"], "observaciones.csv", errores)
    catalogo = {serie["indicador_id"]: serie for serie in series}
    for numero, fila in enumerate(observaciones, 2):
        lugar = f"observaciones.csv, fila {numero}"
        serie = catalogo.get(fila["indicador_id"])
        if serie is None:
            errores.append(f"{lugar}: indicador_id '{fila['indicador_id']}' no está en el catálogo")
            continue
        # El ámbito tiene que ser uno de los que el catálogo declara para esa serie.
        if fila["codigo_ambito"] not in serie["ambitos"].split("|"):
            errores.append(f"{lugar}: codigo_ambito '{fila['codigo_ambito']}' no es un ámbito de "
                           f"{fila['indicador_id']} ({serie['ambitos']})")
        if serie["frecuencia"] in FORMA_PERIODO:
            patron, forma = FORMA_PERIODO[serie["frecuencia"]]
            if not patron.match(fila["periodo"]):
                errores.append(f"{lugar}: periodo '{fila['periodo']}' debe ser {forma} "
                               f"porque la serie es {serie['frecuencia']}")
        elif not (ANIO.match(fila["periodo"]) or MES.match(fila["periodo"])):
            errores.append(f"{lugar}: periodo '{fila['periodo']}' debe ser AAAA o AAAA-MM")
        if not FECHA.match(fila["fecha_extraccion"]):
            errores.append(f"{lugar}: fecha_extraccion debe ser AAAA-MM-DD")
        try:
            numero_valido = math.isfinite(float(fila["valor"]))
        except ValueError:
            numero_valido = False
        if not numero_valido:
            errores.append(f"{lugar}: valor '{fila['valor']}' no es un número con punto decimal")
    return errores


def validar_ambitos(filas, errores):
    """Comprueba los agregados de ambitos.csv y devuelve sus códigos.

    Un agregado dice qué territorios incluye (composicion); un país, no. «aproxima» lleva los nombres
    que la fuente no publica y para los que ese agregado es el más cercano («Europa»): varios agregados
    pueden compartir uno, pero no puede ser a la vez el nombre o un sinónimo de un ámbito.
    """
    nombres = {}
    for fila in filas:
        for nombre in {fila["nombre_es"], fila["nombre_en"], *fila["sinonimos"].split("|")}:
            if nombres.setdefault(nombre.lower(), fila["codigo_ambito"]) != fila["codigo_ambito"]:
                errores.append(f"ambitos.csv: '{nombre}' nombra a {nombres[nombre.lower()]} y a {fila['codigo_ambito']}")
    for fila in filas:
        lugar = f"ambitos.csv, {fila['codigo_ambito']}"
        miembros = fila["composicion"].split("|") if fila["composicion"] else []
        if bool(miembros) != (fila["tipo"] == "agregado"):
            errores.append(f"{lugar}: composicion se rellena en los agregados, y solo en ellos")
        if len(set(miembros)) != len(miembros) or not all(CODIGO.match(miembro) for miembro in miembros):
            errores.append(f"{lugar}: composicion debe ser una lista de códigos de tres letras mayúsculas, sin repetir")
        if fila["aproxima"] and fila["tipo"] != "agregado":
            errores.append(f"{lugar}: aproxima solo se rellena en los agregados")
        for nombre in filter(None, fila["aproxima"].split("|")):
            if nombre.lower() in nombres:
                errores.append(f"{lugar}: '{nombre}' está en aproxima y es también un nombre de {nombres[nombre.lower()]}")
        if fila["aproxima"] and any(not nombre.strip() for nombre in fila["aproxima"].split("|")):
            errores.append(f"{lugar}, aproxima: hay un nombre vacío entre '|'")
    return {fila["codigo_ambito"] for fila in filas if fila["tipo"] == "agregado"}


def validar():
    errores = []
    fuentes = unicos(leer(CATALOGO / "fuentes.csv", errores), ["fuente_id"], "fuentes.csv", errores)
    ambitos_filas = leer(CATALOGO / "ambitos.csv", errores)
    ambitos = unicos(ambitos_filas, ["codigo_ambito"], "ambitos.csv", errores)
    agregados = validar_ambitos(ambitos_filas, errores)
    indicadores_filas = leer(CATALOGO / "indicadores.csv", errores)
    unicos(indicadores_filas, ["indicador_id"], "indicadores.csv", errores)
    for fila in indicadores_filas:
        lugar = f"indicadores.csv, {fila['indicador_id']}"
        if not ID.match(fila["indicador_id"]) or not ID.match(fila["concepto"]):
            errores.append(f"{lugar}: ids solo con minúsculas, números y _")
        if fila["fuente_id"] not in fuentes:
            errores.append(f"{lugar}: fuente_id '{fila['fuente_id']}' no existe")

        # Clave ajena múltiple: cada ámbito de la lista tiene que existir en ambitos.csv.
        lista = fila["ambitos"].split("|")
        if len(set(lista)) != len(lista):
            errores.append(f"{lugar}: ámbito repetido en '{fila['ambitos']}'")
        for ambito in lista:
            if ambito not in ambitos:
                errores.append(f"{lugar}: ámbito '{ambito}' no está en ambitos.csv")
        # Si la serie da algún agregado, tiene que decir cómo lo calcula la fuente (o «no_aplica»).
        if bool(fila["agregacion"]) != any(ambito in agregados for ambito in lista):
            errores.append(f"{lugar}: agregacion se rellena si la serie lista algún agregado, y solo entonces")

    validar_inventario(errores)

    if OBSERVACIONES.exists():
        errores += comprobar_observaciones(leer(OBSERVACIONES, errores), indicadores_filas)
    return errores


if __name__ == "__main__":
    errores = validar()
    print("\n".join(errores) or "Catálogo correcto.")
    sys.exit(1 if errores else 0)
