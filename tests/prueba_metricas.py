"""Pruebas de lo que se lleva a MLflow. Usan las tablas de evaluation/ y no abren MLflow.

Uso: python tests/prueba_metricas.py
"""

import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

import metricas  # noqa: E402


class Metricas(unittest.TestCase):

    def test_parte_no_cuenta_los_huecos(self):
        filas = [{"a": "1", "b": "2"}, {"a": "", "b": ""}, {"a": "0", "b": "2"}]
        self.assertEqual(metricas.parte(filas, "a"), 0.5)
        self.assertEqual(metricas.parte(filas, "a", "b"), 0.25)
        self.assertIsNone(metricas.parte(filas[1:2], "a"))

    def test_las_configuraciones_elegidas_dan_lo_publicado(self):
        hijas = {nombre: medidas for nombre, _, medidas in metricas.de_las_hijas()}
        self.assertEqual(round(hijas["30/24, titulo"]["recall_4_todas"], 3), 0.802)
        self.assertEqual(len(hijas), 16)
        busqueda = {nombre: medidas for nombre, _, medidas in metricas.de_la_busqueda()}
        self.assertEqual(round(busqueda["reserva 5 + 1, tope 3"]["recall"], 3), 0.911)

    def test_la_segunda_pasada(self):
        bateria = {nombre: (parametros, medidas) for nombre, parametros, medidas in metricas.de_la_bateria()}
        parametros, medidas = bateria["segunda, api-claude-mayor"]
        self.assertEqual((parametros["k_significado"], parametros["preguntas"]), (5, 48))
        self.assertEqual((medidas["responde_si_la_hay"], medidas["se_abstiene_si_no"]), (34 / 37, 7 / 8))
        self.assertEqual(bateria["segunda, sin modelo"][1]["cifras_correctas"], 1)

    def test_las_notas_a_mano_entran_cuando_existen(self):
        notas = [{"modelo": "gemma4:12b", **dict.fromkeys(metricas.CRITERIOS, nota)} for nota in "12"]
        with mock.patch.object(metricas, "leer", side_effect=lambda nombre, leer=metricas.leer: notas if nombre == "auditoria_segunda_resultado.csv" else leer(nombre)):
            bateria = {nombre: medidas for nombre, _, medidas in metricas.de_la_bateria()}
        self.assertEqual(bateria["segunda, gemma4:12b"]["nota_fidelidad"], 1.5)
        self.assertNotIn("nota_fidelidad", bateria["segunda, api-claude-mayor"])


if __name__ == "__main__":
    unittest.main()
