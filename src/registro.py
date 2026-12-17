"""Registro de consultas: cada pregunta respondida deja una línea en logs/consultas.jsonl.

Sirve para contestar, con la respuesta ya dada, de dónde salieron las evidencias, qué se envió
al modelo y cuánto se tardó. De él salen también las últimas respuestas en una hoja de
cálculo, para copiarlas en la plantilla de la entrega.

Uso:
    python src/registro.py                 las últimas consultas, una por línea
    python src/registro.py --excel         escribe logs/respuestas.xlsx con las 5 últimas
    python src/registro.py --excel --ultimas 8 --salida otra.xlsx

Cada línea del registro es un objeto JSON:
    fecha        en hora universal, con la forma 2026-12-16T18:05:14Z
    pregunta, tipo (lo que pide; el camino va en lectura), modelo (null si no se llamó a ninguno),
    abstencion, motivo,
    respuesta (el texto completo, con sus referencias), segundos, minimo (de similitud), avisos
    lectura      lo que las reglas entendieron de la pregunta
    evidencias   por cada documento recuperado: n, id_padre, titulo, lugar, url, similitud,
                 n_hija, por_palabras (cómo se encontró), valida (se pasó al modelo) y citada
    llamada      null, o lo que se envió al modelo: modelo, prompt, crudo (lo que devolvió antes
                 de comprobarlo), tokens_prompt, tokens_salida, segundos, rapido y dolares

El fichero solo crece: nunca se reescribe una línea. No va a git: lleva texto de los
documentos y lo que se ha preguntado.
"""

import argparse
import json
import sys
from datetime import datetime, timezone

from openpyxl import Workbook
from openpyxl.cell.cell import ILLEGAL_CHARACTERS_RE
from openpyxl.styles import Alignment, Font

import clio
import consulta
import prompts
from troceado import RAIZ

RUTA = RAIZ / "logs" / "consultas.jsonl"
EXCEL = RAIZ / "logs" / "respuestas.xlsx"
ULTIMAS = 5                 # respuestas de la demostración
FORMA_FECHA = "%Y-%m-%dT%H:%M:%SZ"
# Hojas del libro: título de cada columna y su ancho, en caracteres
RESPUESTAS = [("N.º", 6), ("Fecha y hora", 17), ("Pregunta", 45), ("Respuesta", 110), ("Referencias", 80),
              ("Evidencia insuficiente", 13), ("Motivo de la abstención", 45), ("Tipo de pregunta", 14),
              ("Modelo que redacta", 20), ("Segundos", 10)]
EVIDENCIAS = [("Pregunta n.º", 10), ("Evidencia", 10), ("Documento", 45), ("Sección o páginas", 45), ("Similitud", 10),
              ("Encontrada por", 12), ("Pasada al modelo", 10), ("Citada en la respuesta", 12), ("Dirección", 60)]


def coste(llamada):
    """Dólares de una llamada a un modelo de la API (None si el modelo es local o no se sabe lo que consumió)."""
    if llamada.get("tokens_prompt") is None or llamada.get("tokens_salida") is None:
        return None
    dolares = clio.dolares(llamada)
    return None if dolares is None else round(dolares * (consulta.RECARGO_RAPIDO if llamada.get("rapido") else 1), 6)


def apunte_de(pregunta, resultado):
    """Lo que se guarda de una respuesta de `consulta.responder`, en tipos que caben en JSON."""
    llamada = resultado["llamada"] and {**resultado["llamada"], "dolares": coste(resultado["llamada"])}
    evidencias = [{"n": evidencia["n"], "id_padre": evidencia["padre"]["id_padre"], "titulo": evidencia["padre"]["titulo"],
                   "lugar": consulta.lugar_de(evidencia["padre"]), "url": evidencia["padre"]["url"],
                   "similitud": evidencia["similitud"], "n_hija": evidencia["n_hija"],
                   "por_palabras": evidencia["por_palabras"], "valida": evidencia["valida"],
                   "citada": evidencia["n"] in resultado["citadas"]}
                  for evidencia in resultado["evidencias"]]
    return {"fecha": datetime.now(timezone.utc).strftime(FORMA_FECHA), "pregunta": pregunta,
            "tipo": resultado["lectura"]["pide"], "modelo": resultado["modelo"], "abstencion": resultado["abstencion"],
            "motivo": resultado["motivo"], "respuesta": resultado["respuesta"], "segundos": resultado["segundos"],
            "minimo": prompts.UMBRAL_SIMILITUD, "avisos": resultado["avisos"], "lectura": resultado["lectura"],
            "evidencias": evidencias, "llamada": llamada}


def apuntar(pregunta, resultado):
    """Añade la respuesta al registro y devuelve lo apuntado."""
    apunte = apunte_de(pregunta, resultado)
    RUTA.parent.mkdir(exist_ok=True)
    # Una sola escritura por línea: dos procesos que apunten a la vez no se mezclan.
    with RUTA.open("a", encoding="utf-8") as fichero:
        fichero.write(json.dumps(apunte, ensure_ascii=False) + "\n")
    return apunte


