"""Pruebas de la puntuación a mano (paso 6), con respuestas fabricadas y sin abrir ningún puerto.

Uso: python tests/prueba_auditoria.py
"""

import contextlib
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ / "src"))

from starlette.testclient import TestClient  # noqa: E402

import auditoria  # noqa: E402

MODELOS = ("claude-de-prueba", "local:1b")
BATERIA = [{"id": f"P{n:02}", "grupo": "uno" if n <= 6 else "dos", "tipo": "sin_respuesta" if n == 6 else "cualitativa",
            "pregunta": f"¿Pregunta {n}?", "respuesta_esperada": "Algo."} for n in range(1, 13)]
PADRES = {"p": {"id_padre": "p", "texto": "El plan duró cuatro años."}}


def respuesta(pregunta, modelo, texto="El plan duró cuatro años [1].", abstencion=False):
    evidencia = {"n": 1, "titulo": "Plan", "lugar": "Historia", "url": "https://ejemplo.test/plan", "id_padre": "p", "citada": True}
    return {"id": pregunta, "modelo_pedido": modelo, "abstencion": abstencion, "llamada": {"modelo": modelo}, "evidencias": [evidencia],
            "respuesta": f"{texto} ({pregunta} {MODELOS.index(modelo)})\n\nCifras (leídas):\n- PIB: 3\n\nReferencias:\n[1] Plan — x\n[2] BM — serie PIB: PIB — y"}


RESPUESTAS = [respuesta(fila["id"], modelo, abstencion=(fila["id"], modelo) == ("P01", MODELOS[0])) for fila in BATERIA for modelo in MODELOS]


