"""Paso 1b: descarga las series numéricas del catálogo y escribe observaciones.csv.

Lee qué series tocan en data/catalog/indicadores.csv, guarda cada respuesta tal cual en
data/raw/series/<fuente>/ y escribe en data/processed/ las observaciones en formato
largo (una fila por serie, ámbito y periodo) y un informe de cobertura.

Fuentes que ya sabe leer: Banco Mundial (bm). Las demás se añaden en FUENTES.

Uso: python src/1_extraer_series.py [--actualizar]
"""

import argparse
import csv
import hashlib
import json
import os
import sys
import textwrap
import time
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path

import requests
from dotenv import load_dotenv

from validar_catalogo import COLUMNAS, comprobar_observaciones

RAIZ = Path(__file__).resolve().parent.parent
CATALOGO = RAIZ / "data" / "catalog"
BRUTOS = RAIZ / "data" / "raw" / "series"
PROCESADOS = RAIZ / "data" / "processed"
REGISTRO = BRUTOS / "descargas.json"
API_BM = "https://api.worldbank.org/v2"
POR_PAGINA = 5000  # una serie anual desde 1960 con 14 ámbitos son 924 observaciones: cabe en una página
VERSION = "0.1"
INTENTOS = 4
PAUSA = 1  # segundos entre descargas, por cortesía con la fuente

load_dotenv(RAIZ / ".env")


# ---------- Descarga ----------

def cabeceras():
    """User-Agent identificativo: programa, versión y contacto."""
    correo = os.environ.get("CORREO_CONTACTO")
    if not correo:
        sys.exit("Falta CORREO_CONTACTO en el fichero .env (mira .env.example).")
    return {"User-Agent": f"memoria-economica/{VERSION} ({correo}) requests/{requests.__version__}"}


def pedir(url, parametros):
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
        respuesta.raise_for_status()
        return respuesta


# ---------- Brutos y registro de descargas ----------

def leer_registro():
    """El registro apunta, para cada bruto, de qué URL salió, cuándo y su huella SHA-1."""
    return json.loads(REGISTRO.read_text(encoding="utf-8")) if REGISTRO.exists() else {}


