"""Pruebas del servidor local (paso 5), sin modelo de lenguaje y sin navegador.

Uso: python tests/prueba_servidor.py

Hablan con la aplicación en memoria, sin abrir ningún puerto. Necesitan lo mismo que las de
la consulta: la base vectorial y `observaciones.csv`.
"""

import importlib
import json
import sys
import unittest
from pathlib import Path
from unittest import mock

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ / "src"))

from starlette.testclient import TestClient  # noqa: E402

import clio  # noqa: E402
import consulta  # noqa: E402
import prompts  # noqa: E402
import vectores  # noqa: E402

servidor = importlib.import_module("5_servir")   # un nombre que empieza por número no admite «import»
DE_LA_API = "claude-de-prueba"                   # identificador inventado: el de verdad está en .env y aquí no hace falta


class Servidor(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        # Sin «with», el cliente no ejecuta el arranque: no se carga el modelo de Ollama.
        cls.cliente = TestClient(servidor.aplicacion)
        # La aplicación ofrece un modelo de la API y uno local, nombre .env alguno o no.
        for nombre, valor in (("MODELO", DE_LA_API), ("MODELOS", (DE_LA_API, "gemma4:12b"))):
            cambio = mock.patch.object(consulta, nombre, valor)
            cambio.start()
            cls.addClassCleanup(cambio.stop)

    def preguntar(self, pregunta, **mas):
        respuesta = self.cliente.post("/api/preguntar", json={"pregunta": pregunta, **mas})
        return respuesta, [json.loads(linea) for linea in respuesta.text.splitlines() if linea]

    def test_una_cifra_llega_por_etapas_y_acaba_en_la_respuesta(self):
        respuesta, eventos = self.preguntar("¿Cuál fue el paro de España en 2013?")
        self.assertEqual(respuesta.status_code, 200)
        self.assertTrue(respuesta.headers["content-type"].startswith("application/x-ndjson"))
        self.assertEqual([evento["etapa"] for evento in eventos], ["lectura", "cifras", "respuesta"])
        final = eventos[-1]
        self.assertIn("26,09", final["respuesta"])
        self.assertEqual((final["tipo"], final["abstencion"], final["modelo"]), ("cuantitativa", False, None))

    def test_sin_evidencias_llega_la_frase_exacta(self):
        _, eventos = self.preguntar("Receta de tortilla de patatas")
        self.assertEqual([evento["etapa"] for evento in eventos], ["lectura", "buscando", "evidencias", "respuesta"])
        self.assertEqual(eventos[-1]["respuesta"], prompts.MENSAJE_SIN_DATOS)
        self.assertTrue(eventos[-1]["abstencion"])

    def test_la_pregunta_se_limpia_de_espacios_antes_de_responder(self):
        with mock.patch.object(consulta, "responder", wraps=consulta.responder) as llamada:
            self.preguntar("  ¿Cuál fue el paro   de España\nen 2013?  ")
        self.assertEqual(llamada.call_args.args[0], "¿Cuál fue el paro de España en 2013?")

    def test_una_evolucion_trae_su_tabla_por_celdas(self):
        _, eventos = self.preguntar("¿Cómo evolucionó el desempleo en España entre 2008 y 2015?")
        final = eventos[-1]
        self.assertEqual(len(final["tablas"]), 1)
        tabla = final["tablas"][0]
        self.assertEqual(tabla["columnas"], ["Año", "España"])
        self.assertEqual([fila[0] for fila in tabla["filas"]], [str(anio) for anio in range(2008, 2016)])
        self.assertEqual(tabla["filas"][5], ["2013", "26,09"])
        # La página busca cada tabla por su título, que es una línea del texto; debajo van sus filas, con sangría.
        lineas = final["respuesta"].split("\n")
        self.assertEqual(lineas[lineas.index(tabla["titulo"]) + 1].split(), tabla["columnas"])
        self.assertEqual(final["evidencias"], [])       # una pregunta de cifras no busca documentos

    def test_una_cifra_suelta_no_trae_tablas(self):
        _, eventos = self.preguntar("¿Cuál fue el paro de España en 2013?")
        self.assertEqual(eventos[-1]["tablas"], [])

    def test_cada_evidencia_llega_con_su_texto_y_el_fragmento_que_coincidio(self):
        with mock.patch.object(consulta, "pedir", return_value="El Plan Marshall fue un programa de ayuda a Europa [1]."):
            _, eventos = self.preguntar("¿Qué fue el Plan Marshall?")
        final = eventos[-1]
        self.assertEqual(final["minimo"], prompts.UMBRAL_SIMILITUD)
        self.assertEqual([ficha["n"] for ficha in final["evidencias"]], [1, 2, 3, 4])
        self.assertEqual([ficha["citada"] for ficha in final["evidencias"]], [True, False, False, False])
        modelo, conocimiento, _, padres = consulta.recursos()
        vector = vectores.vectorizar(modelo, [consulta.interpretar("¿Qué fue el Plan Marshall?")["pregunta"]])[0]
        por_texto = {(padre["titulo"], padre["texto"]): padre for padre in padres.values()}
        for ficha in final["evidencias"]:
            self.assertTrue(ficha["valida"])
            self.assertTrue(ficha["url"].startswith("https://"))
            self.assertTrue(ficha["titulo"] and ficha["lugar"] and "extraído el" in ficha["procedencia"])
            # Las tres partes son el padre entero, que es lo que recibe el modelo...
            padre = por_texto[(ficha["titulo"], ficha["antes"] + ficha["fragmento"] + ficha["despues"])]
            # ...y el fragmento marcado es, de las hijas de ese padre, la más parecida a la pregunta.
            mejor = conocimiento.query(query_embeddings=[vector], n_results=1, where={"id_padre": padre["id_padre"]},
                                       include=["documents", "distances"])
            self.assertEqual(" ".join(ficha["fragmento"].split()), mejor["documents"][0][0])
            self.assertAlmostEqual(ficha["similitud"], 1 - mejor["distances"][0][0], places=3)

    def test_una_evidencia_por_debajo_del_minimo_llega_sin_texto(self):
        _, eventos = self.preguntar("Receta de tortilla de patatas")
        final = eventos[-1]
        self.assertEqual(len(final["evidencias"]), 4)
        for ficha in final["evidencias"]:
            self.assertFalse(ficha["valida"] or ficha["citada"])
            self.assertLess(ficha["similitud"], final["minimo"])
            self.assertNotIn("fragmento", ficha)        # no se pasó al modelo: no se enseña como evidencia
        self.assertIn("similitud 0,4", final["motivo"])

    def test_redacta_el_modelo_elegido_en_la_pagina_y_sin_elegir_el_de_por_defecto(self):
        local = next(modelo for modelo in consulta.MODELOS if not clio.es_de_claude(modelo))
        for mas, esperado in (({"modelo": local}, local), ({}, consulta.MODELO), ({"modelo": ""}, consulta.MODELO)):
            with mock.patch.object(consulta, "responder", wraps=consulta.responder) as llamada:
                self.preguntar("¿Cuál fue el paro de España en 2013?", **mas)     # es de cifras: no llama a ningún modelo
            self.assertEqual(llamada.call_args.args[1], esperado)

    def test_un_modelo_que_no_esta_en_la_lista_no_se_usa(self):
        with mock.patch.object(consulta, "responder") as llamada:
            for modelo in ("claude-que-no-esta", "llama3.2:3b", ["gemma4:12b"], 7):
                respuesta = self.cliente.post("/api/preguntar", json={"pregunta": "¿Qué fue el Plan Marshall?", "modelo": modelo})
                self.assertEqual(respuesta.status_code, 400, modelo)
        llamada.assert_not_called()

    def test_un_fallo_de_la_api_llega_como_error_con_su_motivo(self):
        fallo = clio.FalloDelServicio("la API de Claude ha contestado con un error 401: clave no válida")
        with mock.patch.object(consulta, "responder", side_effect=fallo):
            _, eventos = self.preguntar("¿Qué fue el Plan Marshall?", modelo=DE_LA_API)
        self.assertEqual([evento["etapa"] for evento in eventos], ["error"])
        self.assertIn("No hay respuesta: la API de Claude ha contestado con un error 401", eventos[0]["mensaje"])
        self.assertFalse(servidor.TURNO.locked())

    def test_un_fallo_de_ollama_llega_como_error_y_deja_libre_el_turno(self):
        with mock.patch.object(consulta, "responder", side_effect=ConnectionError("apagado")):
            respuesta, eventos = self.preguntar("¿Qué fue el Plan Marshall?")
        self.assertEqual(respuesta.status_code, 200)
        self.assertEqual([evento["etapa"] for evento in eventos], ["error"])
        self.assertIn("Ollama", eventos[0]["mensaje"])
        self.assertFalse(servidor.TURNO.locked())      # la siguiente pregunta no se queda esperando

    def test_cualquier_otro_fallo_tambien_llega_a_la_pagina(self):
        with mock.patch.object(consulta, "responder", side_effect=RuntimeError("roto")):
            _, eventos = self.preguntar("¿Qué fue el Plan Marshall?")
        self.assertEqual([evento["etapa"] for evento in eventos], ["error"])
        self.assertIn("RuntimeError: roto", eventos[0]["mensaje"])

    def test_peticiones_mal_hechas(self):
        casos = [
            ({"content": '{"pregunta": "hola"}', "headers": {"Content-Type": "text/plain"}}, 415),
            ({"content": "no es json", "headers": {"Content-Type": "application/json"}}, 400),
            ({"json": {"pregunta": "   "}}, 400),
            ({"json": {"otra": "cosa"}}, 400),
            ({"json": ["una", "lista"]}, 400),
            ({"json": {"pregunta": "a" * (servidor.MAX_PREGUNTA + 1)}}, 400),
        ]
        for argumentos, codigo in casos:
            with self.subTest(argumentos=str(argumentos)[:60]):
                respuesta = self.cliente.post("/api/preguntar", **argumentos)
                self.assertEqual(respuesta.status_code, codigo)
                self.assertTrue(respuesta.json()["error"])

    def test_estado_dice_que_modelos_hay_y_cual_se_puede_usar(self):
        fichas = {DE_LA_API: "", "gemma4:12b": "Ollama está cerrado"}
        with mock.patch.object(servidor, "mirar_modelo", lambda modelo: {"id": modelo, "motivo": fichas.get(modelo, "")}):
            estado = self.cliente.get("/api/estado").json()
        self.assertEqual([ficha["id"] for ficha in estado["modelos"]], list(consulta.MODELOS))
        self.assertEqual(estado["modelo"], DE_LA_API)
        self.assertIn("listo", estado)
        with mock.patch.object(servidor, "mirar_modelo", lambda modelo: {"id": modelo, "motivo": "no"}):
            self.assertIsNone(self.cliente.get("/api/estado").json()["modelo"])

    def test_mirar_un_modelo_no_gasta_y_dice_por_que_no_se_puede_usar(self):
        instalados = lambda *nombres: mock.Mock(models=[mock.Mock(model=nombre) for nombre in nombres])  # noqa: E731
        with mock.patch.object(servidor.ollama, "list", return_value=instalados("gemma4:12b", "otro")):
            self.assertEqual(servidor.mirar_modelo("gemma4:12b"),
                             {"id": "gemma4:12b", "nombre": "gemma4:12b", "opcion": "gemma4:12b, en este ordenador",
                              "local": True, "motivo": ""})
        with mock.patch.object(servidor.ollama, "list", return_value=instalados("otro")):
            self.assertIn("no tiene descargado", servidor.mirar_modelo("gemma4:12b")["motivo"])
        with mock.patch.object(servidor.ollama, "list", side_effect=ConnectionError("sin conexión")):
            self.assertEqual(servidor.mirar_modelo("gemma4:12b")["motivo"], "Ollama está cerrado")
        with mock.patch.object(clio, "cliente_claude", return_value=object()) as cliente:
            self.assertEqual(servidor.mirar_modelo(DE_LA_API),
                             {"id": DE_LA_API, "nombre": "la API de Claude", "opcion": "API de Claude",
                              "local": False, "motivo": ""})
        cliente.assert_called_once_with()       # se crea el cliente, pero no se le pide nada
        with mock.patch.object(clio, "cliente_claude", side_effect=clio.FalloDelServicio("falta la clave API_CLAUDE en el fichero .env")):
            self.assertIn("falta la clave", servidor.mirar_modelo(DE_LA_API)["motivo"])

    def test_sirve_la_pagina_y_nada_de_fuera_de_su_carpeta(self):
        portada = self.cliente.get("/")
        self.assertEqual(portada.status_code, 200)
        self.assertIn("La memoria económica", portada.text)
        for ruta in ("/estilos.css", "/app.js", "/fuentes/LibreFranklin.ttf"):
            self.assertEqual(self.cliente.get(ruta).status_code, 200, ruta)
        for ruta in ("/%2e%2e/src/consulta.py", "/..%2f.env", "/fuentes/%2e%2e/%2e%2e/.env"):
            self.assertEqual(self.cliente.get(ruta).status_code, 404, ruta)


if __name__ == "__main__":
    unittest.main()
