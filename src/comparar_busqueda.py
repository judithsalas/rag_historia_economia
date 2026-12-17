"""Paso 4 (antes): ¿mejora la búsqueda por significado si se le suma una búsqueda por palabras?

Uso:
    python src/comparar_busqueda.py

La búsqueda por significado (vectores) falla con algunos nombres propios: con «¿Qué fue el
corralito argentino?», el fragmento que lo explica queda en el puesto 48. Una búsqueda por
palabras lo pone el primero, pero no encuentra un texto en inglés («Black Monday») con una
pregunta en español («Lunes Negro»). Aquí se mide si juntarlas compensa.

Por palabras: BM25, con la fórmula y el índice de palabras.py.

Juntarlas: RRF (reciprocal rank fusion). Las dos puntuaciones no están en la misma escala, así
que se suman los puestos y no las puntuaciones, con w el peso de la lista por palabras:

    RRF(d) = 1 / (60 + puesto por significado) + w / (60 + puesto por palabras)

«Reserva» es otra manera: tres evidencias por significado y la cuarta, la mejor por palabras que
no esté ya. En todas, entre los 12 primeros se adelantan los que mencionan el año de la
pregunta, como en consulta.recuperar. «significado» es la búsqueda que había al medir.

Se mide con dos grupos de preguntas:
  - las 11.621 de evaluation/qa_generadas.jsonl, de las que se sabe de qué padre salieron:
    Recall@4 = proporción en que ese padre está entre los 4. Las escribió un modelo leyendo el
    padre, con sus mismas palabras: favorecen a la búsqueda por palabras;
  - las de evaluation/preguntas_repaso.csv con la columna «documentos» rellena, escritas a mano
    sin mirar los textos: aciertos = alguna de las 4 evidencias es de un documento esperado;
    precisión = evidencias de documentos esperados / evidencias.

Regla para decidir, escrita antes de medir:
  1. Se descarta la manera que baje más de 1 punto el Recall@4 de los padres en inglés, o que
     baje los aciertos o la precisión de las preguntas escritas a mano.
  2. De las que quedan, gana la de más Recall@4 en todas las generadas; a menos de 0,5 puntos,
     la más sencilla.
  3. Solo se cambia lo que hay si la mejora es de 1 punto o más.

Resultado (17 dic 2026): ninguna pasa la regla. Las tres sumas hunden los padres en inglés (del
80,7 % al 68,7 % la que menos), y la reserva 3 + 1 sube el Recall@4 pero cambia evidencias buenas
de las preguntas escritas a mano (148 de 200 a 146). Al ver que perdía por sustituir, se añadieron
después las dos filas de 5 evidencias, fuera de la regla: la reserva 4 + 1 no quita ninguna y se
compara con las 5 mejores por significado. Es la elegida, y la que hace consulta.recuperar.

Salida: evaluation/comparacion_busqueda.csv. «aciertos_4» cuenta 5 evidencias en esas dos filas.
"""

import csv
import re
import sys
from collections import Counter

import numpy as np

import consulta
import vectores
from comparar_hijas import leer_preguntas
from muestra_clio import RAIZ, leer_padres
from palabras import PorPalabras

REPASO = RAIZ / "evaluation" / "preguntas_repaso.csv"
SALIDA = RAIZ / "evaluation" / "comparacion_busqueda.csv"
CATALOGO = RAIZ / "data" / "catalog" / "documentos.csv"
COLUMNAS = ["manera", "generadas", "aciertos_4", "generadas_es", "aciertos_4_es", "generadas_en", "aciertos_4_en",
            "a_mano", "aciertos_a_mano", "evidencias_a_mano", "evidencias_esperadas"]
SUAVE = 60     # constante habitual de RRF
# manera → (peso de la lista por significado, peso de la lista por palabras, evidencias de la suma, reservadas a palabras)
MANERAS = {"significado": (1, 0, 4, 0), "palabras": (0, 1, 4, 0), "rrf, palabras a 1": (1, 1, 4, 0),
           "rrf, palabras a 0,5": (1, 0.5, 4, 0), "rrf, palabras a 0,25": (1, 0.25, 4, 0), "reserva 3 + 1": (1, 0, 3, 1),
           "significado, 5 evidencias": (1, 0, 5, 0), "reserva 4 + 1": (1, 0, 4, 1)}
LOTE = 5000


def vectores_guardados(coleccion, posicion):
    """Los vectores de las hijas tal como están en Chroma, ordenados por padre, y dónde empieza cada padre."""
    de_quien, trozos = [], []
    for desde in range(0, coleccion.count(), LOTE):
        lote = coleccion.get(limit=LOTE, offset=desde, include=["embeddings", "metadatas"])
        trozos.append(np.asarray(lote["embeddings"], dtype=np.float32))
        de_quien += [posicion[metadatos["id_padre"]] for metadatos in lote["metadatas"]]
    orden = np.argsort(de_quien, kind="stable")
    ordenados = np.array(de_quien)[orden]
    return np.concatenate(trozos)[orden], np.flatnonzero(np.r_[True, ordenados[1:] != ordenados[:-1]])


