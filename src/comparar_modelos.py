"""Compara modelos en el papel de Clío, sobre la muestra fija del Paso 2.

Uso:
    python src/comparar_modelos.py               pide a los modelos de MODELOS lo que falte y resume
    python src/comparar_modelos.py gemma4:12b    lo mismo, solo con los modelos que se nombren
    python src/comparar_modelos.py --resumen     no llama a ningún modelo: resume lo guardado

Cada respuesta se guarda al llegar, una por línea, en data/processed/02_comparacion_clio.jsonl.
Si el script se interrumpe, al repetirlo sigue donde iba: una respuesta no se vuelve a pedir
mientras no cambie lo que se pide (ver clio.huella). El recuento por modelo y grupo se
escribe en evaluation/comparacion_clio.csv.

Los modelos cuyo nombre empieza por «claude-» se piden a la API de Claude y cuestan
dinero (ver clio.PRECIOS); los demás, a Ollama en este ordenador. En la tabla, los de la
API no figuran con su identificador, sino por su tamaño (clio.etiqueta).
"""

import argparse
import csv
import json
import sys
import time
from collections import Counter
from datetime import datetime, timezone

import ollama

import clio
from muestra_clio import MUESTRA, PROCESADOS, leer_padres, origen
from troceado import RAIZ

# Cuatro modelos locales y, si .env lo nombra, el modelo mayor de la API de Claude. Los otros
# dos tamaños de la API se comparan nombrándolos al llamar al script.
MODELOS = ["llama3.2:3b", "qwen3.5:4b", "qwen3.5:9b", "gemma4:12b", *filter(None, [clio.DE_LA_API["mayor"]])]
RESPUESTAS = PROCESADOS / "02_comparacion_clio.jsonl"
RESUMEN = RAIZ / "evaluation" / "comparacion_clio.csv"
# Los casos elegidos por regla se cuentan aparte: no representan al corpus
DIFICIL = "dificil"

# Lo que se suma en cada grupo, y de dónde sale en una respuesta válida
SUMAS = {
    "entidades": lambda r: r["indicadores"]["entidades"],
    "entidades_literales": lambda r: r["indicadores"]["entidades_literales"],
    "con_cifras_ajenas": lambda r: bool(r["indicadores"]["cifras_ajenas"]),
    "resumenes_en_espanol": lambda r: r["indicadores"]["idioma_resumenes"] == "es",
    "con_resumen_vacio": lambda r: bool(r["indicadores"]["resumenes_vacios"]),
    "ecuaciones": lambda r: r["indicadores"]["ecuaciones"],
    "pares": lambda r: r["indicadores"]["pares"],
    # Sin la carga del modelo: si no, saldría perjudicado el primer padre de cada uno
    "segundos": lambda r: r["tecnica"]["segundos"] - r["tecnica"]["segundos_carga"],
    "tokens_prompt": lambda r: r["tecnica"]["tokens_prompt"],
    "tokens_salida": lambda r: r["tecnica"]["tokens_salida"],
}
COLUMNAS = ["modelo", "grupo", "padres", "validas", *SUMAS]

SIN_OLLAMA = "No hay respuesta de Ollama en http://localhost:11434: abre la aplicación y repite."


def leer_muestra(padres):
    """Filas de la muestra, cada una con su padre y con el grupo en que se cuenta."""
    if not MUESTRA.exists():
        sys.exit("Falta evaluation/muestra_clio.csv: ejecuta antes src/muestra_clio.py.")
    with MUESTRA.open(encoding="utf-8-sig", newline="") as fichero:
        filas = list(csv.DictReader(fichero))
    por_id = {padre["id_padre"]: padre for padre in padres}
    faltan = [fila["id_padre"] for fila in filas if fila["id_padre"] not in por_id]
    if faltan:
        sys.exit(f"{len(faltan)} padres de la muestra no están en data/processed (el primero, {faltan[0]}). "
                 "Si ha cambiado el corpus, la muestra se rehace con src/muestra_clio.py --rehacer.")
    for fila in filas:
        fila["padre"] = por_id[fila["id_padre"]]
        fila["grupo"] = fila["origen"] if fila["motivo"] == "azar" else DIFICIL
    return filas


def clave(modelo, padre):
    return modelo, padre["id_padre"], clio.huella(padre, modelo)


def leer_respuestas():
    """Respuestas ya guardadas: {(modelo, id_padre, huella): respuesta}."""
    respuestas = {}
    if not RESPUESTAS.exists():
        return respuestas
    with RESPUESTAS.open(encoding="utf-8") as fichero:
        for n, linea in enumerate(fichero, 1):
            try:
                respuesta = json.loads(linea)
            except json.JSONDecodeError:
                sys.exit(f"La línea {n} de {RESPUESTAS.relative_to(RAIZ)} no es JSON. "
                         "Bórrala y repite: esa respuesta se pedirá otra vez.")
            suya = respuesta["modelo"], respuesta["id_padre"], respuesta["huella"]
            if suya in respuestas:
                sys.exit(f"La línea {n} de {RESPUESTAS.relative_to(RAIZ)} repite una respuesta ya guardada.")
            respuestas[suya] = respuesta
    return respuestas


