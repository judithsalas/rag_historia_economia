"""Pruebas de la muestra que se publica sin servidor (web/muestra.json). No llaman a ningún modelo.

Uso: python tests/prueba_muestra.py
"""

import csv
import json
import sys
import unittest
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ / "src"))

import preparar_muestra  # noqa: E402


class Muestra(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.muestra = json.loads((RAIZ / "web" / "muestra.json").read_text(encoding="utf-8"))

    def test_sin_licencia_libre_solo_queda_el_enlace(self):
        ficha = {"titulo": "Informe", "url": "https://ejemplo.test", "antes": "a", "fragmento": "b", "despues": "c"}
        self.assertEqual(preparar_muestra.publicable(ficha, "Reproducción permitida con fines docentes"),
                         {"titulo": "Informe", "url": "https://ejemplo.test",
                          "licencia": "Reproducción permitida con fines docentes", "reservado": True})
        self.assertEqual(preparar_muestra.publicable(ficha, "CC BY-SA 4.0")["fragmento"], "b")
        self.assertEqual(ficha["fragmento"], "b")   # la de la aplicación local no se toca

    def test_lo_publicado_no_lleva_textos_reservados_ni_lo_enviado_al_modelo(self):
        for pregunta, avisos in self.muestra["respuestas"].items():
            with self.subTest(pregunta):
                final = avisos[-1]
                self.assertEqual(final["etapa"], "respuesta")
                self.assertNotIn("prompt", final["enviado"] or {})
                self.assertIn(final["modelo"], (None, self.muestra["modelo"]["id"]))
                for ficha in final["evidencias"]:
                    if not ficha["licencia"].startswith(preparar_muestra.LIBRES):
                        self.assertNotIn("fragmento", ficha)

    def test_estan_las_preguntas_de_la_portada_y_las_del_enunciado(self):
        with (RAIZ / "evaluation" / "preguntas_control.csv").open(encoding="utf-8-sig", newline="") as fichero:
            del_enunciado = {fila["pregunta"] for fila in csv.DictReader(fichero) if fila["grupo"] == "enunciado"}
        self.assertLessEqual(del_enunciado, set(self.muestra["respuestas"]))
        portada = (RAIZ / "web" / "index.html").read_text(encoding="utf-8").split('<li><button type="button">')[1:]
        for trozo in portada:
            self.assertIn(trozo.split("<")[0], self.muestra["respuestas"])


if __name__ == "__main__":
    unittest.main()
