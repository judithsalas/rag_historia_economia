"""Paso 2: Clío rellena los seis campos de cada padre del corpus.

Uso:
    python src/2_procesar_conocimiento.py               recoge los lotes terminados, dice lo que falta y escribe las salidas
    python src/2_procesar_conocimiento.py --enviar      además pide los padres que falten (con la API de Claude, CUESTA DINERO)
    python src/2_procesar_conocimiento.py --esperar     no acaba hasta que los lotes enviados han terminado
    python src/2_procesar_conocimiento.py --limite 5    con --enviar o --reintentar: como mucho 5 padres, para probar
    python src/2_procesar_conocimiento.py --uno-a-uno   con --enviar: de uno en uno en vez de en un lote
    python src/2_procesar_conocimiento.py --reintentar  vuelve a pedir, de uno en uno, las respuestas no válidas
    python src/2_procesar_conocimiento.py --revisar     enseña 10 padres al azar con su respuesta

Sin --enviar ni --reintentar el script no pide nada a ningún modelo: se puede repetir
las veces que haga falta.

Un lote es un envío de muchas peticiones a la vez a la API de Claude: cuesta la mitad
que pedirlas una a una y las respuestas llegan después, casi siempre en menos de una
hora. El lote vive en la API: aunque este script se pare, no se pierde, y al repetir el
comando se recoge. Con un modelo de Ollama (clio.MODELO) no hay lotes: se pide de uno
en uno.

Cada respuesta se guarda en una línea de data/processed/02_respuestas_clio.jsonl, a la
que solo se añade. Una respuesta vale para un padre mientras no cambien el modelo, el
prompt, el texto del padre ni las opciones (clio.huella).

Salidas:
    data/processed/02_conocimiento.json     cada padre con su texto, sus metadatos y los seis campos
    data/processed/tabla_conocimiento.csv   una fila por padre; las listas, unidas con «|»
    evaluation/qa_generadas.jsonl           una línea por par: pregunta, respuesta, id_chunk
    data/processed/02_informe.json          control de calidad y coste
"""

import argparse
import csv
import json
import random
import sys
import time
from collections import Counter
from datetime import datetime, timezone

import ollama

import clio
from muestra_clio import PROCESADOS, RAIZ, SEMILLA, leer_padres

RESPUESTAS = PROCESADOS / "02_respuestas_clio.jsonl"
LOTES = PROCESADOS / "02_lotes.json"
CONOCIMIENTO = PROCESADOS / "02_conocimiento.json"
TABLA = PROCESADOS / "tabla_conocimiento.csv"
INFORME = PROCESADOS / "02_informe.json"
PARES = RAIZ / "evaluation" / "qa_generadas.jsonl"
CORPUS = RAIZ / "data" / "catalog" / "corpus.csv"

PAUSA = 60       # segundos entre dos consultas del estado de un lote
MAX_FALLOS = 30  # consultas fallidas seguidas que se aguantan esperando un lote (un corte de red no lo pierde)
A_REVISAR = 10   # padres que enseña --revisar
COLUMNAS = ["id_padre", "documento_id", "titulo", "seccion", "subsecciones", "idioma", "url", "temas",
            "n_palabras", "titulo_tema", "entidades_clave", "resumen_tecnico", "resumen_didactico",
            "ecuaciones_relevantes", "n_pares", "modelo_clio"]


def ahora():
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def relativa(ruta):
    return ruta.relative_to(RAIZ)


def leer_respuestas(huellas):
    """Lee el fichero de respuestas.

    Devuelve (vigentes, todas): la última respuesta de cada padre que vale para lo que hoy
    se le pediría ({id_padre: respuesta}) y todas las líneas del fichero.
    """
    vigentes, todas = {}, []
    if not RESPUESTAS.exists():
        return vigentes, todas
    with RESPUESTAS.open(encoding="utf-8") as fichero:
        for n, linea in enumerate(fichero, 1):
            try:
                respuesta = json.loads(linea)
            except json.JSONDecodeError:
                sys.exit(f"La línea {n} de {relativa(RESPUESTAS)} no es JSON. Bórrala y repite.")
            todas.append(respuesta)
            if respuesta["modelo"] == clio.MODELO and huellas.get(respuesta["id_padre"]) == respuesta["huella"]:
                vigentes[respuesta["id_padre"]] = respuesta
    return vigentes, todas