def leer():
    """Los apuntes del registro, del más antiguo al más reciente.

    Una línea que no es un objeto JSON (una escritura cortada a medias) se salta: por una línea
    rota no se quedan sin exportar las demás.
    """
    if not RUTA.exists():
        return []
    apuntes = []
    for linea in RUTA.read_text(encoding="utf-8").splitlines():
        try:
            apunte = json.loads(linea)
        except ValueError:
            continue
        if isinstance(apunte, dict) and "pregunta" in apunte and "respuesta" in apunte:
            apuntes.append(apunte)
    return apuntes


def ultimas(cuantas=ULTIMAS):
    """Los últimos apuntes, del más antiguo al más reciente."""
    return leer()[-cuantas:] if cuantas > 0 else []


def partes_de(respuesta):
    """(texto, referencias) de una respuesta: la lista «Referencias:» va al final y la escribe el código."""
    texto, _, referencias = respuesta.partition("\n\nReferencias:\n")
    return texto, referencias


def hora_local(fecha):
    """La fecha del registro (hora universal) en la hora de este ordenador, sin segundos."""
    return datetime.strptime(fecha, FORMA_FECHA).replace(tzinfo=timezone.utc).astimezone().strftime("%Y-%m-%d %H:%M")


def escribir_fila(hoja, valores):
    """Añade una fila. Un texto nunca se escribe como fórmula, aunque empiece por «=»: llega de fuera."""
    fila = hoja.max_row + 1
    for columna, valor in enumerate(valores, 1):
        if isinstance(valor, str):
            valor = ILLEGAL_CHARACTERS_RE.sub("", valor)   # caracteres de control que la hoja no admite
        celda = hoja.cell(fila, columna, valor)
        if isinstance(valor, str):
            celda.data_type = "s"
        celda.alignment = Alignment(wrap_text=True, vertical="top")


def nueva_hoja(libro, titulo, columnas):
    hoja = libro.create_sheet(titulo)
    for columna, (nombre, ancho) in enumerate(columnas, 1):
        celda = hoja.cell(1, columna, nombre)
        celda.font = Font(bold=True)
        celda.alignment = Alignment(wrap_text=True, vertical="top")
        hoja.column_dimensions[celda.column_letter].width = ancho
    hoja.freeze_panes = "A2"   # los títulos se quedan a la vista al bajar
    return hoja


def libro_de(apuntes):
    """Libro de Excel con dos hojas: una fila por respuesta y una fila por documento recuperado."""
    si_o_no = {True: "Sí", False: "No"}
    libro = Workbook()
    libro.remove(libro.active)
    respuestas = nueva_hoja(libro, "Respuestas", RESPUESTAS)
    evidencias = nueva_hoja(libro, "Evidencias", EVIDENCIAS)
    for numero, apunte in enumerate(apuntes, 1):
        texto, referencias = partes_de(apunte["respuesta"])
        escribir_fila(respuestas, [numero, hora_local(apunte["fecha"]), apunte["pregunta"], texto, referencias,
                                   si_o_no[apunte["abstencion"]], apunte["motivo"] if apunte["abstencion"] else "",
                                   apunte["tipo"], clio.nombre_de(apunte["modelo"] or "ninguno"), apunte["segundos"]])
        for evidencia in apunte["evidencias"]:
            escribir_fila(evidencias, [numero, evidencia["n"], evidencia["titulo"], evidencia["lugar"],
                                       evidencia["similitud"], "Palabras" if evidencia.get("por_palabras") else "Significado",
                                       si_o_no[evidencia["valida"]],
                                       si_o_no[evidencia["citada"]], evidencia["url"]])
    for celda in evidencias["E"][1:]:
        celda.number_format = "0.00"
    return libro


def main():
    lector = argparse.ArgumentParser(description="Registro de consultas: las últimas, o su hoja de cálculo.")
    lector.add_argument("--excel", action="store_true", help="escribe la hoja de cálculo con las últimas respuestas")
    lector.add_argument("--ultimas", type=int, default=ULTIMAS, help=f"cuántas (por defecto, {ULTIMAS})")
    lector.add_argument("--salida", default=str(EXCEL), help="fichero de la hoja de cálculo (por defecto, logs/respuestas.xlsx)")
    argumentos = lector.parse_args()
    apuntes = ultimas(argumentos.ultimas)
    if not apuntes:
        sys.exit(f"Todavía no hay ninguna consulta en {RUTA.relative_to(RAIZ)}.")
    for numero, apunte in enumerate(apuntes, 1):
        llamada = apunte["llamada"] or {}
        dolares = "" if llamada.get("dolares") is None else f" · {llamada['dolares']:.3f} $"
        print(f"{numero}. {hora_local(apunte['fecha'])} · {apunte['tipo']} · {apunte['modelo'] or 'sin modelo'} · "
              f"{apunte['segundos']} s{dolares}{' · ABSTENCIÓN' if apunte['abstencion'] else ''} · {apunte['pregunta']}")
    if argumentos.excel:
        libro_de(apuntes).save(argumentos.salida)
        print(f"Escrito {argumentos.salida} con {len(apuntes)} respuestas.")


if __name__ == "__main__":
    main()
