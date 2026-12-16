"""Paso 3 (antes): compara maneras de trocear los padres en hijas para buscar.

Uso:
    python src/comparar_hijas.py

Una configuración es un tamaño de ventana, un paso y lo que se antepone a cada hija antes
de vectorizarla (nada, el título del documento, o el título y la sección). Con cada una se
vectorizan las hijas de todos los padres y se busca con las preguntas de
evaluation/qa_generadas.jsonl, de las que se sabe de qué padre salieron.

Qué se mide. La similitud de una pregunta con un padre es la de su mejor hija:

    s(q, p) = max  q · h        (q y h tienen norma 1: el producto escalar es el coseno)
            h ∈ hijas(p)

El puesto del padre esperado p* es 1 + el número de padres con s(q, p) > s(q, p*). Con eso:

    Recall@K = proporción de preguntas con puesto ≤ K
    MRR      = media de 1 / puesto

Recall@4 es la medida que decide: al responder se pasan al modelo los 4 mejores padres.

Regla para elegir, escrita antes de medir:
  1. Gana la configuración con más Recall@4 en el total de preguntas.
  2. Las que queden a menos de 0,5 puntos de la mejor se dan por empatadas (el error típico
     de una proporción cercana a 0,8 con 11.621 preguntas es de unos 0,4 puntos). Entre
     empatadas se prefiere la más sencilla: sin prefijo antes que con él, y a igualdad, la
     de menos hijas.
  3. La elegida no puede dar a los padres en inglés un Recall@4 más de 1 punto peor que la
     mejor para ese grupo: las preguntas van en español y ese es el grupo difícil.

La primera pasada llegaba hasta ventanas de 50 palabras y la mejor estaba justo ahí, en el
borde: se añadieron las de 40 y 30 (y la de 50 sin prefijo) con la misma regla, y después
las de 25 y 20 con título, hasta ver bajar el resultado por los dos lados.

Resultado (16 dic 2026): gana 30/24 con el título delante (Recall@4 del 80,2 %; la de la
guía, 75/60 sin prefijo, 73,4 %). Es lo que fijan troceado.VENTANA, troceado.PASO y
vectores.PREFIJO.

Lo que estas preguntas no miden: las escribió un modelo leyendo el padre entero y nombrando
el tema, así que se parecen al texto más que las de una persona. Sirven para comparar
configuraciones entre sí, no como nota del buscador. El grupo «sin_titulo» (preguntas que no
contienen el título del documento) enseña cuánto de la ventaja del título viene de ahí.

Salida: evaluation/comparacion_hijas.csv (recuentos por configuración y grupo).
"""

import csv
import json
import sys
import time

import numpy as np

import troceado
import vectores
from muestra_clio import RAIZ, leer_padres, origen

PREGUNTAS = RAIZ / "evaluation" / "qa_generadas.jsonl"
RESUMEN = RAIZ / "evaluation" / "comparacion_hijas.csv"
COLUMNAS = ["ventana", "paso", "prefijo", "grupo", "hijas", "hijas_cortadas", "preguntas",
            "aciertos_1", "aciertos_4", "aciertos_10", "mrr"]

# (ventana, paso, prefijo). El paso es siempre el 80 % de la ventana: se solapa una quinta parte.
CONFIGURACIONES = [
    (400, 400, "nada"),            # sin hijas: el padre entero, del que el modelo solo lee el principio
    (75, 60, "nada"),              # la de la guía, la que hay hoy en 01_hijas.json
    (75, 60, "titulo"),
    (70, 56, "titulo"),
    (60, 48, "nada"),
    (60, 48, "titulo"),
    (60, 48, "titulo_seccion"),
    (50, 40, "nada"),
    (50, 40, "titulo"),
    (50, 40, "titulo_seccion"),
    (40, 32, "nada"),
    (40, 32, "titulo"),
    (30, 24, "nada"),
    (30, 24, "titulo"),
    (25, 20, "titulo"),
    (20, 16, "titulo"),
]
KS = (1, 4, 10)
LOTE_PREGUNTAS = 1024  # preguntas que se comparan de una vez con todas las hijas


def leer_preguntas(padres):
    """Las preguntas, la posición de su padre en la lista de padres y los grupos de cada una."""
    if not PREGUNTAS.exists():
        sys.exit(f"Falta {PREGUNTAS.relative_to(RAIZ)}: ejecuta antes src/2_procesar_conocimiento.py.")
    posicion = {padre["id_padre"]: i for i, padre in enumerate(padres)}
    textos, esperados, grupos = [], [], []
    with PREGUNTAS.open(encoding="utf-8") as fichero:
        for linea in fichero:
            par = json.loads(linea)
            if par["id_chunk"] not in posicion:
                sys.exit(f"Una pregunta apunta al padre {par['id_chunk']}, que no está en el corpus.")
            padre = padres[posicion[par["id_chunk"]]]
            con_titulo = padre["titulo"].lower() in par["pregunta"].lower()
            textos.append(par["pregunta"])
            esperados.append(posicion[par["id_chunk"]])
            grupos.append(("todas", padre["idioma"], origen(padre), "con_titulo" if con_titulo else "sin_titulo"))
    return textos, np.array(esperados), grupos