def pasar(modelo, muestra, respuestas):
    """Pide a un modelo los padres de la muestra que le falten y guarda cada respuesta al llegar."""
    pendientes = [fila for fila in muestra if clave(modelo, fila["padre"]) not in respuestas]
    print(f"\n{modelo}: {len(muestra) - len(pendientes)} respuestas guardadas, {len(pendientes)} por pedir")
    if not pendientes:
        return
    with RESPUESTAS.open("a", encoding="utf-8") as fichero:
        for n, fila in enumerate(pendientes, 1):
            padre = fila["padre"]
            respuesta = {"modelo": modelo, "id_padre": padre["id_padre"], "huella": clio.huella(padre, modelo),
                         "fecha": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")}
            inicio = time.perf_counter()
            try:
                datos, tecnica = clio.organizar(padre, modelo)
            except clio.RespuestaInvalida as error:
                # Una respuesta que no sirve también es un resultado: se guarda y no se repite
                respuesta |= {"error": str(error), "segundos": round(time.perf_counter() - inicio, 1)}
                nota = f"NO VÁLIDA: {error}"
            else:
                indicadores = clio.medir(padre, datos)
                respuesta |= {"datos": datos, "tecnica": tecnica, "indicadores": indicadores}
                nota = (f"entidades {indicadores['entidades_literales']}/{indicadores['entidades']}, "
                        f"pares {indicadores['pares']}, cifras ajenas {len(indicadores['cifras_ajenas'])}")
            fichero.write(json.dumps(respuesta, ensure_ascii=False) + "\n")
            fichero.flush()
            respuestas[clave(modelo, padre)] = respuesta
            segundos = respuesta["tecnica"]["segundos"] if "tecnica" in respuesta else respuesta["segundos"]
            print(f"  {n:>3}/{len(pendientes)}  {segundos:>5.1f} s  {fila['grupo']:8} {padre['titulo'][:30]:30}  {nota}")
    if not clio.es_de_claude(modelo):
        # Se saca el modelo de la memoria: el siguiente se mide sin compartirla con este
        ollama.generate(model=modelo, keep_alive=0)


def contar(modelo, muestra, respuestas):
    """Filas de la tabla de un modelo que tiene todas las respuestas: una por grupo."""
    suyas = [(fila["grupo"], respuestas[clave(modelo, fila["padre"])]) for fila in muestra]
    grupos = dict.fromkeys(grupo for grupo, _ in suyas if grupo != DIFICIL)
    filas = []
    for grupo in [*grupos, DIFICIL]:
        del_grupo = [respuesta for suyo, respuesta in suyas if suyo == grupo]
        validas = [respuesta for respuesta in del_grupo if "datos" in respuesta]
        fila = {"modelo": clio.etiqueta(modelo), "grupo": grupo, "padres": len(del_grupo), "validas": len(validas)}
        for nombre, valor in SUMAS.items():
            fila[nombre] = round(sum(valor(respuesta) for respuesta in validas), 1)
        if del_grupo:
            filas.append(fila)
    return filas


def estimar(modelo, filas, pesos):
    """Estima para el corpus entero con los grupos elegidos al azar.

    Cada origen aporta su media por padre con el peso que tiene en el corpus (pesos:
    padres por origen), no con el que tiene en la muestra, donde los orígenes pequeños
    están de más. Devuelve None si algún origen se ha quedado sin respuestas válidas.
    """
    estratos = [fila for fila in filas if fila["grupo"] != DIFICIL]
    if any(fila["validas"] == 0 for fila in estratos):
        return None
    total = sum(pesos[fila["grupo"]] for fila in estratos)

    def media(nombre):
        return sum(pesos[fila["grupo"]] * fila[nombre] / fila["validas"] for fila in estratos) / total

    return {
        # Cociente de dos medias: así no manda el padre que solo tiene una entidad
        "literales": media("entidades_literales") / media("entidades") if media("entidades") else float("nan"),
        "cifras_ajenas": media("con_cifras_ajenas"),
        "espanol": media("resumenes_en_espanol"),
        "pares": media("pares"),
        "segundos": media("segundos"),
        "horas": media("segundos") * total / 3600,
        # Lo que costaría el corpus entero, pidiendo los padres uno a uno; None si el modelo es local
        "dolares": (media("tokens_prompt") * clio.PRECIOS[modelo][0] + media("tokens_salida") * clio.PRECIOS[modelo][1])
                   * total / 1e6 if modelo in clio.PRECIOS else None,
    }


def resumir(muestra, respuestas, pesos):
    """Escribe la tabla de recuentos y enseña la estimación para el corpus."""
    tabla, completos = [], {}     # completos: modelo → sus filas
    for modelo in dict.fromkeys([*MODELOS, *(modelo for modelo, _, _ in respuestas)]):
        hechas = sum(clave(modelo, fila["padre"]) in respuestas for fila in muestra)
        if hechas == len(muestra):
            completos[modelo] = contar(modelo, muestra, respuestas)
            tabla += completos[modelo]
        elif hechas:
            print(f"\n{modelo}: incompleto, {hechas} de {len(muestra)} respuestas. Repite el comando para terminarlo.")
    if not completos:
        print("\nNingún modelo tiene todavía las respuestas de toda la muestra: no hay nada que resumir.")
        return
    with RESUMEN.open("w", encoding="utf-8-sig", newline="") as fichero:
        escritor = csv.DictWriter(fichero, fieldnames=COLUMNAS, lineterminator="\n")
        escritor.writeheader()
        escritor.writerows(tabla)

    al_azar = sum(fila["grupo"] != DIFICIL for fila in muestra)
    print(f"\nEstimación para el corpus ({al_azar} padres al azar; cada origen pesa lo que pesa en el corpus):")
    print(f"  {'modelo':18}{'válidas':>9}{'entidades':>11}{'con cifras':>12}{'resúmenes':>12}"
          f"{'pares por':>11}{'segundos':>11}{'horas para':>12}{'dólares para':>14}")
    print(f"  {'':18}{'':>9}{'literales':>11}{'ajenas':>12}{'en español':>12}"
          f"{'padre':>11}{'por padre':>11}{'el corpus':>12}{'el corpus':>14}")
    for modelo, filas in completos.items():
        validas = f"{sum(fila['validas'] for fila in filas)}/{len(muestra)}"
        e = estimar(modelo, filas, pesos)
        if e is None:
            print(f"  {modelo:18}{validas:>9}  algún origen no tiene respuestas válidas: no se puede estimar")
            continue
        dolares = "local" if e["dolares"] is None else f"{e['dolares']:.0f}"
        print(f"  {modelo:18}{validas:>9}{e['literales']:>11.0%}{e['cifras_ajenas']:>12.0%}{e['espanol']:>12.0%}"
              f"{e['pares']:>11.1f}{e['segundos']:>11.1f}{e['horas']:>12.1f}{dolares:>14}")

    dificiles = [fila for fila in muestra if fila["grupo"] == DIFICIL]
    if dificiles:
        print("\nCasos difíciles: pares que escribe cada modelo y, entre paréntesis, cifras ajenas")
        print(f"  {'':46}" + "".join(f"{modelo:>17}" for modelo in completos))
        for fila in dificiles:
            celdas = []
            for modelo in completos:
                respuesta = respuestas[clave(modelo, fila["padre"])]
                if "datos" in respuesta:
                    indicadores = respuesta["indicadores"]
                    celdas.append(f"{indicadores['pares']} ({len(indicadores['cifras_ajenas'])})")
                else:
                    celdas.append("no válida")
            print(f"  {fila['motivo']:13}{fila['n_palabras']:>4} pal  {fila['titulo'][:24]:24}"
                  + "".join(f"{celda:>17}" for celda in celdas))
    print(f"\nRecuentos en {RESUMEN.relative_to(RAIZ)}; respuestas completas en {RESPUESTAS.relative_to(RAIZ)}")


def main():
    parser = argparse.ArgumentParser(description="Compara modelos de Ollama sobre la muestra fija de Clío.")
    parser.add_argument("modelos", nargs="*", default=MODELOS,
                        help="modelos a los que se pregunta (por defecto, los de MODELOS)")
    parser.add_argument("--resumen", action="store_true",
                        help="no llama a ningún modelo: resume lo guardado")
    args = parser.parse_args()

    padres = leer_padres()
    muestra = leer_muestra(padres)
    respuestas = leer_respuestas()
    if not args.resumen:
        try:
            locales = [modelo for modelo in args.modelos if not clio.es_de_claude(modelo)]
            instalados = {modelo.model for modelo in ollama.list().models} if locales else set()
            faltan = [modelo for modelo in locales if modelo not in instalados]
            if faltan:
                sys.exit(f"No están en Ollama: {', '.join(faltan)}. Los nombres salen con «ollama list»; "
                         "un modelo se descarga con «ollama pull».")
            for modelo in args.modelos:
                pasar(modelo, muestra, respuestas)
        except KeyboardInterrupt:
            sys.exit("\nInterrumpido. Lo respondido está guardado: repite el comando para seguir.")
        except ConnectionError:
            sys.exit(SIN_OLLAMA)
        except ollama.ResponseError as error:
            sys.exit(f"Ollama ha dado un error: {error.error}. Lo respondido está guardado.")
        except clio.FalloDelServicio as error:
            sys.exit(f"No se ha podido preguntar al modelo: {error}. Lo respondido está guardado.")
    resumir(muestra, respuestas, Counter(origen(padre) for padre in padres))


if __name__ == "__main__":
    main()
