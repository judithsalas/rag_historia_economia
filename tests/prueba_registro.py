"""Pruebas del registro de consultas y de su hoja de cálculo, sin modelo de lenguaje.

Uso: python tests/prueba_registro.py

Escriben en una carpeta temporal: el registro de verdad (logs/) no se toca. Necesitan lo mismo
que las de la consulta: la base vectorial y `observaciones.csv`.
"""

import io
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ / "src"))

from openpyxl import load_workbook  # noqa: E402

import clio      # noqa: E402
import consulta  # noqa: E402
import prompts   # noqa: E402
import registro  # noqa: E402

PLAN_MARSHALL = "¿Qué fue el Plan Marshall?"
PARO = "¿Cuál fue el paro de España en 2013?"
TORTILLA = "Receta de tortilla de patatas"
CRUDO = "El Plan Marshall fue un programa de ayuda a Europa [1]."
DE_LA_API = "claude-de-prueba"   # identificador inventado: el de verdad está en .env y aquí no hace falta


def setUpModule():
    # El modelo inventado cuesta lo que el mayor de la API: 4 $ y 20 $ por millón de tokens.
    cambio = mock.patch.dict(clio.PRECIOS, {DE_LA_API: (4.0, 20.0)})
    cambio.start()
    unittest.addModuleCleanup(cambio.stop)


def responder(pregunta, modelo=DE_LA_API):
    """Respuesta del sistema con un modelo de mentira, que dice haber consumido 1.000 y 200 tokens en modo rápido."""
    def de_mentira(prompt, modelo, traza=None):
        traza.update(tokens_prompt=1000, tokens_salida=200, rapido=True)
        return CRUDO

    with mock.patch.object(consulta, "pedir", de_mentira):
        return consulta.responder(pregunta, modelo)


class Registro(unittest.TestCase):

    def setUp(self):
        carpeta = tempfile.TemporaryDirectory()
        self.addCleanup(carpeta.cleanup)
        self.ruta = Path(carpeta.name) / "logs" / "consultas.jsonl"      # la carpeta aún no existe: la crea apuntar
        cambio = mock.patch.object(registro, "RUTA", self.ruta)
        cambio.start()
        self.addCleanup(cambio.stop)

    def lineas(self):
        return [json.loads(linea) for linea in self.ruta.read_text(encoding="utf-8").splitlines()]

    def test_una_respuesta_con_modelo_deja_lo_que_se_envio_y_lo_que_costo(self):
        resultado = responder(PLAN_MARSHALL)
        registro.apuntar(PLAN_MARSHALL, resultado)
        (apunte,) = self.lineas()
        self.assertEqual((apunte["pregunta"], apunte["tipo"], apunte["modelo"], apunte["abstencion"]),
                         (PLAN_MARSHALL, "cualitativa", DE_LA_API, False))
        self.assertEqual(apunte["respuesta"], resultado["respuesta"])
        self.assertRegex(apunte["fecha"], r"^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ$")
        llamada = apunte["llamada"]
        self.assertEqual(llamada["prompt"], resultado["llamada"]["prompt"])
        self.assertEqual((llamada["crudo"], llamada["tokens_prompt"], llamada["tokens_salida"]), (CRUDO, 1000, 200))
        # 1.000 tokens a 4 $ el millón y 200 a 20 $, por dos al ir en modo rápido
        self.assertAlmostEqual(llamada["dolares"], 0.016)
        self.assertEqual([evidencia["n"] for evidencia in apunte["evidencias"]], [1, 2, 3, 4, 5, 6])
        self.assertEqual([evidencia["por_palabras"] for evidencia in apunte["evidencias"]], [False] * 5 + [True])
        self.assertEqual([evidencia["citada"] for evidencia in apunte["evidencias"]], [True] + [False] * 5)
        for evidencia, original in zip(apunte["evidencias"], resultado["evidencias"]):
            self.assertEqual(evidencia["id_padre"], original["padre"]["id_padre"])
            self.assertTrue(evidencia["valida"] and evidencia["url"].startswith("https://"))
            self.assertNotIn("texto", evidencia)       # el texto ya va, entero, en el prompt

    def test_una_cifra_no_lleva_llamada_ni_evidencias(self):
        registro.apuntar(PARO, responder(PARO))
        (apunte,) = self.lineas()
        self.assertEqual((apunte["tipo"], apunte["modelo"], apunte["llamada"], apunte["evidencias"]),
                         ("cuantitativa", None, None, []))
        self.assertIn("26,09", apunte["respuesta"])

    def test_una_abstencion_guarda_el_motivo_y_los_documentos_descartados(self):
        registro.apuntar(TORTILLA, responder(TORTILLA))
        (apunte,) = self.lineas()
        self.assertTrue(apunte["abstencion"])
        self.assertEqual(apunte["respuesta"], prompts.MENSAJE_SIN_DATOS)
        self.assertIn("el mínimo es 0,55", apunte["motivo"])
        self.assertEqual((apunte["llamada"], apunte["minimo"]), (None, prompts.UMBRAL_SIMILITUD))
        self.assertEqual(len(apunte["evidencias"]), 5)
        self.assertFalse(any(evidencia["valida"] or evidencia["citada"] for evidencia in apunte["evidencias"]))

    def test_el_registro_solo_crece_y_las_ultimas_son_las_del_final(self):
        for anio in range(2010, 2017):
            pregunta = f"¿Cuál fue el paro de España en {anio}?"
            registro.apuntar(pregunta, responder(pregunta))
        self.assertEqual(len(self.lineas()), 7)
        self.assertEqual([apunte["pregunta"][-5:-1] for apunte in registro.ultimas()], ["2012", "2013", "2014", "2015", "2016"])
        self.assertEqual(len(registro.ultimas(2)), 2)
        self.assertEqual(registro.ultimas(0), [])

    def test_una_linea_rota_se_salta_y_sin_fichero_no_hay_apuntes(self):
        self.assertEqual(registro.leer(), [])
        registro.apuntar(PARO, responder(PARO))
        with self.ruta.open("a", encoding="utf-8") as fichero:
            fichero.write('{"pregunta": "a medias", "respu\n[1, 2]\n\n')
        registro.apuntar(PARO, responder(PARO))
        self.assertEqual([apunte["pregunta"] for apunte in registro.leer()], [PARO, PARO])

    def test_el_coste_solo_se_da_si_se_sabe(self):
        llamada = {"modelo": DE_LA_API, "tokens_prompt": 1000, "tokens_salida": 200, "rapido": False}
        self.assertAlmostEqual(registro.coste(llamada), 0.008)
        self.assertIsNone(registro.coste({**llamada, "modelo": "gemma4:12b"}))        # local: no cuesta
        self.assertIsNone(registro.coste({"modelo": DE_LA_API}))              # respuesta no válida: sin consumo


