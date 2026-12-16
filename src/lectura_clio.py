"""Lectura a ciegas de las respuestas de Clío: cuaderno, hoja de marcas y resultado.

Uso:
    python src/lectura_clio.py               prepara el cuaderno y la hoja de marcas
    python src/lectura_clio.py --rehacer     los prepara otra vez (se pierden las marcas que hubiera)
    python src/lectura_clio.py --resultado   lee la hoja rellena y cuenta por modelo

Se leen unos pocos padres de la muestra, cada uno con la respuesta de todos los modelos.
En el cuaderno (data/processed/02_lectura_clio.html) cada respuesta lleva una letra en vez
del nombre del modelo, y el reparto de letras cambia de un padre a otro. Las marcas se
escriben en evaluation/lectura_clio.csv, sustituyendo cada «?» por 1 o por 0. Qué modelo
es cada letra queda en data/processed/02_lectura_clio_clave.json: no se abre hasta acabar.
"""

import argparse
import csv
import io
import json
import random
import string
import sys
from html import escape

import clio
import prompts
from comparar_modelos import MODELOS, clave, leer_muestra, leer_respuestas
from muestra_clio import AL_AZAR, DIFICILES, PROCESADOS, SEMILLA, leer_padres
from troceado import IDIOMAS, RAIZ

CUADERNO = PROCESADOS / "02_lectura_clio.html"
CLAVE = PROCESADOS / "02_lectura_clio_clave.json"
HOJA = RAIZ / "evaluation" / "lectura_clio.csv"
RESULTADO = RAIZ / "evaluation" / "lectura_clio_resultado.csv"

POR_ORIGEN = 2    # padres al azar que se leen de cada origen
PENDIENTE = "?"   # lo que hay en la hoja donde falta una marca
EMPATE = 2        # con esta diferencia de respuestas fieles, o menos, la lectura no decide

# Las tres marcas de cada respuesta: 1 si se cumple, 0 si no
MARCAS = {
    "resumen_fiel": "Los dos resúmenes dicen solo lo que dice el fragmento, y no cambian el sentido de "
                    "ninguna cifra ni de ningún hecho.",
    "pares_correctos": "Todas las respuestas de los pares son correctas según el fragmento, y las preguntas "
                       "se entienden sin tenerlo delante. Si no hay pares: 1 cuando el fragmento no daba "
                       "para ninguno, 0 cuando sí daba.",
    "espanol_correcto": "Está escrito en español correcto: sin frases a medias en otro idioma y sin palabras "
                        "inventadas. Los nombres propios y las entidades en su idioma original no son un fallo.",
}
# Una respuesta cuenta como fiel si tiene un 1 en estas dos
FIEL = ("resumen_fiel", "pares_correctos")
COLUMNAS = ["n", "id_padre", "letra", *MARCAS, "notas"]

ESTILO = """
:root { color-scheme: light dark; }
body { background: Canvas; color: CanvasText; font: 17px/1.55 system-ui, sans-serif;
       max-width: 46rem; margin: 2rem auto; padding: 0 1rem; }
h1, h2, h3 { line-height: 1.25; text-wrap: balance; }
h2 { margin-top: 4rem; padding-top: 1rem; border-top: 3px solid CanvasText; }
.dato { color: GrayText; font-size: 0.9em; }
.fragmento { white-space: pre-wrap; padding: 1rem; border-left: 4px solid GrayText;
             background: color-mix(in srgb, CanvasText 6%, Canvas); }
.respuesta { border: 1px solid GrayText; border-radius: 8px; padding: 0 1rem; margin: 1.5rem 0; }
.respuesta dt { font-weight: 600; margin-top: 0.8rem; }
.respuesta dd { margin: 0.2rem 0 0 0; }
.respuesta li { margin-bottom: 0.5rem; }
"""


