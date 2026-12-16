"""Paso 3: vectoriza las hijas y el catálogo de series y los guarda en Chroma (BBDD 2).

Uso:
    python src/3_vectorizar.py             pone al día las dos colecciones y las comprueba
    python src/3_vectorizar.py --rehacer   las borra y las hace de nuevo

Colecciones de data/vectors/:
    conocimiento   un vector por hija. Sirve para encontrar de qué padre habla una pregunta;
                   lo que después se cita y se pasa al modelo es el texto del padre.
    indicadores    un vector por serie del catálogo (nombres en español y en inglés, sinónimos
                   y definición). Sirve para saber qué serie se pregunta; el valor sale
                   siempre de observaciones.csv, nunca de aquí.

Los vectores tienen norma 1 y las colecciones usan la distancia coseno: d = 1 − coseno.
Lo que se guarda de cada hija es su vector, su texto y de qué padre es; el título del
documento solo se antepone para calcular el vector (vectores.texto_de_busqueda).
Cada vector entra con un id estable (el de la hija, el de la serie) y con upsert: repetir
el comando no duplica nada. Lo que ya no está en el corpus se borra de la colección.

Cada colección apunta en sus metadatos el modelo, la forma de montar el texto y una huella
de lo que contiene. Si nada ha cambiado, no se vectoriza; si cambia el modelo o la forma,
la colección se rehace entera: vectores de dos modelos no se pueden comparar.

Al final se comprueba: número de vectores, que la búsqueda de Chroma (aproximada, con un
índice HNSW) da lo mismo que la cuenta exacta con todos los vectores, y que «GDP» encuentra
las series de PIB.
"""

import argparse
import csv
import hashlib
import json
import random
import sys
from datetime import datetime, timezone

import numpy as np

import troceado
import vectores
from muestra_clio import PROCESADOS, RAIZ, SEMILLA, leer_padres, origen

CATALOGO = RAIZ / "data" / "catalog" / "indicadores.csv"
PARES = RAIZ / "evaluation" / "qa_generadas.jsonl"
INFORME = PROCESADOS / "03_informe.json"

LOTE_CHROMA = 1000  # vectores que se guardan de una vez (Chroma admite 5461)
A_COMPROBAR = 200   # búsquedas que se comparan con la cuenta exacta
VECINOS = 10        # resultados por búsqueda en esa comparación
FORMA_INDICADORES = "nombre_es. nombre_en. sinonimos. definicion_es"

# Chroma no compara la pregunta con todos los vectores: recorre un grafo de vecinos (HNSW) y
# puede dejarse alguno. Con sus valores por defecto (16 vecinos, 100 y 100) coincidía con la
# cuenta exacta en el 98,2 % de los 10 primeros resultados; con estos, en el 99,9 %, a cambio
# de tardar 3 ms por búsqueda en vez de 1.
INDICE = {"space": "cosine",       # distancia = 1 − coseno
          "max_neighbors": 32,      # vecinos que guarda cada vector en el grafo
          "ef_construction": 400,   # candidatos que se miran al colocar un vector
          "ef_search": 400}         # candidatos que se miran al buscar


def ahora():
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def entradas_conocimiento():
    """Una entrada por hija: su id, el texto que se vectoriza, el que se guarda y sus metadatos."""
    padres = leer_padres()
    hijas = []
    for nombre in ("01_hijas.json", "01_hijas_documentos.json"):
        ruta = PROCESADOS / nombre
        if not ruta.exists():
            sys.exit(f"Falta {ruta.relative_to(RAIZ)}: ejecuta antes los scripts del paso 1.")
        hijas += json.loads(ruta.read_text(encoding="utf-8"))
    # Las hijas guardadas tienen que ser las de hoy: si ha cambiado el tamaño, hay que rehacerlas
    if hijas != [hija for padre in padres for hija in troceado.formar_hijas(padre)]:
        sys.exit("Las hijas guardadas no son las que hoy saldrían de sus padres (¿ha cambiado "
                 "troceado.VENTANA?). Ejecuta de nuevo los pasos 1a y 1c.")
    por_id = {padre["id_padre"]: padre for padre in padres}
    entradas = []
    for hija in hijas:
        padre = por_id[hija["id_padre"]]
        entradas.append({
            "id": hija["id_hija"],
            "texto": vectores.texto_de_busqueda(padre, hija["texto"]),
            "documento": hija["texto"],
            "metadatos": {"id_padre": padre["id_padre"], "n_hija": hija["n_hija"], "titulo": padre["titulo"],
                          "seccion": padre["seccion"], "idioma": padre["idioma"], "origen": origen(padre),
                          "url": padre["url"]},
        })
    return entradas