def hijas_de(padres, ventana, paso, prefijo):
    """Textos que se vectorizan y posición en ellos de la primera hija de cada padre."""
    textos, inicios = [], []
    for padre in padres:
        inicios.append(len(textos))
        for hija in troceado.formar_hijas(padre, ventana, paso):
            textos.append(vectores.texto_de_busqueda(padre, hija["texto"], prefijo))
    return textos, np.array(inicios)


def puestos(v_preguntas, v_hijas, inicios, esperados):
    """Puesto del padre esperado de cada pregunta entre todos los padres."""
    resultado = []
    for desde in range(0, len(v_preguntas), LOTE_PREGUNTAS):
        similitudes = v_preguntas[desde:desde + LOTE_PREGUNTAS] @ v_hijas.T
        # Las hijas de un padre van seguidas: el máximo de cada tramo es la similitud del padre
        por_padre = np.maximum.reduceat(similitudes, inicios, axis=1)
        suya = por_padre[np.arange(len(por_padre)), esperados[desde:desde + LOTE_PREGUNTAS]]
        resultado.append(1 + (por_padre > suya[:, None]).sum(axis=1))
    return np.concatenate(resultado)


def filas_de(configuracion, n_hijas, cortadas, puesto, grupos):
    ventana, paso, prefijo = configuracion
    nombres = []
    for de_una in grupos:
        nombres += [nombre for nombre in de_una if nombre not in nombres]
    filas = []
    for nombre in nombres:
        suyos = puesto[np.array([nombre in de_una for de_una in grupos])]
        fila = {"ventana": ventana, "paso": paso, "prefijo": prefijo, "grupo": nombre,
                "hijas": n_hijas, "hijas_cortadas": cortadas, "preguntas": len(suyos),
                "mrr": f"{(1 / suyos).mean():.4f}"}
        fila |= {f"aciertos_{k}": int((suyos <= k).sum()) for k in KS}
        filas.append(fila)
    return filas


def main():
    padres = leer_padres()
    preguntas, esperados, grupos = leer_preguntas(padres)
    print(f"{len(padres)} padres y {len(preguntas)} preguntas. Modelo: {vectores.MODELO}")
    modelo = vectores.cargar_modelo()
    v_preguntas = vectores.vectorizar(modelo, preguntas)

    filas = []
    print(f"\n{'ventana/paso':>12}  {'prefijo':15}{'hijas':>7}{'cortadas':>10}{'R@1':>8}{'R@4':>8}{'R@10':>8}{'MRR':>8}"
          f"{'R@4 es':>9}{'R@4 en':>9}{'R@4 sin tít.':>14}{'s':>6}")
    for configuracion in CONFIGURACIONES:
        inicio = time.time()
        textos, inicios = hijas_de(padres, *configuracion)
        cortadas = sum(n > modelo.max_seq_length for n in vectores.contar_tokens(modelo, textos))
        puesto = puestos(v_preguntas, vectores.vectorizar(modelo, textos), inicios, esperados)
        suyas = filas_de(configuracion, len(textos), cortadas, puesto, grupos)
        filas += suyas
        de = {fila["grupo"]: fila for fila in suyas}
        tasa = lambda grupo, k: f"{100 * de[grupo][f'aciertos_{k}'] / de[grupo]['preguntas']:.1f}"
        print(f"{configuracion[0]:>8}/{configuracion[1]:<3}  {configuracion[2]:15}{len(textos):>7}"
              f"{100 * cortadas / len(textos):>9.1f}%{tasa('todas', 1):>8}{tasa('todas', 4):>8}{tasa('todas', 10):>8}"
              f"{de['todas']['mrr']:>8}{tasa('es', 4):>9}{tasa('en', 4):>9}{tasa('sin_titulo', 4):>14}"
              f"{time.time() - inicio:>6.0f}")

    with RESUMEN.open("w", encoding="utf-8-sig", newline="") as fichero:
        escritor = csv.DictWriter(fichero, fieldnames=COLUMNAS, lineterminator="\n")
        escritor.writeheader()
        escritor.writerows(filas)
    print(f"\nEscrito {RESUMEN.relative_to(RAIZ)} ({len(filas)} filas).")


if __name__ == "__main__":
    main()
