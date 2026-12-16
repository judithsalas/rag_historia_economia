"""Ruta numérica: las series del catálogo, la consulta exacta de un valor y los cálculos.

Aquí no hay modelo de lenguaje ni vectores. Una cifra sale siempre de una fila de
data/processed/observaciones.csv, identificada por serie, ámbito y periodo, y las cuentas
se hacen con Decimal, que no redondea por su cuenta como float.

Cálculos, con X el valor de la serie y a < b dos años:

    variación entre dos niveles      g = 100 · (X_b / X_a − 1)                 en %
    acumulado de tasas anuales       G = 100 · (∏ (1 + g_t / 100) − 1)         t = a+1, …, b
    diferencia entre dos ratios      d = X_b − X_a                             en puntos

Las tasas no se suman: crecer un 10 % dos años seguidos es crecer un 21 %, no un 20 %.
El acumulado de las tasas de a+1 a b es la variación entre el nivel de a y el de b: las dos
cuentas responden a «entre a y b» y tienen que dar lo mismo cuando la fuente es la misma.
De una serie mensual, el valor de un año es la media de sus meses con dato.

    profundidad de una caída     m = min_k 100 · (X_{a+k} / X_a − 1)       k = 1, …, HORIZONTE

Es la variación entre un año y el peor de los siguientes: lo que se hundió una serie tras una
fecha. En 1929 el mínimo llega cuatro años después; mirar solo el año siguiente lo esconde.
"""

import csv
import sys
from decimal import ROUND_HALF_UP, Decimal
from functools import lru_cache

from muestra_clio import PROCESADOS, RAIZ

CATALOGO = RAIZ / "data" / "catalog"
OBSERVACIONES = PROCESADOS / "observaciones.csv"

HORIZONTE = 5    # años que se miran después de una fecha para medir la profundidad de una caída

# El Banco Mundial da el tipo de cambio en la moneda de cada año. En estos países la serie
# pasa en 1999 de la moneda nacional al euro: una variación que cruce ese año no significa nada.
CAMBIO_DE_MONEDA = {("tipo_cambio_oficial_bm", ambito): 1999 for ambito in ("ESP", "DEU", "FRA", "ITA")}

MESES = ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto", "septiembre",
         "octubre", "noviembre", "diciembre"]


def leer_csv(ruta):
    if not ruta.exists():
        sys.exit(f"Falta {ruta.relative_to(RAIZ)}.")
    with ruta.open(encoding="utf-8-sig", newline="") as fichero:
        return list(csv.DictReader(fichero))


@lru_cache(maxsize=None)
def cargar():
    """Devuelve (series, ambitos, fuentes, observaciones), cada cosa en un diccionario por su clave.

    observaciones[(indicador_id, codigo_ambito)] = {periodo: (valor, texto de la fuente, fecha de extracción)}
    """
    series = {fila["indicador_id"]: fila for fila in leer_csv(CATALOGO / "indicadores.csv")}
    ambitos = {fila["codigo_ambito"]: fila for fila in leer_csv(CATALOGO / "ambitos.csv")}
    fuentes = {fila["fuente_id"]: fila for fila in leer_csv(CATALOGO / "fuentes.csv")}
    observaciones = {}
    for fila in leer_csv(OBSERVACIONES):
        de_la_serie = observaciones.setdefault((fila["indicador_id"], fila["codigo_ambito"]), {})
        de_la_serie[fila["periodo"]] = (Decimal(fila["valor"]), fila["valor"], fila["fecha_extraccion"])
    return series, ambitos, fuentes, observaciones


def nombre_del_periodo(anio, mes=None):
    return f"{MESES[mes - 1]} de {anio}" if mes else str(anio)


def valor(indicador_id, ambito, anio, mes=None):
    """El valor de una serie en un ámbito y un periodo, o None si la fuente no lo da.

    Devuelve un diccionario con «periodo» (texto para enseñar), «valor» (Decimal), «exacto»
    (el texto tal como está en el fichero, o None si es una media) y «detalle».
    """
    series, _, _, observaciones = cargar()
    suyas = observaciones.get((indicador_id, ambito), {})
    if series[indicador_id]["frecuencia"] == "anual":
        if str(anio) not in suyas:
            return None
        numero, texto, _ = suyas[str(anio)]
        detalle = "la serie es anual: no hay dato por meses" if mes else ""
        return {"periodo": str(anio), "valor": numero, "exacto": texto, "detalle": detalle}
    if mes:
        clave = f"{anio}-{mes:02d}"
        if clave not in suyas:
            return None
        numero, texto, _ = suyas[clave]
        return {"periodo": nombre_del_periodo(anio, mes), "valor": numero, "exacto": texto, "detalle": ""}
    del_anio = [suyas[clave][0] for clave in sorted(suyas) if clave.startswith(f"{anio}-")]
    if not del_anio:
        return None
    detalle = "media de los 12 meses" if len(del_anio) == 12 else f"media de los {len(del_anio)} meses con dato"
    return {"periodo": str(anio), "valor": sum(del_anio) / len(del_anio), "exacto": None, "detalle": detalle}