def guardar_bruto(ruta, respuesta):
    """Guarda la respuesta byte a byte y la apunta en el registro."""
    ruta.parent.mkdir(parents=True, exist_ok=True)
    ruta.write_bytes(respuesta.content)
    registro = leer_registro()
    registro[ruta.relative_to(BRUTOS).as_posix()] = {
        "url": respuesta.url,
        "fecha_descarga": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "bytes": len(respuesta.content),
        "sha1": hashlib.sha1(respuesta.content).hexdigest(),
    }
    REGISTRO.write_text(json.dumps(registro, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
                        encoding="utf-8")


def leer_bruto(ruta):
    """Devuelve el contenido de un bruto y su apunte; None si falta o no está apuntado.

    Si el fichero ya no tiene la huella que se apuntó al descargarlo, alguien lo ha
    cambiado: el script se para, porque los brutos no se editan.
    """
    apunte = leer_registro().get(ruta.relative_to(BRUTOS).as_posix())
    if apunte is None or not ruta.exists():
        return None
    contenido = ruta.read_bytes()
    if hashlib.sha1(contenido).hexdigest() != apunte["sha1"]:
        sys.exit(f"{ruta.relative_to(RAIZ)} no es el fichero que se descargó: su huella SHA-1 ha "
                 "cambiado. Vuelve a descargarlo con --actualizar.")
    return contenido, apunte


# ---------- Números ----------

def leer_json(contenido):
    """Interpreta un JSON guardando cada número con sus cifras exactas.

    Un float es una fracción binaria y no puede guardar 0.1 exacto; Decimal conserva
    las cifras decimales tal como las escribió la fuente.
    """
    try:
        return json.loads(contenido.decode("utf-8-sig"), parse_float=Decimal)
    except ValueError:
        return contenido[:200].decode("utf-8", errors="replace")  # no era JSON: se enseña el principio


def numero_a_texto(valor):
    """El número con las cifras de la fuente, sin notación científica."""
    return format(valor, "f") if isinstance(valor, Decimal) else str(valor)


# ---------- Banco Mundial ----------

def forma_bm(datos, serie):
    """Errores de forma de una respuesta del Banco Mundial; lista vacía si es la esperada."""
    # El Banco Mundial devuelve sus errores con HTTP 200 y un mensaje dentro: un código
    # de serie mal escrito no hace fallar la petición, así que hay que mirar la forma.
    if not (isinstance(datos, list) and len(datos) == 2 and isinstance(datos[1], list)):
        return [f"respuesta inesperada: {json.dumps(datos, default=str, ensure_ascii=False)[:200]}"]
    metadatos, observaciones = datos
    errores = []
    if metadatos["pages"] != 1:
        errores.append(f"la respuesta viene en {metadatos['pages']} páginas: hay que subir POR_PAGINA")
    if metadatos["total"] != len(observaciones):
        errores.append(f"anuncia {metadatos['total']} observaciones y trae {len(observaciones)}")
    codigos = {observacion["indicator"]["id"] for observacion in observaciones}
    if codigos != {serie["codigo_fuente"]}:
        errores.append(f"trae las series {sorted(codigos)} y se pidió {serie['codigo_fuente']}")
    ambitos = {observacion["countryiso3code"] for observacion in observaciones}
    if ambitos != set(serie["ambitos"].split("|")):
        errores.append(f"trae los ámbitos {sorted(ambitos)} y el catálogo pide {serie['ambitos']}")
    return errores


def descargar_bm(serie, ruta):
    """Pide una serie para todos sus ámbitos en una sola petición y guarda la respuesta."""
    ambitos = serie["ambitos"].replace("|", ";")  # el Banco Mundial separa los países con ;
    respuesta = pedir(f"{API_BM}/country/{ambitos}/indicator/{serie['codigo_fuente']}",
                      {"format": "json", "per_page": POR_PAGINA})
    errores = forma_bm(leer_json(respuesta.content), serie)
    if errores:
        sys.exit(f"{serie['indicador_id']}: {'; '.join(errores)}. No se ha guardado nada.")
    guardar_bruto(ruta, respuesta)


def filas_bm(serie, contenido):
    """Convierte un bruto del Banco Mundial en observaciones.

    Devuelve las filas y la fecha en la que la fuente actualizó sus datos.
    """
    datos = leer_json(contenido)
    errores = forma_bm(datos, serie)
    if errores:
        sys.exit(f"{serie['indicador_id']}: {'; '.join(errores)}. Si has cambiado el catálogo, "
                 "vuelve a descargar con --actualizar.")
    metadatos, observaciones = datos
    filas = [
        {"indicador_id": serie["indicador_id"], "codigo_ambito": observacion["countryiso3code"],
         "periodo": observacion["date"], "valor": numero_a_texto(observacion["value"])}
        for observacion in observaciones
        if observacion["value"] is not None  # un dato que no existe no lleva fila
    ]
    orden = serie["ambitos"].split("|")
    filas.sort(key=lambda fila: (orden.index(fila["codigo_ambito"]), fila["periodo"]))
    return filas, metadatos["lastupdated"]


# Qué sabe hacer el script con cada fuente: descargar una serie, leerla y con qué extensión
# se guarda su bruto. Las series de una fuente que no está aquí quedan pendientes.
FUENTES = {
    "bm": (descargar_bm, filas_bm, "json"),
}


# ---------- Catálogo ----------

def leer_csv(nombre):
    with (CATALOGO / nombre).open(encoding="utf-8-sig", newline="") as archivo:
        return list(csv.DictReader(archivo))


# ---------- Informe ----------

def periodos_entre(desde, hasta):
    """Cuántos periodos hay de `desde` a `hasta`, los dos incluidos (años o meses)."""
    if len(desde) == 4:
        return int(hasta) - int(desde) + 1
    return 12 * (int(hasta[:4]) - int(desde[:4])) + int(hasta[5:]) - int(desde[5:]) + 1


def resumir(serie, filas, apunte, actualizado, descargado):
    """Fila del informe para una serie: su procedencia y su cobertura por ámbito."""
    cobertura = {}
    for ambito in serie["ambitos"].split("|"):
        periodos = [fila["periodo"] for fila in filas if fila["codigo_ambito"] == ambito]
        cobertura[ambito] = {
            "desde": periodos[0], "hasta": periodos[-1], "datos": len(periodos),
            "huecos": periodos_entre(periodos[0], periodos[-1]) - len(periodos),
        } if periodos else None
    return {
        "indicador_id": serie["indicador_id"],
        "fuente_id": serie["fuente_id"],
        "codigo_fuente": serie["codigo_fuente"],
        "url": apunte["url"],
        "fecha_descarga": apunte["fecha_descarga"],
        "actualizado_por_la_fuente": actualizado,
        "descargado_ahora": descargado,
        "observaciones": len(filas),
        "cobertura": cobertura,
    }


def imprimir_informe(resumen):
    """Una línea por serie con su periodo más amplio, y debajo los ámbitos que cubren menos.

    El detalle completo, ámbito por ámbito, queda en 01_informe_series.json.
    """
    print(f"\n  {'serie':24} {'ámbitos':>7}  {'periodo':17} {'datos':>6}")
    for fila in resumen:
        tramos = {ambito: tramo for ambito, tramo in fila["cobertura"].items() if tramo}
        if not tramos:
            print(f"  {fila['indicador_id']:24} {0:>7}  {'sin datos':17} {0:>6}")
            continue
        desde = min(tramo["desde"] for tramo in tramos.values())
        hasta = max(tramo["hasta"] for tramo in tramos.values())
        print(f"  {fila['indicador_id']:24} {len(tramos):>7}  {desde + '–' + hasta:17} {fila['observaciones']:>6}")
        menos = [f"{ambito} {tramo['desde']}" + (f"–{tramo['hasta']}" if tramo["hasta"] != tramo["desde"] else "")
                 for ambito, tramo in tramos.items() if (tramo["desde"], tramo["hasta"]) != (desde, hasta)]
        if menos:
            print(textwrap.fill("; ".join(menos), width=96, initial_indent="      cubren menos: ",
                                subsequent_indent="      "))
    total = sum(fila["observaciones"] for fila in resumen)
    print(f"  {'TOTAL':24} {'':>7}  {'':17} {total:>6}")

    print("\nAvisos (no son errores; conviene mirarlos):")
    hay = False
    for fila in resumen:
        for ambito, tramo in fila["cobertura"].items():
            if tramo is None:
                hay = True
                print(f"  {fila['indicador_id']}, {ambito}: el catálogo lo pide y la fuente no tiene ningún dato")
            elif tramo["huecos"]:
                hay = True
                print(f"  {fila['indicador_id']}, {ambito}: faltan {tramo['huecos']} periodos "
                      f"entre {tramo['desde']} y {tramo['hasta']}")
    if not hay:
        print("  ninguno")


# ---------- Salida ----------

def escribir_observaciones(filas):
    """CSV según las reglas del catálogo: UTF-8 con BOM, coma, punto decimal y formato largo."""
    PROCESADOS.mkdir(parents=True, exist_ok=True)
    with (PROCESADOS / "observaciones.csv").open("w", encoding="utf-8-sig", newline="") as archivo:
        escritor = csv.DictWriter(archivo, fieldnames=COLUMNAS["observaciones.csv"], lineterminator="\n")
        escritor.writeheader()
        escritor.writerows(filas)


def escribir_json(nombre, datos):
    PROCESADOS.mkdir(parents=True, exist_ok=True)
    (PROCESADOS / nombre).write_text(json.dumps(datos, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


# ---------- Programa ----------

def procesar(actualizar):
    series = leer_csv("indicadores.csv")
    print(f"Paso 1b: {len(series)} series en data/catalog/indicadores.csv")
    filas, resumen, pendientes = [], [], []
    for serie in series:
        if serie["fuente_id"] not in FUENTES:
            pendientes.append(serie["indicador_id"])
            print(f"  pendiente: {serie['indicador_id']} (la fuente «{serie['fuente_id']}» aún no se sabe leer)")
            continue
        descargar_serie, leer_serie, extension = FUENTES[serie["fuente_id"]]
        ruta = BRUTOS / serie["fuente_id"] / f"{serie['codigo_fuente']}.{extension}"
        descargado = actualizar or leer_bruto(ruta) is None
        if descargado:
            descargar_serie(serie, ruta)
            time.sleep(PAUSA)
        contenido, apunte = leer_bruto(ruta)
        sus_filas, actualizado = leer_serie(serie, contenido)
        for fila in sus_filas:
            fila["fecha_extraccion"] = apunte["fecha_descarga"][:10]
        print(f"  {'descargado' if descargado else 'ya estaba'}: {serie['indicador_id']} "
              f"({len(sus_filas)} observaciones; la fuente actualizó sus datos el {actualizado})")
        filas += sus_filas
        resumen.append(resumir(serie, sus_filas, apunte, actualizado, descargado))

    errores = comprobar_observaciones(filas, series)
    if errores:
        print("\n".join(errores[:20]))
        sys.exit(f"{len(errores)} errores en las comprobaciones: no se ha escrito ningún fichero.")
    print(f"\nComprobaciones correctas: {len(filas)} observaciones, ninguna clave repetida, y cada ámbito "
          "y cada periodo son los de su serie.")

    imprimir_informe(resumen)
    escribir_observaciones(filas)
    escribir_json("01_informe_series.json", {
        "generado": datetime.now().isoformat(timespec="seconds"),
        "totales": {"series": len(resumen), "observaciones": len(filas), "series_pendientes": len(pendientes)},
        "series": resumen,
        "pendientes": pendientes,
    })
    print(f"\nEscritos en data/processed/: observaciones.csv ({len(filas)} observaciones de "
          f"{len(resumen)} series) y 01_informe_series.json")


if __name__ == "__main__":
    analizador = argparse.ArgumentParser(description="Paso 1b: descarga las series y escribe observaciones.csv.")
    analizador.add_argument("--actualizar", action="store_true",
                            help="vuelve a descargar aunque el bruto ya exista; si la fuente ha revisado "
                                 "sus datos, cambian los valores")
    procesar(analizador.parse_args().actualizar)