class Hoja(unittest.TestCase):
    """La hoja de cálculo que sale del registro: una hoja de respuestas y otra de documentos recuperados."""

    @classmethod
    def setUpClass(cls):
        carpeta = tempfile.TemporaryDirectory()
        cls.addClassCleanup(carpeta.cleanup)
        with mock.patch.object(registro, "RUTA", Path(carpeta.name) / "consultas.jsonl"):
            formula = "=1+1 ¿Qué fue el Plan Marshall?"       # una pregunta que empieza como una fórmula
            for pregunta in (PLAN_MARSHALL, PARO, TORTILLA, formula):
                registro.apuntar(pregunta, responder(pregunta))
            cls.apuntes = registro.ultimas()
        salida = io.BytesIO()
        registro.libro_de(cls.apuntes).save(salida)      # se guarda y se vuelve a leer: es lo que abrirá Excel
        cls.libro = load_workbook(io.BytesIO(salida.getvalue()))

    def filas(self, hoja):
        return [list(fila) for fila in self.libro[hoja].iter_rows(values_only=True)]

    def test_dos_hojas_con_sus_titulos_y_una_fila_por_respuesta(self):
        self.assertEqual(self.libro.sheetnames, ["Respuestas", "Evidencias"])
        respuestas, evidencias = self.filas("Respuestas"), self.filas("Evidencias")
        self.assertEqual(respuestas[0], [titulo for titulo, _ in registro.RESPUESTAS])
        self.assertEqual(evidencias[0], [titulo for titulo, _ in registro.EVIDENCIAS])
        self.assertEqual([fila[0] for fila in respuestas[1:]], [1, 2, 3, 4])
        self.assertEqual([fila[2] for fila in respuestas[1:]], [apunte["pregunta"] for apunte in self.apuntes])
        self.assertEqual(len(evidencias) - 1, sum(len(apunte["evidencias"]) for apunte in self.apuntes))

    def test_la_respuesta_y_sus_referencias_van_en_columnas_distintas(self):
        _, _, _, texto, referencias, insuficiente, motivo, tipo, modelo, segundos = self.filas("Respuestas")[1]
        self.assertEqual(texto, "El Plan Marshall fue un programa de ayuda a Europa [1].")
        self.assertTrue(referencias.startswith("[1] ") and "https://" in referencias)
        self.assertNotIn("Referencias:", texto + referencias)
        self.assertEqual((insuficiente, motivo, tipo, modelo), ("No", None, "cualitativa", "API de Claude"))
        self.assertIsInstance(segundos, (int, float))           # un número, no un texto: se puede ordenar y sumar

    def test_una_abstencion_dice_evidencia_insuficiente_y_por_que(self):
        fila = self.filas("Respuestas")[3]
        self.assertEqual((fila[3], fila[4], fila[5], fila[8]), (prompts.MENSAJE_SIN_DATOS, None, "Sí", "ninguno"))
        self.assertIn("el mínimo es 0,55", fila[6])

    def test_una_cifra_lleva_sus_referencias_y_ninguna_evidencia(self):
        fila = self.filas("Respuestas")[2]
        self.assertIn("26,09", fila[3])
        self.assertIn("World Bank", fila[4])
        self.assertNotIn(2, [evidencia[0] for evidencia in self.filas("Evidencias")[1:]])

    def test_cada_documento_recuperado_con_su_similitud_y_lo_que_se_hizo_con_el(self):
        evidencias = self.filas("Evidencias")[1:]
        del_plan = [fila for fila in evidencias if fila[0] == 1]
        # número, cómo se encontró, si se pasó al modelo y si la respuesta la cita
        self.assertEqual([(fila[1], fila[5], fila[6], fila[7]) for fila in del_plan],
                         [(1, "Significado", "Sí", "Sí"), (2, "Significado", "Sí", "No"), (3, "Significado", "Sí", "No"),
                          (4, "Significado", "Sí", "No"), (5, "Significado", "Sí", "No"),
                          (6, "Palabras", "Sí", "No")])
        self.assertTrue(all(isinstance(fila[4], float) and fila[8].startswith("https://") for fila in evidencias))
        self.assertEqual({(fila[6], fila[7]) for fila in evidencias if fila[0] == 3}, {("No", "No")})   # la abstención

    def test_un_texto_que_empieza_por_igual_no_se_convierte_en_formula(self):
        celda = self.libro["Respuestas"].cell(5, 3)
        self.assertEqual((celda.value, celda.data_type), ("=1+1 ¿Qué fue el Plan Marshall?", "s"))


if __name__ == "__main__":
    unittest.main()
