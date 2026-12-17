"""Qué crisis nombra una pregunta y cómo de grave fue cada una, medido con las series.

Todas las crisis se miden igual, para que se puedan comparar. Con X_t el valor de un año:

    año de partida p   el de PIB más alto entre el del inicio de la crisis y el anterior
    caída              min_k 100 · (X_{p+k} / X_p − 1), k = 1…5 (series.HORIZONTE)
    recuperación       el primer año posterior al peor en que X_t ≥ X_p
    paro               max_k U_{q+k} − U_q, con q el año de paro más bajo de esos mismos dos
    precios            variación entre el año de partida y el peor año (si el PIB no cayó, el quinto)

Son cuentas sobre observaciones.csv: aquí no interviene ningún modelo de lenguaje. Miden lo que
pasó después de cada fecha, no qué parte se debe a la crisis.
"""
import re
from typing import NamedTuple

import series


class Crisis(NamedTuple):
    nombre: str
    inicio: int
    ambito: str        # el que se mira si la pregunta no dice ninguno
    nombres: str       # cómo se la llama (sin tildes y en minúsculas)
    anios: tuple       # años que la identifican en «la crisis de 2008»


# Solo las que el catálogo puede medir. La crisis asiática de 1997 no está: los países que más la
# sufrieron (Tailandia, Indonesia, Corea del Sur) no tienen serie, y su región incluye China y Japón.
# La del euro se cuenta desde 2011, el último año antes de que bajara el PIB de la zona euro.
CRISIS = (
    Crisis("Gran Depresión", 1929, "USA", r"gran depresion|\b(?:crisis|crac|crack|crash) del 29\b", (1929,)),
    Crisis("Crisis del petróleo de 1973", 1973, "USA", r"primera crisis del petroleo", (1973,)),
    Crisis("Crisis del petróleo de 1979", 1979, "USA", r"segunda crisis del petroleo", (1979,)),
    Crisis("Crisis de la deuda latinoamericana", 1982, "LCN",
           r"(?:crisis de (?:la )?deuda(?: externa)?|decada perdida)(?: \w+){0,2} (?:latinoamerica|america latina)", ()),
    Crisis("Crisis financiera de 2008", 2008, "USA",
           r"gran recesion|subprime|crisis de las hipotecas|crisis financiera (?:mundial|global|internacional)", (2007, 2008)),
    Crisis("Crisis del euro", 2011, "EMU", r"crisis del euro|crisis de (?:la )?deuda (?:soberana|europea|en europa)", ()),
    Crisis("Pandemia de COVID-19", 2020, "WLD", r"pandemia|covid|coronavirus", (2020,)),
)
ES_CRISIS = re.compile(r"\b(?:crisis|crac|crack|crash|recesion|depresion)\b(?! (?:alimentaria|humanitaria|migratoria|politica|de los misiles))")
DEL_PETROLEO = re.compile(r"\bcrisis (?:del petroleo|petrolera|energetica)")

PIB = ("pib_real_nivel", "pib_per_capita")    # por orden: el segundo, donde el primero no llega
PARO = ("desempleo",)
PRECIOS = ("inflacion", "indice_precios_consumo")


def nombradas(texto):
    """Las crisis que nombra un texto sin tildes y en minúsculas, por orden de fecha."""
    anios = {int(anio) for anio in re.findall(r"\b(?:19|20)\d\d\b", texto)} if ES_CRISIS.search(texto) else set()
    halladas = [una for una in CRISIS if re.search(una.nombres, texto) or anios & set(una.anios)]
    if DEL_PETROLEO.search(texto) and not any("petróleo" in una.nombre for una in halladas):
        halladas += [una for una in CRISIS if "petróleo" in una.nombre]    # sin año, las dos
    return sorted(halladas, key=lambda una: una.inicio)


def partida(indicador_id, ambito, inicio, elegir=max):
    """El año de valor más alto (o más bajo) entre el del inicio de una crisis y el anterior, o None."""
    datos = series.tramo(indicador_id, ambito, inicio - 1, inicio)
    return elegir(datos, key=lambda anio: datos[anio]["valor"]) if datos else None


