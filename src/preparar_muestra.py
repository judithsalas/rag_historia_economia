"""Paso 5: guarda unas respuestas para publicar la página sin servidor (en Vercel, por ejemplo).

Uso: python src/preparar_muestra.py

El sistema entero no cabe en un servidor de páginas: necesita la base vectorial, los embeddings y el modelo que
redacta. Lo que se publica es la misma página de web/ con respuestas ya dadas, en web/muestra.json: si la página no
encuentra el servidor local, ofrece esas preguntas. Nada se redacta de nuevo ni se gasta: se repite el camino de
cada pregunta con el texto que el modelo devolvió en la pasada (data/processed/06_respuestas_<pasada>.jsonl), y si
la respuesta no sale idéntica, el script para.

Publicar es distribuir: de cada documento solo se incluye el texto si su licencia lo permite (LIBRES). De los demás
quedan el título y la dirección. El texto enviado al modelo no se incluye, porque lleva dentro los documentos.
"""

import importlib
import json
import sys
from unittest import mock

import clio
import consulta
from muestra_clio import PROCESADOS, RAIZ

evaluar = importlib.import_module("6_evaluar")
servidor = importlib.import_module("5_servir")

PASADA = "segunda"
# Las ocho del enunciado, cuatro explicaciones más y dos que la base no puede responder
PREGUNTAS = ("P01", "P02", "P03", "P04", "P05", "P06", "P07", "P08", "P16", "P27", "P34", "P39", "P28", "P29")
LIBRES = ("CC BY-SA 4.0", "Dominio público")
SALIDA = RAIZ / "web" / "muestra.json"


def publicable(ficha, licencia):
    """La ficha de una evidencia con su licencia, y sin el texto si no se puede reproducir."""
    ficha = {**ficha, "licencia": licencia}
    if not licencia.startswith(LIBRES):
        for trozo in ("antes", "fragmento", "despues"):
            ficha.pop(trozo, None)
        ficha["reservado"] = True
    return ficha


def repetir(apunte, licencia_de):
    """Los avisos de una respuesta guardada, como los enviaría el servidor: sus etapas y, al final, la respuesta."""
    etapas = []

    def devolver(prompt, modelo, traza=None):
        if prompt != apunte["llamada"]["prompt"]:
            sys.exit(f"{apunte['id']}: lo que se enviaría hoy al modelo no es lo que se envió en la pasada. Hace falta otra pasada.")
        return apunte["llamada"]["crudo"]

    with mock.patch.object(consulta, "pedir", devolver):
        resultado = consulta.responder(apunte["pregunta"], apunte["modelo_pedido"], avisar=lambda etapa, **datos: etapas.append({"etapa": etapa, **datos}))
    if resultado["respuesta"] != apunte["respuesta"]:
        sys.exit(f"{apunte['id']}: la respuesta de hoy no es la que se guardó en la pasada. Hace falta otra pasada.")
    final = servidor.para_la_pagina(resultado)
    final["evidencias"] = [publicable(ficha, licencia_de(evidencia["padre"])) for ficha, evidencia in zip(final["evidencias"], resultado["evidencias"])]
    if final["enviado"]:
        final["enviado"] = {clave: apunte["llamada"][clave] for clave in ("tokens_prompt", "tokens_salida")}
    final["segundos"] = apunte["segundos"]   # lo que se tardó de verdad, no lo que cuesta repetirlo
    eventos = etapas + [{"etapa": "respuesta", **final}]
    for evento in eventos:
        if evento.get("modelo"):
            evento["modelo"] = clio.etiqueta(evento["modelo"])
    return eventos


def main():
    ruta = PROCESADOS / f"06_respuestas_{PASADA}.jsonl"
    if not ruta.exists():
        sys.exit(f"Falta {ruta.relative_to(RAIZ)}: ejecuta antes src/6_evaluar.py --pasada {PASADA}.")
    if not clio.MODELO:
        sys.exit("La muestra lleva las respuestas de la API: falta MODELO_API_CLAUDE en .env.")
    apuntes = {apunte["id"]: apunte for apunte in map(json.loads, ruta.read_text(encoding="utf-8").splitlines()) if apunte["modelo_pedido"] == clio.MODELO}
    inventario = evaluar.leer_csv(evaluar.CATALOGO / "documentos.csv")
    de_wikipedia = {(fila["idioma"], fila["pageid"]): fila["documento_id"] for fila in inventario if fila["tipo"] == "wikipedia"}
    licencias = {fila["documento_id"]: fila["licencia"] for fila in inventario}
    respuestas = {apuntes[uno]["pregunta"]: repetir(apuntes[uno], lambda padre: licencias[evaluar.documento_de(padre, de_wikipedia)]) for uno in PREGUNTAS}
    modelo = {"id": clio.etiqueta(clio.MODELO), "nombre": f"la {clio.nombre_de(clio.MODELO)}"}
    SALIDA.write_text(json.dumps({"modelo": modelo, "respuestas": respuestas}, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"{len(respuestas)} respuestas en {SALIDA.relative_to(RAIZ)} ({SALIDA.stat().st_size // 1024} KB)")


if __name__ == "__main__":
    main()