def entradas_indicadores():
    """Una entrada por serie del catálogo."""
    with CATALOGO.open(encoding="utf-8-sig", newline="") as fichero:
        series = list(csv.DictReader(fichero))
    entradas = []
    for serie in series:
        texto = ". ".join([serie["nombre_es"], serie["nombre_en"], serie["sinonimos"].replace("|", ", "),
                           serie["definicion_es"]])
        entradas.append({
            "id": serie["indicador_id"],
            "texto": texto,
            "documento": texto,
            "metadatos": {campo: serie[campo] for campo in
                          ("concepto", "nombre_es", "unidad", "frecuencia", "fuente_id", "ambitos")},
        })
    return entradas


def huella_de(entradas):
    """Huella de lo que tiene que haber en una colección: cambia si cambia cualquier id, texto o metadato."""
    contenido = json.dumps(sorted(entradas, key=lambda entrada: entrada["id"]), ensure_ascii=False, sort_keys=True)
    return hashlib.sha1(contenido.encode("utf-8")).hexdigest()[:16]


def poner_al_dia(cliente, modelo, nombre, entradas, forma, rehacer):
    """Deja en la colección los vectores de las entradas y nada más. Devuelve la colección."""
    huella = huella_de(entradas)
    if nombre in {coleccion.name for coleccion in cliente.list_collections()}:
        coleccion = cliente.get_collection(nombre, embedding_function=None)
        apuntado = coleccion.metadata or {}
        suyo = coleccion.configuration.get("hnsw") or {}
        if (rehacer or apuntado.get("modelo") != vectores.MODELO or apuntado.get("forma") != forma
                or any(suyo.get(clave) != valor for clave, valor in INDICE.items())):
            print(f"  {nombre}: se borra y se hace de nuevo "
                  f"({'--rehacer' if rehacer else 'ha cambiado el modelo, la forma de montar el texto o el índice'}).")
            cliente.delete_collection(nombre)
        elif apuntado.get("huella") == huella and coleccion.count() == len(entradas):
            print(f"  {nombre}: al día, {len(entradas)} vectores. No se vectoriza nada.")
            return coleccion

    # embedding_function=None: los vectores los calculamos nosotros; Chroma solo los guarda y busca
    coleccion = cliente.get_or_create_collection(nombre, configuration={"hnsw": INDICE},
                                                 metadata={"modelo": vectores.MODELO, "forma": forma},
                                                 embedding_function=None)
    matriz = vectores.vectorizar(modelo, [entrada["texto"] for entrada in entradas])
    for desde in range(0, len(entradas), LOTE_CHROMA):
        lote = entradas[desde:desde + LOTE_CHROMA]
        coleccion.upsert(ids=[entrada["id"] for entrada in lote], embeddings=matriz[desde:desde + LOTE_CHROMA],
                         documents=[entrada["documento"] for entrada in lote],
                         metadatas=[entrada["metadatos"] for entrada in lote])
    sobran = sorted(set(coleccion.get(include=[])["ids"]) - {entrada["id"] for entrada in entradas})
    for desde in range(0, len(sobran), LOTE_CHROMA):
        coleccion.delete(ids=sobran[desde:desde + LOTE_CHROMA])
    # La huella se apunta al final: si el script se para a medias, la próxima vez se repite entero
    coleccion.modify(metadata={"modelo": vectores.MODELO, "forma": forma, "huella": huella, "fecha": ahora()})
    print(f"  {nombre}: {len(entradas)} vectores guardados" + (f", {len(sobran)} que sobraban borrados." if sobran else "."))
    return coleccion


def comprobar_busqueda(modelo, coleccion):
    """Compara la búsqueda de Chroma con la cuenta exacta. Devuelve los datos de la comparación."""
    guardado = coleccion.get(include=["embeddings"])
    ids, matriz = np.array(guardado["ids"]), np.asarray(guardado["embeddings"], dtype=np.float32)
    normas = np.linalg.norm(matriz, axis=1)
    azar = random.Random(SEMILLA)
    if PARES.exists():
        with PARES.open(encoding="utf-8") as fichero:
            preguntas = [json.loads(linea)["pregunta"] for linea in fichero]
        consultas = vectores.vectorizar(modelo, azar.sample(preguntas, min(A_COMPROBAR, len(preguntas))))
        con = "preguntas de evaluation/qa_generadas.jsonl"
    else:
        consultas = matriz[azar.sample(range(len(ids)), min(A_COMPROBAR, len(ids)))]
        con = "hijas tomadas al azar"
    exactos = np.argsort(-(consultas @ matriz.T), axis=1)[:, :VECINOS]
    hallado = coleccion.query(query_embeddings=consultas, n_results=VECINOS, include=["distances"])
    comunes = [len(set(ids[fila]) & set(suyos)) for fila, suyos in zip(exactos, hallado["ids"])]
    # La distancia que da Chroma tiene que ser 1 − coseno del vector que devuelve
    posicion = {id_: i for i, id_ in enumerate(ids)}
    desvio = max(abs(distancia - (1 - float(consulta @ matriz[posicion[id_]])))
                 for consulta, suyos, distancias in zip(consultas, hallado["ids"], hallado["distances"])
                 for id_, distancia in zip(suyos, distancias))
    return {"dimension": int(matriz.shape[1]), "consultas": len(consultas), "tomadas_de": con, "vecinos": VECINOS,
            "coincidencia": sum(comunes) / (VECINOS * len(comunes)),
            "primer_resultado_igual": sum(ids[fila[0]] == suyos[0] for fila, suyos in zip(exactos, hallado["ids"])),
            "norma_minima": float(normas.min()), "norma_maxima": float(normas.max()),
            "desvio_maximo_de_la_distancia": desvio}