def serie_para(conceptos, ambito, crisis, todas):
    """La serie con la que se mide una crisis: la que cubre más crisis de la pregunta, para compararlas
    con la misma vara. A igualdad, el orden de los conceptos y el del catálogo. None si ninguna llega."""
    catalogo = series.cargar()[0]
    cubre = lambda serie, una: (partida(serie["indicador_id"], ambito, una.inicio) is not None    # noqa: E731
                                and bool(series.tramo(serie["indicador_id"], ambito, una.inicio + 1, una.inicio + 1)))
    posibles = [serie for concepto in conceptos for serie in catalogo.values()
                if serie["concepto"] == concepto and cubre(serie, crisis)]
    return max(posibles, key=lambda serie: sum(cubre(serie, una) for una in todas), default=None)


def medir(crisis, ambito, todas):
    """Lo que las series dicen de una crisis en un ámbito: [(serie, frase, fórmula)], con la fórmula vacía si no hay cuenta."""
    medidas = []
    con_signo = lambda numero: ("+" if numero > 0 else "") + series.en_texto(numero)    # noqa: E731
    desde = hasta = None

    pib = serie_para(PIB, ambito, crisis, todas)
    if pib:
        clave = pib["indicador_id"]
        desde = partida(clave, ambito, crisis.inicio)
        siguientes = series.tramo(clave, ambito, desde + 1, desde + series.HORIZONTE)
        valores = {anio: dato["valor"] for anio, dato in siguientes.items()}
        de_partida = series.valor(clave, ambito, desde)["valor"]
        peor = min(valores, key=valores.get)
        if valores[peor] < de_partida:
            hasta = peor
            posteriores = series.tramo(clave, ambito, peor + 1, peor + 100)
            vuelta = next((anio for anio in sorted(posteriores) if posteriores[anio]["valor"] >= de_partida), None)
            caida = con_signo(series.variacion(de_partida, valores[peor]))
            medidas.append((pib, f"Caída de {desde} a {peor}, el peor de los {series.HORIZONTE} años siguientes: {caida} %; "
                            + (f"volvió al nivel de {desde} en {vuelta}, {vuelta - desde} años después" if vuelta else
                               f"en {max(posteriores, default=peor)}, último año con dato, seguía por debajo del nivel de {desde}"),
                            f"100 · (X_{peor} / X_{desde} − 1)"))
        else:
            hasta = max(valores)
            medidas.append((pib, f"No bajó del nivel de {desde} en ninguno de los {len(valores)} años siguientes", ""))

    paro = serie_para(PARO, ambito, crisis, todas)
    if paro:
        clave = paro["indicador_id"]
        antes = partida(clave, ambito, crisis.inicio, min)
        datos = series.tramo(clave, ambito, antes, antes + series.HORIZONTE)
        techo = max(datos, key=lambda anio: datos[anio]["valor"])
        # De un año incompleto se dice: el paro de 1929 es la media de los 9 meses que da la fuente.
        con_detalle = lambda anio: (series.en_texto(datos[anio]["valor"])    # noqa: E731
                                    + (f", {datos[anio]['detalle']}" if "meses con dato" in datos[anio]["detalle"] else ""))
        if techo == antes:
            medidas.append((paro, f"No subió del nivel de {antes} ({con_detalle(antes)}) en los {series.HORIZONTE} años siguientes", ""))
        else:
            subida = con_signo(datos[techo]["valor"] - datos[antes]["valor"])
            medidas.append((paro, f"Subida de {antes} ({con_detalle(antes)}) a {techo} ({con_detalle(techo)}), el máximo de los "
                            f"{series.HORIZONTE} años siguientes: {subida} puntos", f"U_{techo} − U_{antes}"))

    precios = serie_para(PRECIOS, ambito, crisis, todas) if desde else None
    calculo = precios and series.entre(precios["indicador_id"], ambito, desde, hasta)
    if calculo:
        medidas.append((precios, f"{calculo['nombre']}: {con_signo(calculo['valor'])} %", calculo["formula"]))
    return medidas