def elegir(muestra):
    """Los padres que se leen: POR_ORIGEN al azar de cada origen y un caso difícil por criterio."""
    azar = random.Random(SEMILLA)
    elegidos = []
    for nombre in AL_AZAR:
        del_origen = sorted((fila for fila in muestra if fila["grupo"] == nombre), key=lambda fila: fila["id_padre"])
        elegidos += azar.sample(del_origen, POR_ORIGEN)
    # De cada criterio, uno: alternando el idioma salen dos en español y dos en inglés
    for i, criterio in enumerate(DIFICILES):
        idioma = IDIOMAS[i % len(IDIOMAS)]
        suyos = [fila for fila in muestra if fila["motivo"] == criterio and fila["padre"]["idioma"] == idioma]
        if len(suyos) != 1:
            sys.exit(f"La muestra tiene {len(suyos)} casos «{criterio}» en «{idioma}»: tiene que haber uno.")
        elegidos += suyos
    return elegidos


def repartir(elegidos):
    """Para cada padre, qué modelo es cada letra: un orden al azar distinto cada vez."""
    azar = random.Random(SEMILLA + 1)
    return [dict(zip(string.ascii_uppercase, azar.sample(MODELOS, len(MODELOS)))) for _ in elegidos]


def bloque(n, letra, respuesta):
    """Una respuesta en el cuaderno, sin nada que diga de qué modelo es."""
    if "datos" not in respuesta:
        return (f'<section class="respuesta"><h3>Padre {n} · Respuesta {letra}</h3>'
                f"<p>Respuesta no válida ({escape(respuesta['error'])}). En la hoja ya está marcada con ceros.</p></section>")
    datos = respuesta["datos"]
    pares = "".join(f"<li>{escape(par['pregunta'])}<br>→ {escape(par['respuesta'])}</li>" for par in datos["qa_pares"])
    ecuaciones = "".join(f"<li>{escape(ecuacion['nombre'])}: <code>{escape(ecuacion['latex'])}</code></li>"
                         for ecuacion in datos["ecuaciones_relevantes"])
    campos = [
        ("Título", escape(datos["titulo_tema"])),
        ("Entidades", escape(" | ".join(datos["entidades_clave"])) or "ninguna"),
        ("Resumen técnico", escape(datos["resumen_tecnico"]) or "(vacío)"),
        ("Resumen didáctico", escape(datos["resumen_didactico"]) or "(vacío)"),
        ("Ecuaciones", f"<ul>{ecuaciones}</ul>" if ecuaciones else "ninguna"),
        ("Pares", f"<ol>{pares}</ol>" if pares else "ninguno"),
    ]
    return (f'<section class="respuesta"><h3>Padre {n} · Respuesta {letra}</h3><dl>'
            + "".join(f"<dt>{nombre}</dt><dd>{valor}</dd>" for nombre, valor in campos) + "</dl></section>")


def en_html(elegidos, reparto, respuestas):
    """El cuaderno: de cada padre, el fragmento y las respuestas con su letra."""
    partes = [f'<!DOCTYPE html><html lang="es"><head><meta charset="utf-8"><title>Lectura a ciegas de Clío</title>'
              f"<style>{ESTILO}</style></head><body><h1>Lectura a ciegas de Clío</h1>"
              f"<p>{len(elegidos)} fragmentos, cada uno con {len(MODELOS)} respuestas. Las letras no dicen de qué "
              f"modelo es cada una, y cambian de un fragmento a otro. En <code>{HOJA.relative_to(RAIZ)}</code> "
              f"hay una línea por respuesta: sustituye cada «{PENDIENTE}» por 1 (se cumple) o 0 (no se cumple).</p><dl>"]
    partes += [f"<dt><code>{nombre}</code></dt><dd>{escape(texto)}</dd>" for nombre, texto in MARCAS.items()]
    partes.append("</dl>")
    for n, (fila, letras) in enumerate(zip(elegidos, reparto), 1):
        padre = fila["padre"]
        partes.append(f'<h2 id="padre-{n}">Padre {n} de {len(elegidos)}</h2>'
                      f'<p class="dato">{escape(prompts.cabecera(padre)).replace(chr(10), " · ")}<br>'
                      f"{padre['n_palabras']} palabras · idioma {padre['idioma']} · id {padre['id_padre']}</p>"
                      f'<div class="fragmento">{escape(padre["texto"])}</div>')
        partes += [bloque(n, letra, respuestas[clave(modelo, padre)]) for letra, modelo in letras.items()]
    partes.append("</body></html>\n")
    return "".join(partes)