def ensenar(modelo, conocimiento, indicadores):
    """Dos búsquedas de ejemplo; devuelve si «GDP» encuentra primero una serie de PIB."""
    print("\nSeries más parecidas a «GDP»:")
    hallado = indicadores.query(query_embeddings=vectores.vectorizar(modelo, ["GDP"]), n_results=3,
                                include=["distances", "metadatas"])
    for id_, distancia, metadatos in zip(hallado["ids"][0], hallado["distances"][0], hallado["metadatas"][0]):
        print(f"  {1 - distancia:.3f}  {id_:26} {metadatos['nombre_es']}")
    pregunta = "¿Qué causó la Gran Depresión?"
    print(f"\nPadres más parecidos a «{pregunta}»:")
    for _, similitud, metadatos in vectores.buscar_padres(conocimiento, vectores.vectorizar(modelo, [pregunta])[0], 4):
        print(f"  {similitud:.3f}  {metadatos['titulo']} · {metadatos['seccion'] or '(sin sección)'}")
    return hallado["metadatas"][0][0]["concepto"].startswith("pib")


def main():
    analizador = argparse.ArgumentParser(description="Vectoriza las hijas y el catálogo de series en Chroma.")
    analizador.add_argument("--rehacer", action="store_true", help="borra las colecciones y las hace de nuevo")
    argumentos = analizador.parse_args()

    hijas, series = entradas_conocimiento(), entradas_indicadores()
    forma = f"hijas de {troceado.VENTANA} palabras con paso {troceado.PASO}; prefijo: {vectores.PREFIJO}"
    print(f"Modelo: {vectores.MODELO}\nConocimiento: {forma}. Base vectorial: {vectores.CARPETA.relative_to(RAIZ)}/")
    modelo = vectores.cargar_modelo()
    cliente = vectores.abrir()
    conocimiento = poner_al_dia(cliente, modelo, vectores.CONOCIMIENTO, hijas, forma, argumentos.rehacer)
    indicadores = poner_al_dia(cliente, modelo, vectores.INDICADORES, series, FORMA_INDICADORES, argumentos.rehacer)

    errores = []
    for coleccion, entradas in ((conocimiento, hijas), (indicadores, series)):
        if coleccion.count() != len(entradas):
            errores.append(f"{coleccion.name} tiene {coleccion.count()} vectores y se esperaban {len(entradas)}")
    busqueda = comprobar_busqueda(modelo, conocimiento)
    print(f"\nBúsqueda de Chroma frente a la cuenta exacta, con {busqueda['consultas']} {busqueda['tomadas_de']}:")
    print(f"  coinciden el {busqueda['coincidencia']:.1%} de los {VECINOS} primeros resultados; "
          f"el primero es el mismo en {busqueda['primer_resultado_igual']} de {busqueda['consultas']}")
    print(f"  normas de los vectores guardados: de {busqueda['norma_minima']:.5f} a {busqueda['norma_maxima']:.5f}; "
          f"distancia = 1 − coseno con un desvío máximo de {busqueda['desvio_maximo_de_la_distancia']:.1e}")
    if not ensenar(modelo, conocimiento, indicadores):
        errores.append("«GDP» no encuentra primero una serie de PIB")

    informe = {"generado": ahora(), "modelo": vectores.MODELO, "tokens_maximos": modelo.max_seq_length,
               "indice": INDICE,
               "colecciones": {coleccion.name: {"vectores": coleccion.count()} | dict(coleccion.metadata)
                               for coleccion in (conocimiento, indicadores)},
               "busqueda_frente_a_la_exacta": busqueda, "errores": errores}
    INFORME.write_text(json.dumps(informe, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"\nEscrito {INFORME.relative_to(RAIZ)}.")
    if errores:
        sys.exit("Comprobaciones que fallan:\n  " + "\n  ".join(errores))


if __name__ == "__main__":
    main()