class Auditoria(unittest.TestCase):

    def setUp(self):
        carpeta = tempfile.TemporaryDirectory()
        self.addCleanup(carpeta.cleanup)
        self.ruta = Path(carpeta.name) / "notas.csv"
        self.parejas = auditoria.elegir(RESPUESTAS, BATERIA)
        self.notas = auditoria.leer_notas(self.ruta, self.parejas)
        self.cliente = TestClient(auditoria.aplicacion_de(auditoria.para_la_pagina(self.parejas, PADRES), self.notas, self.ruta))

    def anotar(self, **cambios):
        pregunta = self.parejas[0][0]["id"]
        return self.cliente.post("/api/nota", json={"pregunta": pregunta, "letra": "A", "campo": "exactitud", "valor": "2", **cambios}).status_code

    def rellenar(self, valor_de):
        for fila, suyas in self.parejas:
            for letra, una in suyas.items():
                self.notas[(fila["id"], letra)].update(dict.fromkeys(auditoria.CRITERIOS, valor_de(fila["id"], una["modelo_pedido"])))

    def test_que_preguntas_entran(self):
        ids = [fila["id"] for fila, _ in self.parejas]
        self.assertEqual(sum(fila["grupo"] == "uno" for fila, _ in self.parejas), 4)
        self.assertEqual(len(ids), 8)
        self.assertNotIn("P01", ids)        # un modelo se abstiene: no hay dos respuestas que comparar
        self.assertNotIn("P06", ids)        # no tiene respuesta en la base
        self.assertEqual(ids, sorted(ids))

    def test_el_sorteo_se_repite_y_no_siempre_va_el_mismo_modelo_primero(self):
        self.assertEqual(auditoria.elegir(list(reversed(RESPUESTAS)), BATERIA), self.parejas)
        self.assertEqual({suyas["A"]["modelo_pedido"] for _, suyas in self.parejas}, set(MODELOS))

    def test_la_pagina_no_sabe_de_que_modelo_es_cada_respuesta(self):
        datos = self.cliente.get("/api/datos")
        for modelo in MODELOS:
            self.assertNotIn(modelo, datos.text)
        una = datos.json()["preguntas"][0]["respuestas"][0]
        self.assertTrue(una["texto"].startswith("El plan duró cuatro años [1]."))
        self.assertNotIn("Cifras (", una["texto"])
        self.assertEqual(una["evidencias"][0]["texto"], PADRES["p"]["texto"])
        self.assertEqual(una["referencias"], ["[2] BM — serie PIB: PIB — y"])
        self.assertIn("Puntuar las respuestas", self.cliente.get("/").text)

    def test_una_nota_se_guarda_al_momento_y_sin_el_modelo(self):
        self.assertEqual(self.anotar(), 200)
        self.assertEqual(self.anotar(campo="observaciones", valor="Bien, pero «corta», con coma"), 200)
        for modelo in MODELOS:
            self.assertNotIn(modelo, self.ruta.read_text(encoding="utf-8-sig"))
        otra_vez = auditoria.leer_notas(self.ruta, self.parejas)[(self.parejas[0][0]["id"], "A")]
        self.assertEqual((otra_vez["exactitud"], otra_vez["fidelidad"], otra_vez["observaciones"]), ("2", "", "Bien, pero «corta», con coma"))

    def test_lo_que_no_es_una_nota_no_se_guarda(self):
        for cambios in ({"valor": "3"}, {"valor": ""}, {"campo": "huella", "valor": "1"}, {"letra": "C"}, {"pregunta": "P99"}, {"pregunta": []},
                        {"campo": "observaciones", "valor": "x" * 2001}):
            with self.subTest(cambios):
                self.assertEqual(self.anotar(**cambios), 400)
        self.assertEqual(self.cliente.post("/api/nota", data={"valor": "2"}).status_code, 415)
        self.assertFalse(self.ruta.exists())

    def test_las_notas_de_otra_respuesta_no_valen(self):
        self.anotar()
        pregunta = self.parejas[0][0]["id"]
        otras = [{**una, "respuesta": "Otra cosa [1]."} if una["id"] == pregunta else una for una in RESPUESTAS]
        with self.assertRaisesRegex(SystemExit, "ya no es la misma"):
            auditoria.leer_notas(self.ruta, auditoria.elegir(otras, BATERIA))

    def test_las_notas_de_un_modelo_van_en_otra_hoja(self):
        persona, modelo = auditoria.rutas("segunda"), auditoria.rutas("segunda", "modelo")
        self.assertEqual(persona[0], modelo[0])
        self.assertEqual(len({*persona[1:], *modelo[1:]}), 4)

    def test_resultado_por_modelo(self):
        with self.assertRaisesRegex(SystemExit, "Faltan notas en 16 de 16"):
            auditoria.resumir(self.parejas, self.notas)
        # El local gana en todas menos en una, que empatan
        self.rellenar(lambda pregunta, modelo: "2" if modelo == MODELOS[1] or pregunta == self.parejas[0][0]["id"] else "1")
        filas, medias = auditoria.resumir(self.parejas, self.notas)
        self.assertEqual(medias["local:1b"]["fidelidad"], 2)
        self.assertEqual(medias["api-claude-otro"]["fidelidad"], 9 / 8)
        self.assertEqual(auditoria.comparar(filas), {"api-claude-otro": 0, "local:1b": 7, "empate": 1})

    def test_el_resultado_se_escribe_con_el_modelo_y_sin_su_identificador(self):
        self.rellenar(lambda pregunta, modelo: "1")
        auditoria.escribir_csv(self.ruta, auditoria.COLUMNAS, self.notas.values())
        respuestas, resultado = self.ruta.with_name("respuestas.jsonl"), self.ruta.with_name("resultado.csv")
        respuestas.write_text("\n".join(json.dumps(una) for una in RESPUESTAS), encoding="utf-8")
        with mock.patch.object(auditoria, "rutas", return_value=(respuestas, self.ruta, resultado)), mock.patch.object(auditoria, "RAIZ", self.ruta.parent), \
             mock.patch.object(auditoria, "leer_csv", side_effect=lambda ruta, leer=auditoria.leer_csv: BATERIA if ruta == auditoria.BATERIA else leer(ruta)), \
             mock.patch.object(sys, "argv", ["auditoria.py", "--resultado"]), contextlib.redirect_stdout(io.StringIO()) as pantalla:
            auditoria.main()
        self.assertIn("empate 8", pantalla.getvalue())
        self.assertEqual({fila["modelo"] for fila in auditoria.leer_csv(resultado)}, {"api-claude-otro", "local:1b"})
        self.assertNotIn(MODELOS[0], resultado.read_text(encoding="utf-8-sig"))


if __name__ == "__main__":
    unittest.main()