def tramo(indicador_id, ambito, desde, hasta):
    """Los valores anuales de una serie entre dos años, los dos incluidos: {año: dato de valor()}.

    Los años sin dato no están. De una serie mensual, cada año es la media de sus meses (ver valor).
    """
    datos = ((anio, valor(indicador_id, ambito, anio)) for anio in range(desde, hasta + 1))
    return {anio: dato for anio, dato in datos if dato is not None}


def extremos(del_tramo):
    """Máximo y mínimo de un tramo: ((año, valor), (año, valor)). Si un valor se repite, su primer año."""
    maximo = max(del_tramo, key=lambda anio: del_tramo[anio]["valor"])
    minimo = min(del_tramo, key=lambda anio: del_tramo[anio]["valor"])
    return (maximo, del_tramo[maximo]["valor"]), (minimo, del_tramo[minimo]["valor"])


def cruza_cambio_de_moneda(indicador_id, ambito, desde, hasta):
    corte = CAMBIO_DE_MONEDA.get((indicador_id, ambito))
    return corte is not None and desde < corte <= hasta


def variacion(inicial, final):
    """Variación porcentual entre dos niveles: 100 · (final / inicial − 1)."""
    if inicial == 0:
        raise ZeroDivisionError("El valor inicial es 0: la variación porcentual no existe.")
    return 100 * (final / inicial - 1)


def acumulado(tasas):
    """Variación acumulada de varias tasas en %, componiendo factores: 100 · (∏(1 + g/100) − 1)."""
    factor = Decimal(1)
    for tasa in tasas:
        factor *= 1 + tasa / 100
    return 100 * (factor - 1)


def entre(indicador_id, ambito, desde, hasta):
    """Lo que cambió una serie entre dos años. Devuelve None si no se puede calcular.

    Según el tipo de medida del catálogo: niveles e índices, variación en %; tasas de
    variación, acumulado de las de desde+1 a hasta; ratios (% del PIB, tasa de paro),
    diferencia en puntos.
    """
    series, _, _, _ = cargar()
    if cruza_cambio_de_moneda(indicador_id, ambito, desde, hasta):
        return None
    tipo = series[indicador_id]["tipo_medida"]
    if tipo == "tasa_variacion":
        tasas = [valor(indicador_id, ambito, anio) for anio in range(desde + 1, hasta + 1)]
        if not tasas or any(tasa is None for tasa in tasas):
            return None
        return {"nombre": f"Variación acumulada entre {desde} y {hasta}", "valor": acumulado(t["valor"] for t in tasas),
                "unidad": "%", "formula": f"100 · (∏ (1 + g_t / 100) − 1), con las tasas de {desde + 1} a {hasta}"}
    inicial, final = valor(indicador_id, ambito, desde), valor(indicador_id, ambito, hasta)
    if inicial is None or final is None:
        return None
    if tipo == "ratio":
        return {"nombre": f"Diferencia entre {desde} y {hasta}", "valor": final["valor"] - inicial["valor"],
                "unidad": "puntos", "formula": f"X_{hasta} − X_{desde}"}
    if inicial["valor"] == 0:
        return None
    return {"nombre": f"Variación entre {desde} y {hasta}", "valor": variacion(inicial["valor"], final["valor"]),
            "unidad": "%", "formula": f"100 · (X_{hasta} / X_{desde} − 1)"}


def minimo_tras(indicador_id, ambito, anio, horizonte=HORIZONTE):
    """Variación entre un año y el peor de los `horizonte` siguientes. Solo para niveles e índices.

    Devuelve None si la serie es de otro tipo o si falta el dato del año o de todos los siguientes.
    """
    series, _, _, _ = cargar()
    if series[indicador_id]["tipo_medida"] not in ("nivel", "indice"):
        return None
    if cruza_cambio_de_moneda(indicador_id, ambito, anio, anio + horizonte):
        return None
    inicial = valor(indicador_id, ambito, anio)
    siguientes = [(siguiente, valor(indicador_id, ambito, siguiente)) for siguiente in range(anio + 1, anio + horizonte + 1)]
    siguientes = [(siguiente, dato["valor"]) for siguiente, dato in siguientes if dato is not None]
    if inicial is None or inicial["valor"] == 0 or not siguientes:
        return None
    peor, minimo = min(siguientes, key=lambda par: par[1])
    return {"nombre": f"Variación de {anio} al peor de los {horizonte} años siguientes ({peor})",
            "valor": variacion(inicial["valor"], minimo), "unidad": "%",
            "formula": f"min_k 100 · (X_{{{anio}+k}} / X_{anio} − 1), k = 1…{horizonte}"}


def en_texto(numero, decimales=2):
    """Un Decimal con coma decimal y punto de millares, redondeado solo para enseñarlo."""
    redondeado = numero.quantize(Decimal(1).scaleb(-decimales), rounding=ROUND_HALF_UP)
    entero, _, fraccion = f"{redondeado:,.{decimales}f}".partition(".")
    return entero.replace(",", ".") + ("," + fraccion if fraccion else "")