def en_hoja(elegidos, reparto, respuestas):
    """La hoja de marcas: una línea por respuesta, con «?» donde hay que escribir 1 o 0."""
    salida = io.StringIO()
    escritor = csv.DictWriter(salida, fieldnames=COLUMNAS, lineterminator="\n")
    escritor.writeheader()
    for n, (fila, letras) in enumerate(zip(elegidos, reparto), 1):
        for letra, modelo in letras.items():
            valida = "datos" in respuestas[clave(modelo, fila["padre"])]
            linea = {"n": n, "id_padre": fila["id_padre"], "letra": letra, "notas": "" if valida else "respuesta no válida"}
            escritor.writerow(linea | dict.fromkeys(MARCAS, PENDIENTE if valida else 0))
    return salida.getvalue()


def preparar(rehacer):
    muestra = leer_muestra(leer_padres())
    respuestas = leer_respuestas()
    incompletos = [modelo for modelo in MODELOS
                   if any(clave(modelo, fila["padre"]) not in respuestas for fila in muestra)]
    if incompletos:
        sys.exit(f"Faltan respuestas de {', '.join(incompletos)}: termina antes la comparación "
                 "(python src/comparar_modelos.py).")
    if HOJA.exists() and not rehacer:
        sys.exit(f"{HOJA.relative_to(RAIZ)} ya existe, y al prepararla otra vez se perderían sus marcas. "
                 "Si es lo que quieres, repite con --rehacer.")
    elegidos = elegir(muestra)
    reparto = repartir(elegidos)
    CUADERNO.write_text(en_html(elegidos, reparto, respuestas), encoding="utf-8")
    HOJA.write_text(en_hoja(elegidos, reparto, respuestas), encoding="utf-8-sig", newline="")
    guardado = [{"n": n, "id_padre": fila["id_padre"], "letras": letras}
                for n, (fila, letras) in enumerate(zip(elegidos, reparto), 1)]
    CLAVE.write_text(json.dumps(guardado, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"{len(elegidos)} padres y {len(elegidos) * len(MODELOS)} respuestas para leer "
          f"({sum(fila['padre']['n_palabras'] for fila in elegidos)} palabras de fragmentos)")
    for n, fila in enumerate(elegidos, 1):
        print(f"  {n:>2}  {fila['grupo']:8} {fila['motivo']:13}{fila['n_palabras']:>4} palabras  {fila['titulo'][:50]}")
    print(f"Cuaderno: {CUADERNO.relative_to(RAIZ)} (se abre con «open {CUADERNO.relative_to(RAIZ)}»)")
    print(f"Hoja de marcas: {HOJA.relative_to(RAIZ)}")


def leer_hoja(guardado):
    """Las líneas de la hoja, comprobadas: las de la clave, cada una con sus tres marcas."""
    if not HOJA.exists() or not CLAVE.exists():
        sys.exit("Faltan la hoja de marcas o la clave: prepáralas con python src/lectura_clio.py.")
    texto = HOJA.read_text(encoding="utf-8-sig")
    # Una hoja de cálculo en español guarda los CSV con punto y coma
    separador = ";" if ";" in texto.split("\n", 1)[0] else ","
    lector = csv.DictReader(io.StringIO(texto), delimiter=separador)
    lineas = list(lector)
    if lector.fieldnames != COLUMNAS:
        sys.exit(f"La primera línea de la hoja tiene que ser {','.join(COLUMNAS)}.")
    for numero, linea in enumerate(lineas, 2):
        if None in linea or None in linea.values():
            sys.exit(f"La línea {numero} de la hoja no tiene {len(COLUMNAS)} columnas: ¿hay una coma en las notas?")
    esperadas = [(str(padre["n"]), padre["id_padre"], letra) for padre in guardado for letra in padre["letras"]]
    if [(linea["n"], linea["id_padre"], linea["letra"]) for linea in lineas] != esperadas:
        sys.exit("Las líneas de la hoja no son las que se prepararon (número, id y letra, en su orden).")
    marcas = [(numero, nombre, linea[nombre].strip()) for numero, linea in enumerate(lineas, 2) for nombre in MARCAS]
    pendientes = [marca for marca in marcas if marca[2] == PENDIENTE]
    if pendientes:
        sys.exit(f"Faltan {len(pendientes)} marcas de {len(marcas)}; la primera, {pendientes[0][1]} en la línea "
                 f"{pendientes[0][0]}.")
    raras = [marca for marca in marcas if marca[2] not in ("0", "1")]
    if raras:
        sys.exit(f"Una marca solo puede ser 1 o 0, y en la línea {raras[0][0]} {raras[0][1]} vale «{raras[0][2]}».")
    return lineas


def resultado():
    guardado = json.loads(CLAVE.read_text(encoding="utf-8")) if CLAVE.exists() else []
    lineas = leer_hoja(guardado)
    letras = {padre["id_padre"]: padre["letras"] for padre in guardado}
    cuenta = {modelo: dict.fromkeys(["fieles", *MARCAS], 0) for modelo in MODELOS}
    for linea in lineas:
        modelo = letras[linea["id_padre"]][linea["letra"]]
        linea["modelo"] = clio.etiqueta(modelo)     # la hoja va al repositorio: los de la API, por su tamaño
        for nombre in MARCAS:
            linea[nombre] = int(linea[nombre])
            cuenta[modelo][nombre] += linea[nombre]
        cuenta[modelo]["fieles"] += all(linea[nombre] for nombre in FIEL)
    with RESULTADO.open("w", encoding="utf-8-sig", newline="") as fichero:
        escritor = csv.DictWriter(fichero, fieldnames=[*COLUMNAS[:3], "modelo", *COLUMNAS[3:]], lineterminator="\n")
        escritor.writeheader()
        escritor.writerows(lineas)

    orden = sorted(MODELOS, key=lambda modelo: -cuenta[modelo]["fieles"])
    print(f"Respuestas con un 1, de {len(guardado)} leídas por modelo (fiel = {' y '.join(FIEL)}):")
    print(f"  {'modelo':18}{'fieles':>8}" + "".join(f"{nombre:>18}" for nombre in MARCAS))
    for modelo in orden:
        print(f"  {modelo:18}{cuenta[modelo]['fieles']:>8}" + "".join(f"{cuenta[modelo][nombre]:>18}" for nombre in MARCAS))
    primero, segundo = orden[0], orden[1]
    diferencia = cuenta[primero]["fieles"] - cuenta[segundo]["fieles"]
    if diferencia > EMPATE:
        print(f"\n{primero} saca {diferencia} respuestas fieles a {segundo}: decide la lectura.")
    else:
        cerca = [modelo for modelo in orden if cuenta[primero]["fieles"] - cuenta[modelo]["fieles"] <= EMPATE]
        print(f"\n{', '.join(cerca)} quedan a {EMPATE} respuestas fieles o menos: deciden los indicadores "
              "y, si siguen igualados, el tiempo.")
    print(f"Marcas con el modelo de cada una: {RESULTADO.relative_to(RAIZ)}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Lectura a ciegas de las respuestas de Clío.")
    parser.add_argument("--rehacer", action="store_true", help="prepara otra vez el cuaderno y la hoja")
    parser.add_argument("--resultado", action="store_true", help="lee la hoja rellena y cuenta por modelo")
    args = parser.parse_args()
    if args.resultado:
        resultado()
    else:
        preparar(args.rehacer)
