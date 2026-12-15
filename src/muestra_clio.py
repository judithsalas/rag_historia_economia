"""Elige la muestra fija de padres con la que se comparan los modelos del Paso 2.

Uso:
    python src/muestra_clio.py              # escribe evaluation/muestra_clio.csv
    python src/muestra_clio.py --rehacer    # la sustituye si ya existe y ha cambiado

La muestra se elige antes de ver ninguna salida de los modelos y no se toca después:
todos los modelos se miden con los mismos padres. Tiene dos partes:
- casos difíciles, elegidos por regla: por cada criterio de DIFICILES, el primero
  en español y el primero en inglés;
- el resto, al azar con semilla fija dentro de cada origen (AL_AZAR). Los orígenes
  pequeños llevan un mínimo: con un reparto proporcional casi no saldrían.
"""

import argparse
import csv
import io
import json
import random
import re
import sys
from collections import Counter

from troceado import IDIOMAS, RAIZ

PROCESADOS = RAIZ / "data" / "processed"
MUESTRA = RAIZ / "evaluation" / "muestra_clio.csv"
COLUMNAS = ["id_padre", "origen", "motivo", "n_palabras", "titulo"]

SEMILLA = 20261215
AL_AZAR = {"wiki_es": 24, "wiki_en": 16, "pdf": 8, "web": 4}

# Con estos cinco padres se ajustó el prompt: ya no sirven para medir.
EXCLUIDOS = {
    "dc7d02f6095d0a55", "e8ec1d0cbb963bb9", "a062e591a209fe16",
    "6c2233df68e99e2f", "f5f5480cfa7acd9d",
}

CIFRA = re.compile(r"\d[\d.,]*")

# De cada criterio se toma el padre que da el valor más alto.
DIFICILES = {
    "corto": lambda padre: -padre["n_palabras"],
    "cifras": lambda padre: len(CIFRA.findall(padre["texto"])),
    "lista": lambda padre: padre["texto"].count("\n") + 1 - len(padre["subsecciones"]),
    "subsecciones": lambda padre: len(padre["subsecciones"]),
}


def origen(padre):
    if "pageid" in padre:
        return "wiki_" + padre["idioma"]
    return "pdf" if padre["tipo"] == "pdf" else "web"


def leer_padres():
    padres = []
    for nombre in ("01_padres.json", "01_padres_documentos.json"):
        ruta = PROCESADOS / nombre
        if not ruta.exists():
            sys.exit(f"Falta {ruta.relative_to(RAIZ)}: ejecuta antes los scripts del paso 1.")
        padres += json.loads(ruta.read_text(encoding="utf-8"))
    return padres


def elegir(padres):
    """Devuelve la muestra como lista de (padre, motivo)."""
    # Ordenar por id hace que el resultado no dependa del orden de los ficheros.
    libres = sorted((p for p in padres if p["id_padre"] not in EXCLUIDOS), key=lambda p: p["id_padre"])
    muestra = []
    for motivo, medida in DIFICILES.items():
        for idioma in IDIOMAS:
            # max() se queda con el primero de los empatados: el de id menor.
            padre = max((p for p in libres if p["idioma"] == idioma), key=medida)
            muestra.append((padre, motivo))
            libres.remove(padre)
    sorteo = random.Random(SEMILLA)
    for estrato, cuantos in AL_AZAR.items():
        candidatos = [p for p in libres if origen(p) == estrato]
        if len(candidatos) < cuantos:
            sys.exit(f"El origen {estrato} tiene {len(candidatos)} padres y la muestra pide {cuantos}.")
        muestra += [(padre, "azar") for padre in sorteo.sample(candidatos, cuantos)]
    return muestra


def en_csv(muestra):
    salida = io.StringIO()
    escritor = csv.DictWriter(salida, fieldnames=COLUMNAS, lineterminator="\n")
    escritor.writeheader()
    for padre, motivo in muestra:
        escritor.writerow({"id_padre": padre["id_padre"], "origen": origen(padre), "motivo": motivo,
                           "n_palabras": padre["n_palabras"], "titulo": padre["titulo"]})
    return salida.getvalue()


def main():
    argumentos = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    argumentos.add_argument("--rehacer", action="store_true",
                            help="sustituye la muestra aunque ya exista y haya cambiado")
    rehacer = argumentos.parse_args().rehacer

    padres = leer_padres()
    muestra = elegir(padres)
    ids = [padre["id_padre"] for padre, _ in muestra]
    if len(set(ids)) != len(ids) or EXCLUIDOS & set(ids):
        sys.exit("La muestra repite un padre o incluye uno excluido: revisa elegir().")
    texto = en_csv(muestra)

    if MUESTRA.exists() and MUESTRA.read_text(encoding="utf-8-sig") != texto and not rehacer:
        sys.exit(f"{MUESTRA.relative_to(RAIZ)} ya existe y la muestra saldría distinta (¿ha cambiado "
                 "el corpus?). Lo medido con la anterior dejaría de valer: si es lo que quieres, "
                 "repite con --rehacer.")
    MUESTRA.parent.mkdir(parents=True, exist_ok=True)
    MUESTRA.write_text(texto, encoding="utf-8-sig", newline="")

    print(f"Muestra de {len(muestra)} padres, de {len(padres)} (semilla {SEMILLA})")
    print(f"  por origen: {dict(Counter(origen(padre) for padre, _ in muestra))}")
    print(f"  por motivo: {dict(Counter(motivo for _, motivo in muestra))}")
    print("  casos difíciles:")
    for padre, motivo in muestra:
        if motivo != "azar":
            print(f"    {motivo:13}{padre['idioma']}  {padre['n_palabras']:>3} palabras  "
                  f"{padre['titulo'][:40]} > {padre['seccion'][:30]}")
    print(f"Escrita en {MUESTRA.relative_to(RAIZ)}")


if __name__ == "__main__":
    main()
