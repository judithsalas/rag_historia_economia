"""Búsqueda de padres por palabras (BM25). Completa a la búsqueda por significado, no la sustituye.

El modelo de embeddings encuentra un texto en inglés con una pregunta en español, pero se pierde con
algunos nombres propios: «corralito» no le dice nada. Contar palabras hace justo lo contrario.

La puntuación de un padre d para una pregunta q es

    BM25(q, d) = Σ  idf(t) · f(t, d) · (k₁ + 1) / (f(t, d) + k₁ · (1 − b + b · |d| / media))
                t ∈ q
    idf(t) = ln(1 + (N − n_t + 0,5) / (n_t + 0,5))

con f(t, d) las veces que sale la palabra t en d, n_t los padres que la tienen, N los padres y
|d| las palabras de d: pesa más una palabra rara («corralito») que una corriente («crisis»), y
repetirla suma cada vez menos. k₁ = 1,5 y b = 0,75 son los valores habituales; no se ajustan.
"""

import re
import unicodedata
from collections import Counter, defaultdict

import numpy as np

K1, B = 1.5, 0.75

# Cuándo los padres hablan de verdad de un nombre y no solo lo mencionan (ver PorPalabras.que_tratan_de).
RARA = 0.01      # la palabra está, como mucho, en uno de cada cien padres («corralito» sí; «vida», no)
REPETIDA = 2     # y el padre la dice al menos dos veces


def sin_acentos(texto):
    """El mismo texto, letra por letra, sin tildes: «Japón» y «Japon» tienen que ser el mismo país."""
    return "".join(unicodedata.normalize("NFD", letra)[0] for letra in texto)


def palabras(texto):
    """Las palabras de un texto, sin tildes y en minúsculas. Las de una o dos letras no dicen nada."""
    return [palabra for palabra in re.findall(r"[a-z0-9]+", sin_acentos(texto).lower()) if len(palabra) > 2]


class PorPalabras:
    """Índice BM25 de una lista de padres: título, sección y texto. Se refiere a cada padre por su posición."""

    def __init__(self, padres):
        self.cuentas = cuentas = [Counter(palabras(f"{padre['titulo']} {padre['seccion']} {padre['texto']}")) for padre in padres]
        largos = np.array([sum(cuenta.values()) for cuenta in cuentas])
        donde = defaultdict(list)
        for i, cuenta in enumerate(cuentas):
            for palabra, veces in cuenta.items():
                donde[palabra].append((i, veces))
        self.total, self.idf, self.pesos = len(padres), {}, {}
        for palabra, pares in donde.items():
            indices, veces = (np.array(columna) for columna in zip(*pares))
            idf = self.idf[palabra] = np.log(1 + (self.total - len(pares) + 0.5) / (len(pares) + 0.5))
            norma = K1 * (1 - B + B * largos[indices] / largos.mean())
            self.pesos[palabra] = indices, idf * veces * (K1 + 1) / (veces + norma)

    def puntuar(self, pregunta):
        """BM25 de todos los padres para una pregunta."""
        puntos = np.zeros(self.total)
        for palabra in set(palabras(pregunta)) & self.pesos.keys():
            indices, pesos = self.pesos[palabra]
            puntos[indices] += pesos
        return puntos

    def mejores(self, pregunta, cuantos):
        """Posiciones de los padres con más puntos, de más a menos. Quien no comparte ninguna palabra no cuenta."""
        puntos = self.puntuar(pregunta)
        return [int(i) for i in np.argsort(-puntos, kind="stable")[:cuantos] if puntos[i] > 0]

    def que_tratan_de(self, pregunta, claves, cuantos):
        """Posiciones de los padres que hablan de todas las palabras de «claves», por orden de puntos.

        La más rara de ellas tiene que serlo de verdad (RARA) y salir repetida (REPETIDA): un artículo sobre la
        peseta menciona el fútbol una vez y no sirve para contestar qué es el fútbol.
        """
        if not claves or not set(claves) <= self.pesos.keys():
            return []
        rara = max(claves, key=self.idf.get)
        if len(self.pesos[rara][0]) > RARA * self.total:
            return []
        return [i for i in self.mejores(pregunta, self.total)
                if self.cuentas[i][rara] >= REPETIDA and all(clave in self.cuentas[i] for clave in claves)][:cuantos]

    def mejor_trozo(self, pregunta, trozos):
        """Posición del trozo de texto con las palabras de la pregunta que más pesan (la suma de sus idf)."""
        suyas = set(palabras(pregunta)) & self.idf.keys()
        pesos = [sum(self.idf[palabra] for palabra in suyas & set(palabras(trozo))) for trozo in trozos]
        return pesos.index(max(pesos))