def puestos_de(puntos):
    """Puesto (desde 1) de cada padre según sus puntos. El que no tiene ninguno no está en la lista."""
    puestos = np.full(len(puntos), np.inf)
    orden = np.argsort(-puntos, kind="stable")
    puestos[orden] = np.arange(1, len(puntos) + 1)
    puestos[puntos <= 0] = np.inf
    return puestos


def elegir(puntos, pregunta, textos, cuantos):
    """Los primeros de una lista; entre los 12 mejores, delante los que mencionan el año de la pregunta."""
    candidatos = np.argsort(-puntos, kind="stable")[:consulta.CANDIDATOS]
    anios = re.findall(consulta.ANIO, pregunta)
    return sorted(candidatos, key=lambda i: not any(anio in textos[i] for anio in anios))[:cuantos]


def evidencias_de(pregunta, similitudes, indice, textos):
    """Las evidencias de una pregunta con cada manera de buscar."""
    por_palabras = indice.puntuar(pregunta)
    uno, otro = 1 / (SUAVE + puestos_de(similitudes)), 1 / (SUAVE + puestos_de(por_palabras))
    elegidas = {}
    de_palabras = elegir(por_palabras, pregunta, textos, consulta.CANDIDATOS)
    for manera, (peso, peso_palabras, cuantas, reservadas) in MANERAS.items():
        primeras = elegir(peso * uno + peso_palabras * otro, pregunta, textos, cuantas)
        elegidas[manera] = primeras + [i for i in de_palabras if i not in primeras][:reservadas]
    return elegidas


def main():
    padres = leer_padres()
    posicion = {padre["id_padre"]: i for i, padre in enumerate(padres)}
    # El año se busca en el texto y en el título de la sección, como en consulta.recuperar
    textos = [padre["texto"] + "\n" + padre["seccion"] for padre in padres]
    with CATALOGO.open(encoding="utf-8-sig", newline="") as fichero:
        de_wikipedia = {(fila["idioma"], fila["pageid"]): fila["documento_id"] for fila in csv.DictReader(fichero) if fila["pageid"]}
    documentos = [padre.get("documento_id") or de_wikipedia[(padre["idioma"], str(padre["pageid"]))] for padre in padres]
    generadas, esperados, _ = leer_preguntas(padres)
    with REPASO.open(encoding="utf-8-sig", newline="") as fichero:
        a_mano = [(fila["pregunta"], set(fila["documentos"].split("|"))) for fila in csv.DictReader(fichero) if fila["documentos"]]

    modelo, conocimiento, _, _ = consulta.recursos()
    v_hijas, inicios = vectores_guardados(conocimiento, posicion)
    if len(inicios) != len(padres):
        sys.exit("La base vectorial no tiene hijas de todos los padres: ejecuta antes src/3_vectorizar.py.")
    indice = PorPalabras(padres)
    preguntas = generadas + [pregunta for pregunta, _ in a_mano]
    v_preguntas = np.asarray(vectores.vectorizar(modelo, preguntas), dtype=np.float32)

    cuentas = {manera: Counter() for manera in MANERAS}
    for desde in range(0, len(preguntas), 1024):
        similitudes = np.maximum.reduceat(v_preguntas[desde:desde + 1024] @ v_hijas.T, inicios, axis=1)
        for j, suyas in enumerate(similitudes, start=desde):
            for manera, elegidas in evidencias_de(preguntas[j], suyas, indice, textos).items():
                cuenta = cuentas[manera]
                if j < len(generadas):
                    idioma, acierto = padres[esperados[j]]["idioma"], int(esperados[j] in elegidas)
                    cuenta.update({"generadas": 1, "aciertos_4": acierto, f"generadas_{idioma}": 1, f"aciertos_4_{idioma}": acierto})
                else:
                    buenas = sum(documentos[i] in a_mano[j - len(generadas)][1] for i in elegidas)
                    cuenta.update({"a_mano": 1, "aciertos_a_mano": int(buenas > 0), "evidencias_a_mano": len(elegidas),
                                   "evidencias_esperadas": buenas})
        print(f"\r{min(desde + 1024, len(preguntas))} de {len(preguntas)} preguntas", end="", flush=True)

    with SALIDA.open("w", encoding="utf-8-sig", newline="") as fichero:
        escritor = csv.DictWriter(fichero, COLUMNAS, lineterminator="\n")
        escritor.writeheader()
        escritor.writerows({"manera": manera, **{columna: cuenta[columna] for columna in COLUMNAS[1:]}} for manera, cuenta in cuentas.items())
    print(f"\n\n{'manera':<28}{'Recall@4':>9}{'español':>9}{'inglés':>9}   a mano: aciertos, precisión")
    for manera, c in cuentas.items():
        print(f"{manera:<28}{100 * c['aciertos_4'] / c['generadas']:>8.1f}%{100 * c['aciertos_4_es'] / c['generadas_es']:>8.1f}%"
              f"{100 * c['aciertos_4_en'] / c['generadas_en']:>8.1f}%   {c['aciertos_a_mano']} de {c['a_mano']}, "
              f"{100 * c['evidencias_esperadas'] / c['evidencias_a_mano']:.1f}%")
    print(f"\nEscrito {SALIDA.relative_to(RAIZ)}")


if __name__ == "__main__":
    main()
