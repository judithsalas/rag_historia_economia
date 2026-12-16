"""Pruebas del lector de texto plano del paso 1c, con textos fabricados.

Uso: python tests/prueba_documentos.py

No descargan nada ni necesitan datos: cada prueba escribe en memoria un fichero pequeño con
la forma de los de Project Gutenberg y mira qué texto saca el lector.
"""

import importlib
import sys
import unittest
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ / "src"))

import troceado  # noqa: E402

paso = importlib.import_module("1_extraer_documentos")   # un nombre que empieza por número no admite «import»

DOCUMENTO = {"documento_id": "doc_de_prueba", "url": "https://gutenberg.pglaf.org/cache/epub/1/pg1.txt"}
PRINCIPIO = "*** START OF THE PROJECT GUTENBERG EBOOK DE PRUEBA ***"
FINAL = "*** END OF THE PROJECT GUTENBERG EBOOK DE PRUEBA ***"
UN_DISCURSO = [
    "Licencia del editor, que no es texto del documento.", "",
    PRINCIPIO, "",
    "          Discurso de prueba", "            4 de marzo de 1933", "", "",
    "Primer párrafo, que va partido", "en dos renglones.", "",
    "Segundo párrafo.", "", "",
    FINAL, "",
    "Más licencia del editor.",
]
RECOPILACION = [
    PRINCIPIO, "",
    "Discursos de prueba", "", "Fechas de los discursos:", "", "  3 de diciembre de 1929", "  2 de diciembre de 1930", "",
    "***", "",
    "Discurso sobre el estado de la Unión", "3 de diciembre de 1929", "",
    "Al Congreso:", "",
    "LA BANCA", "",
    "Los bancos necesitan una reforma.", "",
    "EL ARANCEL.", "",
    "Value of sales - 93% of 1928", "",
    "***", "",
    "Discurso sobre el estado de la Unión", "2 de diciembre de 1930", "",
    "La depresión continúa.", "",
    FINAL,
]


def leer(lineas, documento=DOCUMENTO, salto="\r\n"):
    """Lo que el lector saca de un fichero con esas líneas: una lista, una línea de texto por elemento."""
    texto, paginas = paso.leer_txt(salto.join(lineas).encode("utf-8"), documento)
    assert paginas is None   # un texto plano no tiene páginas
    return texto.split("\n")


class LectorDeTextoPlano(unittest.TestCase):

    def test_un_discurso_suelto(self):
        self.assertEqual(leer(UN_DISCURSO), [
            "== Discurso de prueba, 4 de marzo de 1933 ==",        # el primer bloque es el título
            "Primer párrafo, que va partido en dos renglones.",    # los renglones seguidos se juntan
            "Segundo párrafo.",
        ])

    def test_da_igual_como_acaben_las_lineas(self):
        self.assertEqual(leer(UN_DISCURSO, salto="\n"), leer(UN_DISCURSO, salto="\r\n"))

    def test_una_recopilacion_da_una_seccion_por_discurso(self):
        self.assertEqual(leer(RECOPILACION), [
            # Lo de antes del primer separador es el índice: no entra
            "== Discurso sobre el estado de la Unión, 3 de diciembre de 1929 ==",
            "Al Congreso:",
            "=== LA BANCA ===",                       # una línea suelta en mayúsculas es un apartado
            "Los bancos necesitan una reforma.",
            "EL ARANCEL.",                            # con punto final es una frase, no un título
            "Value of sales - 93% of 1928",           # con minúsculas, tampoco
            "== Discurso sobre el estado de la Unión, 2 de diciembre de 1930 ==",
            "La depresión continúa.",
        ])

    def test_un_padre_no_mezcla_dos_discursos(self):
        articulo = {"documento_id": "doc_de_prueba", "huella": "0" * 40, "texto": "\n".join(leer(RECOPILACION))}
        padres, hijas = troceado.trocear(articulo, ["T03"], paso.IDENTIDAD)
        self.assertEqual([padre["seccion"] for padre in padres],
                         ["Discurso sobre el estado de la Unión, 3 de diciembre de 1929",
                          "Discurso sobre el estado de la Unión, 2 de diciembre de 1930"])
        self.assertIn("LA BANCA", padres[0]["texto"])
        self.assertNotIn("La depresión continúa.", padres[0]["texto"])

    def test_el_script_para_si_el_fichero_no_es_lo_que_espera(self):
        casos = {
            "sin la marca del principio": [linea for linea in UN_DISCURSO if linea != PRINCIPIO],
            "sin la marca del final": [linea for linea in UN_DISCURSO if linea != FINAL],
            "con dos marcas de principio": [PRINCIPIO] + UN_DISCURSO,
            "con las marcas al revés": [FINAL, "", "Texto.", "", PRINCIPIO],
            "sin texto tras el título": [PRINCIPIO, "", "Solo un título", "", FINAL],
            "con dos separadores seguidos": [PRINCIPIO, "", "***", "", "***", "", "Título", "", "Texto.", "", FINAL],
            "que empieza por un párrafo y no por un título": [PRINCIPIO, "", " ".join(["palabra"] * 40), "", "Texto.", "", FINAL],
        }
        for nombre, lineas in casos.items():
            with self.subTest(nombre), self.assertRaises(SystemExit):
                leer(lineas)

    def test_el_script_para_si_no_es_utf8_o_no_conoce_el_sitio(self):
        with self.assertRaises(SystemExit):
            paso.leer_txt("\r\n".join(UN_DISCURSO).encode("latin-1"), DOCUMENTO)
        with self.assertRaises(SystemExit):
            leer(UN_DISCURSO, {"documento_id": "doc_de_prueba", "url": "https://example.org/discurso.txt"})


if __name__ == "__main__":
    unittest.main()
