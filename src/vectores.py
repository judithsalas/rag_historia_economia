"""Embeddings: el modelo que convierte un texto en un vector y lo que se le da a leer.

Lo usan la comparación de tamaños de hija, el paso 3 (vectorizar) y el paso 4 (preguntar).
La pregunta se vectoriza con el mismo modelo y de la misma manera que los textos: si no,
las distancias entre vectores no significan nada.

El modelo lee como mucho 128 tokens (unas 90 palabras en español): lo que pase de ahí lo
corta sin avisar. Por eso se buscan hijas pequeñas y no padres enteros.
"""

import chromadb
from sentence_transformers import SentenceTransformer

from troceado import RAIZ

CARPETA = RAIZ / "data" / "vectors"  # la base vectorial (BBDD 2): la escribe src/3_vectorizar.py
CONOCIMIENTO = "conocimiento"        # colección con un vector por hija
INDICADORES = "indicadores"          # colección con un vector por serie del catálogo

MODELO = "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"  # el de la guía: 384 dimensiones
LOTE = 256  # textos que se vectorizan de una vez

# Lo que se antepone al texto de una hija antes de vectorizarla. La hija es un trozo de
# pocas palabras sacado de la mitad de un artículo: muchas veces no nombra de qué trata.
PREFIJOS = ("nada", "titulo", "titulo_seccion")
PREFIJO = "titulo"  # el que mejor recupera de los medidos (evaluation/comparacion_hijas.csv)


def cargar_modelo():
    """Carga el modelo; la primera vez lo descarga (unos 470 MB, a ~/.cache/huggingface)."""
    return SentenceTransformer(MODELO)


def vectorizar(modelo, textos):
    """Una fila por texto, cada una de norma 1: el producto escalar de dos filas es su coseno."""
    return modelo.encode(list(textos), batch_size=LOTE, normalize_embeddings=True, show_progress_bar=False)


def contar_tokens(modelo, textos):
    """Tokens de cada texto, con los dos especiales; lo que pase de modelo.max_seq_length se pierde."""
    return [len(ids) for ids in modelo.tokenizer(list(textos), add_special_tokens=True, truncation=False)["input_ids"]]


def texto_de_busqueda(padre, texto_hija, prefijo=PREFIJO):
    """El texto que se vectoriza por una hija: su texto y, delante, de dónde sale."""
    delante = []
    if prefijo in ("titulo", "titulo_seccion"):
        delante.append(padre["titulo"])
    if prefijo == "titulo_seccion" and padre["seccion"]:
        delante.append(padre["seccion"])
    return " ".join(f"{parte}." for parte in delante) + (" " if delante else "") + texto_hija


def abrir():
    """Cliente de la base vectorial guardada en disco."""
    return chromadb.PersistentClient(path=str(CARPETA))


def buscar_padres(coleccion, vector, k):
    """Los k padres más parecidos a un vector: lista de (id_padre, similitud, metadatos de su mejor hija).

    Chroma devuelve hijas y distancias coseno. La similitud de un padre es la de su mejor
    hija, 1 − distancia. Varias hijas pueden ser del mismo padre: se piden más hasta reunir
    k padres distintos o agotar la colección.
    """
    total = coleccion.count()
    pedir = min(total, 10 * k)
    while True:
        hallado = coleccion.query(query_embeddings=[vector], n_results=pedir, include=["distances", "metadatas"])
        padres = {}
        for distancia, metadatos in zip(hallado["distances"][0], hallado["metadatas"][0]):
            # Llegan de menor a mayor distancia: la primera hija de cada padre es la mejor
            padres.setdefault(metadatos["id_padre"], (1 - distancia, metadatos))
        if len(padres) >= k or pedir >= total:
            return [(id_padre, similitud, metadatos) for id_padre, (similitud, metadatos) in padres.items()][:k]
        pedir = min(total, 4 * pedir)


def similitud_de(coleccion, vector, id_padre):
    """Lo que un padre concreto se parece a un vector: la similitud de su mejor hija."""
    hallado = coleccion.query(query_embeddings=[vector], n_results=1, where={"id_padre": id_padre}, include=["distances"])
    return 1 - hallado["distances"][0][0]