def leer_lotes():
    return json.loads(LOTES.read_text(encoding="utf-8")) if LOTES.exists() else []


def guardar_lotes(lotes):
    # Se escribe aparte y se cambia de nombre: si el script se para a medias, queda el fichero anterior
    provisional = LOTES.with_suffix(".tmp")
    provisional.write_text(json.dumps(lotes, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    provisional.replace(LOTES)


def guardar(fichero, respuesta, padre, datos_o_error, tecnica):
    """Completa la línea de una respuesta, con sus indicadores si vale, y la añade al fichero."""
    if isinstance(datos_o_error, clio.RespuestaInvalida):
        # Una respuesta que no sirve también se guarda: se ha pagado y se puede reintentar
        respuesta["error"] = str(datos_o_error)
    else:
        respuesta |= {"datos": datos_o_error, "indicadores": clio.medir(padre, datos_o_error)}
    if tecnica:
        respuesta["tecnica"] = tecnica
    fichero.write(json.dumps(respuesta, ensure_ascii=False) + "\n")
    fichero.flush()
    return respuesta


def uno_a_uno(padres, huellas, vigentes, todas):
    """Pide los padres de uno en uno y guarda cada respuesta al llegar."""
    with RESPUESTAS.open("a", encoding="utf-8") as fichero:
        for n, padre in enumerate(padres, 1):
            respuesta = {"modelo": clio.MODELO, "id_padre": padre["id_padre"], "huella": huellas[padre["id_padre"]],
                         "fecha": ahora(), "lote": None}
            try:
                datos, tecnica = clio.organizar(padre, clio.MODELO)
            except clio.RespuestaInvalida as error:
                datos, tecnica = error, None
            vigentes[padre["id_padre"]] = guardar(fichero, respuesta, padre, datos, tecnica)
            todas.append(respuesta)
            nota = f"NO VÁLIDA: {respuesta['error']}" if "error" in respuesta else f"{tecnica['segundos']:>5.1f} s"
            print(f"  {n:>4}/{len(padres)}  {padre['titulo'][:40]:40}  {nota}")


def enviar(padres, huellas, lotes, vigentes):
    """Envía los padres en un lote a la API de Claude y apunta el lote."""
    cliente = clio.cliente_claude()
    pedidos = [{"custom_id": padre["id_padre"], "params": clio.pedido_claude(padre, clio.MODELO)} for padre in padres]
    pagadas = [clio.dolares(respuesta["tecnica"]) for respuesta in vigentes.values() if "tecnica" in respuesta]
    if pagadas and None not in pagadas:
        previsto = sum(pagadas) / len(pagadas) * len(padres) * clio.REBAJA_LOTE
        print(f"Coste previsto del lote, por lo que han costado las {len(pagadas)} respuestas guardadas: {previsto:.2f} $")
    with clio.avisos_de_claude():
        lote = cliente.messages.batches.create(requests=pedidos)
    # Se apunta nada más crearlo: sin su identificador no se podrían recoger las respuestas
    lotes.append({"id": lote.id, "modelo": clio.MODELO, "enviado": ahora(), "recogido": None, "recuento": None,
                  "pedidos": {padre["id_padre"]: huellas[padre["id_padre"]] for padre in padres}})
    guardar_lotes(lotes)
    print(f"Enviado el lote {lote.id} con {len(padres)} padres a {clio.MODELO}.")


def recoger(lote, lotes, por_id, huellas, vigentes, todas):
    """Si el lote ha terminado, guarda sus respuestas y lo marca como recogido. Devuelve si había terminado."""
    cliente = clio.cliente_claude()
    with clio.avisos_de_claude():
        estado = cliente.messages.batches.retrieve(lote["id"])
    cuenta = estado.request_counts
    if estado.processing_status != "ended":
        print(f"Lote {lote['id']}: en curso ({cuenta.processing} por procesar, {cuenta.succeeded} hechas, "
              f"{cuenta.errored} con error).")
        return False
    # Si una recogida anterior se paró a medias, lo que ya se guardó de este lote no se repite
    guardadas = {respuesta["id_padre"] for respuesta in todas if respuesta.get("lote") == lote["id"]}
    fallos, primer_error = Counter(), None
    with RESPUESTAS.open("a", encoding="utf-8") as fichero, clio.avisos_de_claude():
        for resultado in cliente.messages.batches.results(lote["id"]):
            padre, huella = por_id.get(resultado.custom_id), lote["pedidos"].get(resultado.custom_id)
            if padre is None or huella is None or resultado.custom_id in guardadas:
                continue
            if resultado.result.type != "succeeded":
                # Petición con error, caducada o cancelada: no se cobra y el padre vuelve a quedar pendiente
                fallos[resultado.result.type] += 1
                primer_error = primer_error or getattr(resultado.result, "error", None)
                continue
            texto, pega, consumo = clio.leer_mensaje(resultado.result.message)
            tecnica = {"modelo": lote["modelo"], "segundos": None, **consumo}
            try:
                datos = clio.datos_de(texto, pega)
            except clio.RespuestaInvalida as error:
                datos = error
            respuesta = {"modelo": lote["modelo"], "id_padre": padre["id_padre"], "huella": huella,
                         "fecha": ahora(), "lote": lote["id"]}
            guardar(fichero, respuesta, padre, datos, tecnica)
            todas.append(respuesta)
            if lote["modelo"] == clio.MODELO and huellas[padre["id_padre"]] == huella:
                vigentes[padre["id_padre"]] = respuesta
    lote["recogido"] = ahora()
    lote["recuento"] = {"hechas": cuenta.succeeded, "con_error": cuenta.errored, "caducadas": cuenta.expired,
                        "canceladas": cuenta.canceled}
    guardar_lotes(lotes)
    print(f"Lote {lote['id']}: recogido. {cuenta.succeeded} respuestas"
          + (f"; sin respuesta {dict(fallos)}: esos padres quedan pendientes" if fallos else "") + ".")
    if primer_error:
        print(f"  Primer error que da la API: {str(primer_error)[:300]}")
    return True


def recoger_lotes(lotes, por_id, huellas, vigentes, todas, esperar):
    """Recoge los lotes terminados. Con esperar, no vuelve hasta que han terminado todos."""
    fallos = 0
    while en_curso := [lote for lote in lotes if not lote["recogido"]]:
        try:
            terminados = [recoger(lote, lotes, por_id, huellas, vigentes, todas) for lote in en_curso]
        except clio.FalloDelServicio as error:
            fallos += 1
            if not esperar or fallos > MAX_FALLOS:
                raise
            print(f"  ({error}; se vuelve a intentar dentro de {PAUSA} s)")
        else:
            fallos = 0
            if all(terminados) or not esperar:
                return
        time.sleep(PAUSA)


def unir(lista):
    """Une una lista en una celda con «|», como las listas del catálogo."""
    return "|".join(" ".join(str(elemento).replace("|", "/").split()) for elemento in lista)


def escribir_salidas(padres, vigentes, todas, lotes):
    """Escribe el conocimiento, la tabla, los pares y el informe con las respuestas válidas que haya."""
    with CORPUS.open(encoding="utf-8-sig", newline="") as fichero:
        del_corpus = {fila["documento_id"] for fila in csv.DictReader(fichero)}
    validas = [(padre, vigentes[padre["id_padre"]]) for padre in padres if "datos" in vigentes.get(padre["id_padre"], {})]
    if not validas:
        print("Todavía no hay ninguna respuesta válida: no se escribe ninguna salida.")
        return
    conocimiento, tabla, pares = [], [], []
    for padre, respuesta in validas:
        datos = respuesta["datos"]
        documento = padre.get("documento_id") or f"wiki_{padre['idioma']}_{padre['pageid']}"
        if documento not in del_corpus:
            sys.exit(f"El padre {padre['id_padre']} es del documento «{documento}», que no está en {relativa(CORPUS)}.")
        conocimiento.append({**padre, **datos, "modelo_clio": respuesta["modelo"], "fecha_clio": respuesta["fecha"]})
        tabla.append({
            "id_padre": padre["id_padre"], "documento_id": documento, "titulo": padre["titulo"],
            "seccion": padre["seccion"], "subsecciones": unir(padre["subsecciones"]), "idioma": padre["idioma"],
            "url": padre["url"], "temas": unir(padre["temas"]), "n_palabras": padre["n_palabras"],
            "titulo_tema": unir([datos["titulo_tema"]]), "entidades_clave": unir(datos["entidades_clave"]),
            "resumen_tecnico": " ".join(datos["resumen_tecnico"].split()),
            "resumen_didactico": " ".join(datos["resumen_didactico"].split()),
            "ecuaciones_relevantes": unir(f"{e['nombre']}: {e['latex']}" for e in datos["ecuaciones_relevantes"]),
            "n_pares": len(datos["qa_pares"]), "modelo_clio": respuesta["modelo"],
        })
        pares += [{"pregunta": par["pregunta"], "respuesta": par["respuesta"], "id_chunk": padre["id_padre"]}
                  for par in datos["qa_pares"]]

    CONOCIMIENTO.write_text(json.dumps(conocimiento, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    with TABLA.open("w", encoding="utf-8-sig", newline="") as fichero:
        escritor = csv.DictWriter(fichero, fieldnames=COLUMNAS, lineterminator="\n")
        escritor.writeheader()
        escritor.writerows(tabla)
    PARES.write_text("".join(json.dumps(par, ensure_ascii=False) + "\n" for par in pares), encoding="utf-8")

    indicadores = {padre["id_padre"]: respuesta["indicadores"] for padre, respuesta in validas}
    entidades = sum(i["entidades"] for i in indicadores.values())
    literales = sum(i["entidades_literales"] for i in indicadores.values())
    suyas = [respuesta for respuesta in todas if respuesta["modelo"] == clio.MODELO and "tecnica" in respuesta]
    costes = [clio.dolares(respuesta["tecnica"], en_lote=bool(respuesta["lote"])) for respuesta in suyas]
    informe = {
        "modelo": clio.MODELO,
        "fecha": ahora(),
        "padres": len(padres),
        "con_respuesta_valida": len(validas),
        "no_validas": {id_padre: respuesta["error"] for id_padre, respuesta in vigentes.items() if "error" in respuesta},
        "sin_respuesta": [padre["id_padre"] for padre in padres if padre["id_padre"] not in vigentes],
        "entidades": entidades,
        "entidades_literales": literales,
        "padres_con_entidades_no_literales": [i for i, v in indicadores.items() if v["entidades_literales"] < v["entidades"]],
        "padres_con_cifras_ajenas": [i for i, v in indicadores.items() if v["cifras_ajenas"]],
        "padres_con_resumenes_no_en_espanol": [i for i, v in indicadores.items() if v["idioma_resumenes"] != "es"],
        "padres_con_resumen_vacio": [i for i, v in indicadores.items() if v["resumenes_vacios"]],
        "padres_sin_pares": [i for i, v in indicadores.items() if v["pares"] == 0],
        "padres_con_ecuaciones": [i for i, v in indicadores.items() if v["ecuaciones"]],
        "pares": len(pares),
        # Todo lo pedido a este modelo, también lo repetido y lo que no valió
        "respuestas_pagadas": len(suyas),
        "tokens_prompt": sum(respuesta["tecnica"]["tokens_prompt"] for respuesta in suyas),
        "tokens_salida": sum(respuesta["tecnica"]["tokens_salida"] for respuesta in suyas),
        "dolares": None if None in costes else round(sum(costes), 2),
        "lotes": [{nombre: lote[nombre] for nombre in ("id", "modelo", "enviado", "recogido", "recuento")} for lote in lotes],
    }
    INFORME.write_text(json.dumps(informe, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    faltan = len(padres) - len(validas)
    print(f"\n{clio.MODELO}: {len(validas)} de {len(padres)} padres con sus seis campos"
          + (f". FALTAN {faltan}: {len(informe['no_validas'])} con respuesta no válida y "
             f"{len(informe['sin_respuesta'])} sin respuesta" if faltan else "") + ".")
    if validas:
        print(f"  entidades que están letra a letra en su fragmento: {literales} de {entidades} ({literales / max(entidades, 1):.1%})")
        for nombre in ("padres_con_cifras_ajenas", "padres_con_resumenes_no_en_espanol", "padres_con_resumen_vacio",
                       "padres_sin_pares", "padres_con_ecuaciones"):
            print(f"  {nombre.replace('_', ' ')}: {len(informe[nombre])}")
        print(f"  pares de pregunta y respuesta: {len(pares)}")
    if informe["dolares"] is not None:
        print(f"  gastado con {clio.MODELO}: {informe['dolares']:.2f} $ en {len(suyas)} respuestas")
    print(f"Escritos {relativa(CONOCIMIENTO)}, {relativa(TABLA)}, {relativa(PARES)} y {relativa(INFORME)}")


def revisar(padres, vigentes):
    """Enseña unos padres al azar con su respuesta, siempre los mismos, para la revisión a mano."""
    validas = [padre for padre in sorted(padres, key=lambda padre: padre["id_padre"])
               if "datos" in vigentes.get(padre["id_padre"], {})]
    if not validas:
        sys.exit("Todavía no hay ninguna respuesta válida que revisar.")
    for n, padre in enumerate(random.Random(SEMILLA).sample(validas, min(A_REVISAR, len(validas))), 1):
        respuesta = vigentes[padre["id_padre"]]
        print(f"\n{'=' * 30} {n} de {min(A_REVISAR, len(validas))} {'=' * 30}")
        clio.mostrar(padre, respuesta["datos"], respuesta["tecnica"])


def main():
    parser = argparse.ArgumentParser(description="Paso 2: Clío rellena los seis campos de cada padre.")
    parser.add_argument("--enviar", action="store_true", help="pide los padres que falten (con la API de Claude cuesta dinero)")
    parser.add_argument("--esperar", action="store_true", help="espera a que los lotes enviados terminen")
    parser.add_argument("--limite", type=int, help="pide como mucho este número de padres")
    parser.add_argument("--uno-a-uno", action="store_true", help="con --enviar: de uno en uno, sin lote")
    parser.add_argument("--reintentar", action="store_true", help="vuelve a pedir las respuestas no válidas")
    parser.add_argument("--revisar", action="store_true", help="enseña unos padres al azar con su respuesta")
    args = parser.parse_args()
    if not clio.MODELO:
        sys.exit(clio.SIN_MODELO)

    padres = leer_padres()
    por_id = {padre["id_padre"]: padre for padre in padres}
    huellas = {padre["id_padre"]: clio.huella(padre, clio.MODELO) for padre in padres}
    vigentes, todas = leer_respuestas(huellas)
    if args.revisar:
        return revisar(padres, vigentes)
    lotes = leer_lotes()
    try:
        recoger_lotes(lotes, por_id, huellas, vigentes, todas, args.esperar)
        en_lote = {id_padre for lote in lotes if not lote["recogido"] for id_padre in lote["pedidos"]}
        if args.reintentar:
            pendientes = [padre for padre in padres if "error" in vigentes.get(padre["id_padre"], {})]
        else:
            pendientes = [padre for padre in padres if padre["id_padre"] not in vigentes and padre["id_padre"] not in en_lote]
        pendientes = pendientes[:args.limite]
        print(f"{clio.MODELO}: {len(vigentes)} padres con respuesta guardada, {len(en_lote)} en un lote en curso, "
              f"{len(pendientes)} {'con respuesta no válida' if args.reintentar else 'sin pedir'}.")
        if not pendientes or not (args.enviar or args.reintentar):
            pass
        elif args.reintentar or args.uno_a_uno or not clio.es_de_claude(clio.MODELO):
            uno_a_uno(pendientes, huellas, vigentes, todas)
        elif en_lote:
            print("Hay un lote en curso: los que faltan se envían cuando se haya recogido.")
        else:
            enviar(pendientes, huellas, lotes, vigentes)
            if args.esperar:
                recoger_lotes(lotes, por_id, huellas, vigentes, todas, True)
            else:
                print("Repite el comando dentro de un rato para recoger las respuestas (o usa --esperar).")
    except KeyboardInterrupt:
        sys.exit("\nInterrumpido. Lo recibido está guardado y los lotes enviados siguen en la API: repite el comando.")
    except clio.FalloDelServicio as error:
        sys.exit(f"No se ha podido hablar con el modelo: {error}. Lo recibido está guardado: repite el comando.")
    except ollama.ResponseError as error:
        sys.exit(f"Ollama ha dado un error: {error.error}. Lo recibido está guardado.")
    except ConnectionError:
        sys.exit("No hay respuesta de Ollama en http://localhost:11434: abre la aplicación y repite.")
    escribir_salidas(padres, vigentes, todas, lotes)


if __name__ == "__main__":
    main()
