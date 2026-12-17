"""Escribe docs/inventario_fuentes.md: de dónde sale cada documento y cada serie, y cuándo se descargó.

Uso: python src/inventario.py

El enunciado pide el inventario de fuentes y conservar la URL y la fecha de cada descarga. Nada se escribe
a mano: los títulos y licencias salen de data/catalog/ y las direcciones y fechas, de lo que se descargó.
"""

import csv
import json
import sys
from collections import Counter

from muestra_clio import PROCESADOS, RAIZ, leer_padres

CATALOGO = RAIZ / "data" / "catalog"
SALIDA = RAIZ / "docs" / "inventario_fuentes.md"
FORMATOS = {"wikipedia": "API (JSON)", "html": "Página web", "pdf": "PDF", "txt": "TXT"}
IDIOMAS = {"es": "español", "en": "inglés"}


def leer_csv(ruta):
    with ruta.open(encoding="utf-8-sig", newline="") as fichero:
        return list(csv.DictReader(fichero))


def miles(numero):
    return f"{numero:,}".replace(",", ".")


def tabla(columnas, filas):
    """Una tabla de Markdown. La barra vertical de un título se escapa: si no, partiría la celda."""
    lineas = [columnas, ["---"] * len(columnas)] + filas
    return "\n".join("| " + " | ".join(str(celda).replace("|", "\\|") for celda in linea) + " |" for linea in lineas)


def main():
    inventario = {fila["documento_id"]: fila for fila in leer_csv(CATALOGO / "documentos.csv")}
    fuentes = {fila["fuente_id"]: fila for fila in leer_csv(CATALOGO / "fuentes.csv")}
    de_wikipedia = {(fila["idioma"], fila["pageid"]): fila["documento_id"] for fila in inventario.values() if fila["tipo"] == "wikipedia"}
    padres, de = Counter(), {}
    for padre in leer_padres():
        documento = padre.get("documento_id") or de_wikipedia[padre["idioma"], str(padre["pageid"])]
        padres[documento] += 1
        de[documento] = padre
    documentos = [inventario[fila["documento_id"]] for fila in leer_csv(CATALOGO / "corpus.csv")]
    faltan = [fila["documento_id"] for fila in documentos if fila["documento_id"] not in de]
    if faltan:
        sys.exit(f"Sin texto extraído (ejecuta el paso 1): {', '.join(faltan)}")

    series, registro = leer_csv(CATALOGO / "indicadores.csv"), json.loads((RAIZ / "data/raw/series/descargas.json").read_text(encoding="utf-8"))
    datos = Counter(fila["indicador_id"] for fila in leer_csv(PROCESADOS / "observaciones.csv"))
    descargada = {}
    for fichero, apunte in registro.items():
        fuente, nombre = fichero.split("/", 1)
        descargada[fuente, nombre.rsplit(".", 1)[0]] = apunte["fecha_descarga"][:10]
    maddison = next(fecha for (fuente, _), fecha in descargada.items() if fuente == "maddison")

    por_formato = Counter((FORMATOS[fila["tipo"]], IDIOMAS[fila["idioma"]]) for fila in documentos)
    trozos = Counter()
    for fila in documentos:
        trozos[FORMATOS[fila["tipo"]], IDIOMAS[fila["idioma"]]] += padres[fila["documento_id"]]
    partes = [
        "# Inventario de fuentes",
        "Lo escribe `python src/inventario.py` a partir del catálogo y de los registros de descarga: no se edita a mano. "
        "Los documentos candidatos que no se han incorporado están en "
        "[`data/catalog/documentos.csv`](../data/catalog/documentos.csv).",
        "## Resumen",
        tabla(["Formato", "Idioma", "Documentos", "Padres"],
              [[formato, idioma, cuantos, miles(trozos[formato, idioma])] for (formato, idioma), cuantos in por_formato.most_common()]
              + [["**Total**", "", f"**{len(documentos)}**", f"**{miles(sum(padres.values()))}**"]]),
        "Un padre es el trozo de texto que lee el modelo y que se cita: hasta 400 palabras.",
        "## Series estadísticas",
        tabla(["Indicador", "Unidad", "Frecuencia", "Fuente", "Código", "Datos", "Descarga"],
              [[f"[{serie['nombre_es']}]({serie['url_serie']})", serie["unidad"], serie["frecuencia"], fuentes[serie["fuente_id"]]["nombre"],
                f"`{serie['codigo_fuente']}`", miles(datos[serie["indicador_id"]]),
                maddison if serie["fuente_id"] == "maddison" else descargada[serie["fuente_id"], serie["codigo_fuente"]]] for serie in series]
              + [["**Total**", "", "", "", "", f"**{miles(sum(datos.values()))}**", ""]]),
        "Citas y licencias de las fuentes de datos:",
        "\n".join(f"- {fuente['cita']}. Licencia: {fuente['licencia']}" for clave, fuente in fuentes.items()
                  if clave in {serie["fuente_id"] for serie in series}),
        "## Documentos",
        tabla(["Título", "Autor o editor", "Idioma", "Formato", "Licencia", "Padres", "Revisión", "Descarga"],
              [[f"[{fila['titulo']}]({de[fila['documento_id']]['url']})", fila["autor"], IDIOMAS[fila["idioma"]], FORMATOS[fila["tipo"]],
                fila["licencia"], padres[fila["documento_id"]], de[fila["documento_id"]].get("revid", ""),
                de[fila["documento_id"]]["fecha_extraccion"][:10]] for fila in documentos]),
    ]
    SALIDA.write_text("\n\n".join(partes) + "\n", encoding="utf-8")
    print(f"{len(documentos)} documentos, {len(series)} series y {miles(sum(datos.values()))} datos en {SALIDA.relative_to(RAIZ)}")


if __name__ == "__main__":
    main()
