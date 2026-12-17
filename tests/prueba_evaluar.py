"""Pruebas de las medidas de la evaluación (paso 6), con datos fabricados.

Uso: python tests/prueba_evaluar.py

No llaman a ningún modelo ni buscan en la base: cada prueba fabrica una respuesta pequeña y
mira qué mide de ella el evaluador. La última lee la batería de control de verdad para
comprobar que no tiene erratas ni repite preguntas del desarrollo.
"""

import contextlib
import csv
import importlib
import io
import re
import sys
import tempfile
import unicodedata
import unittest
from fractions import Fraction
from pathlib import Path
from unittest import mock

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ / "src"))

import consulta  # noqa: E402
import prompts  # noqa: E402

evaluar = importlib.import_module("6_evaluar")   # un nombre que empieza por número no admite «import»

F = Fraction
PARO = {"indicador_id": "paro_x", "nombre_es": "Tasa de paro", "unidad": "% de la población activa",
        "frecuencia": "anual", "codigo_fuente": "SL.UEM"}
PARO_MENSUAL = {"indicador_id": "paro_m", "nombre_es": "Tasa de paro, 1929-1942 (mensual)",
                "unidad": "% de la población activa", "frecuencia": "mensual", "codigo_fuente": "M0892"}
CATALOGO = {"paro_x": PARO, "paro_m": PARO_MENSUAL}
REGION = "Oriente Medio, Norte de África, Afganistán y Pakistán"     # un nombre de ámbito con comas
AMBITOS = {"ESP": {"nombre_es": "España"}, "MEA": {"nombre_es": REGION}, "USA": {"nombre_es": "Estados Unidos"}}
OBSERVACIONES = {("paro_x", "ESP"): {"2012": F("24.789"), "2013": F("26.094")},
                 ("paro_x", "MEA"): {"2013": F("10.5")},
                 ("paro_m", "USA"): {"1933-01": F(20), "1933-02": F(21), "2020-04": F("14.8")}}
RESPUESTA = f"""Cifras (leídas de las series y calculadas por el programa, no por el modelo):
- Tasa de paro (% de la población activa), España, 2013: 26,09 (valor de la fuente: 26.094) [1]
- Tasa de paro (% de la población activa), {REGION}, 2013: 10,50 [1]
- Tasa de paro, 1929-1942 (mensual) (% de la población activa), Estados Unidos, 1933: 20,50 (media de los 2 meses con dato) [2]
- Tasa de paro, 1929-1942 (mensual) (% de la población activa), Estados Unidos, abril de 2020: 14,80 [2]
- Tasa de paro (% de la población activa), España. Variación entre 2012 y 2013: 1,31 puntos [1]. Cálculo: X_2013 − X_2012

Notas y limitaciones:
[1] Solo desde 1991; su máximo, 25.59, en mayo de 1933; un 3,14 que no es ninguna cifra de la respuesta.

Referencias:
[1] Banco de prueba — serie SL.UEM: Tasa de paro — https://ejemplo.test/paro (extraído el 2026-12-16)
[2] Otra fuente — serie M0892: Tasa de paro, 1929-1942 (mensual) — https://ejemplo.test/m (extraído el 2026-12-16)"""
TABLA = {"titulo": "Tasa de paro (% de la población activa) [1]. Por año, valores con dos decimales:",
         "columnas": ["Año", "España", REGION], "filas": [["2012", "24,79", "—"], ["2013", "26,09", "10,50"]]}


def resultado(respuesta=RESPUESTA, tablas=(TABLA,), evidencias=(), tipo="cuantitativa", llamada=None):
    return {"respuesta": respuesta, "tablas": list(tablas), "evidencias": list(evidencias), "lectura": {"tipo": tipo, "pide": tipo},
            "llamada": llamada, "segundos": 0.012}


def fila(**cambios):
    base = {"id": "P01", "pregunta": "¿?", "tipo": "cuantitativa", "grupo": "cobertura", "respuesta_esperada": "",
            "fuentes_esperadas": [], "series_esperadas": [], "valores_esperados": [], "observaciones": ""}
    return {**base, **cambios}


class Numeros(unittest.TestCase):

    def test_solo_cuentan_los_numeros_con_decimales_y_los_de_la_fuente(self):
        numeros = evaluar.numeros_de("España, 2013: 26,09 (valor de la fuente: 26.094) [1]; 1.675.615.519.484,96; -3,77")
        self.assertEqual(numeros, [(F("26.09"), 2), (F("1675615519484.96"), 2), (F("-3.77"), 2), (F("26.094"), 3)])

    def test_coincide_si_es_el_redondeo_de_lo_que_se_ensena(self):
        self.assertTrue(evaluar.coincide(F("26.094"), F("26.09"), 2))
        self.assertFalse(evaluar.coincide(F("26.094"), F("26.10"), 2))
        self.assertTrue(evaluar.coincide(F("37.375"), F("37.38"), 2))     # justo en medio: vale hacia arriba…
        self.assertTrue(evaluar.coincide(F("37.375"), F("37.37"), 2))     # …y hacia abajo
        self.assertFalse(evaluar.coincide(F("-2.6"), F("-2.58"), 2))      # dos fuentes distintas no se confunden
        self.assertFalse(evaluar.coincide(F("26.094"), F("26.09"), 3))    # con tres decimales tendría que ser 26,094
        self.assertFalse(evaluar.coincide(None, F("26.09"), 2))           # sin dato en el fichero, nada coincide

    def test_el_bloque_de_cifras_no_incluye_las_notas(self):
        bloque = evaluar.bloque_de_cifras(RESPUESTA)
        self.assertIn("Variación entre 2012 y 2013", bloque)
        self.assertNotIn("3,14", bloque)
        self.assertEqual(evaluar.bloque_de_cifras(prompts.MENSAJE_SIN_DATOS), "")


class Cifras(unittest.TestCase):

    def leidas(self, respuesta=RESPUESTA):
        return evaluar.cifras_leidas(resultado(respuesta), CATALOGO, AMBITOS, OBSERVACIONES)

    def test_cada_cifra_leida_lleva_el_valor_del_fichero(self):
        leidas = {donde: (mostrado, del_fichero) for donde, mostrado, _, del_fichero in self.leidas()}
        self.assertEqual(leidas, {
            "paro_x, ESP, 2013": (F("26.09"), F("26.094")),
            "paro_x, ESP, 2013 (valor de la fuente)": (F("26.094"), F("26.094")),
            "paro_x, MEA, 2013": (F("10.5"), F("10.5")),
            "paro_m, USA, 1933": (F("20.5"), F("20.5")),               # media de los meses con dato
            "paro_m, USA, abril de 2020": (F("14.8"), F("14.8")),
            "paro_x, ESP, 2012": (F("24.79"), F("24.789")),            # de la tabla
        })
        self.assertEqual(len(self.leidas()), 8)                        # las 5 de las líneas y 3 celdas; «—» no cuenta
        self.assertTrue(all(evaluar.coincide(del_fichero, mostrado, decimales)
                            for _, mostrado, decimales, del_fichero in self.leidas()))

    def test_una_cifra_cambiada_no_coincide(self):
        distintas = [donde for donde, mostrado, decimales, del_fichero in self.leidas(RESPUESTA.replace("26,09 (", "26,19 ("))
                     if not evaluar.coincide(del_fichero, mostrado, decimales)]
        self.assertEqual(distintas, ["paro_x, ESP, 2013"])

    def test_un_periodo_que_el_fichero_no_tiene_no_coincide(self):
        leidas = self.leidas(RESPUESTA.replace("España, 2013: 26,09", "España, 2014: 26,09"))
        self.assertIn(("paro_x, ESP, 2014", F("26.09"), 2, None), leidas)

    def test_las_series_citadas_salen_de_las_referencias(self):
        self.assertEqual(evaluar.series_citadas(RESPUESTA, CATALOGO), {"paro_x", "paro_m"})


class Recuperacion(unittest.TestCase):

    def test_recall_precision_y_puesto_por_documento(self):
        medida = evaluar.recuperacion(["a", "b"], ["x", "a", "a", "y"])
        self.assertEqual(medida, {"recall": 0.5, "precision": 0.5, "puesto": 2})

    def test_sin_ningun_acierto(self):
        self.assertEqual(evaluar.recuperacion(["a"], ["x", "y"]), {"recall": 0.0, "precision": 0.0, "puesto": None})
        self.assertEqual(evaluar.recuperacion(["a"], []), {"recall": 0.0, "precision": 0.0, "puesto": None})


class Medir(unittest.TestCase):
    DE_WIKIPEDIA = {("es", "66955"): "wiki_es_66955"}
    EVIDENCIAS = [{"similitud": 0.80, "por_palabras": False, "padre": {"documento_id": "oh_marshall_plan"}},
                  {"similitud": 0.85, "por_palabras": True, "padre": {"pageid": 66955, "idioma": "es"}}]

    def medir(self, de_la_bateria, del_sistema):
        return evaluar.medir(de_la_bateria, del_sistema, CATALOGO, AMBITOS, OBSERVACIONES, self.DE_WIKIPEDIA)

    def test_una_pregunta_de_cifras_que_sale_bien(self):
        medida = self.medir(fila(series_esperadas=["paro_x"], valores_esperados=[F("26.094"), F("1.305")]), resultado())
        self.assertEqual(medida["pegas"], "")
        self.assertEqual((medida["camino_correcto"], medida["da_cifras"], medida["llega_al_modelo"]), (1, 1, 0))
        self.assertEqual((medida["n_valores_hallados"], medida["n_series_halladas"]), (2, 1))
        self.assertEqual((medida["n_cifras"], medida["n_cifras_correctas"]), (8, 8))
        self.assertEqual(medida["recall"], "")              # no espera ningún documento: no se mide la búsqueda

    def test_lo_que_falta_se_dice_en_las_pegas(self):
        medida = self.medir(fila(tipo="mixta", fuentes_esperadas=["wiki_es_66955"], series_esperadas=["pib_x"],
                                 valores_esperados=[F("99.9")]),
                            resultado(RESPUESTA.replace("26,09 (", "26,19 ("), llamada=None))
        for pega in ("camino cuantitativa", "los documentos no llegan al modelo", "sin la serie pib_x",
                     "sin el valor 99.9", "cifra distinta de la del fichero: paro_x, ESP, 2013"):
            self.assertIn(pega, medida["pegas"])
        self.assertEqual((medida["n_cifras"], medida["n_cifras_correctas"]), (8, 7))

    def test_la_busqueda_se_mide_con_el_documento_de_cada_evidencia(self):
        del_sistema = resultado(prompts.MENSAJE_SIN_DATOS, (), self.EVIDENCIAS, "cualitativa", {"modelo": "ninguno"})
        medida = self.medir(fila(tipo="cualitativa", fuentes_esperadas=["wiki_es_66955", "otro"]), del_sistema)
        self.assertEqual(medida["evidencias"], "oh_marshall_plan|wiki_es_66955")
        self.assertEqual((medida["recall"], medida["precision"], medida["puesto"]), (0.5, 0.5, 2))
        self.assertEqual((medida["mejor_similitud"], medida["llega_al_modelo"], medida["pegas"]), (0.80, 1, ""))
        sin_acierto = self.medir(fila(tipo="cualitativa", fuentes_esperadas=["otro"]), del_sistema)
        self.assertEqual(sin_acierto["pegas"], "ningún documento esperado entre las evidencias")

    def test_una_pregunta_sin_respuesta_no_puede_dar_cifras(self):
        medida = self.medir(fila(tipo="sin_respuesta", respuesta_esperada=prompts.MENSAJE_SIN_DATOS), resultado())
        self.assertEqual(medida["camino_correcto"], "")     # no hay un camino «correcto» para lo que no tiene respuesta
        self.assertEqual(medida["pegas"], "da cifras")

    def test_el_resumen_cuenta_por_grupos(self):
        bien = self.medir(fila(series_esperadas=["paro_x"], valores_esperados=[F("26.094")]), resultado())
        mal = self.medir(fila(id="P02", series_esperadas=["pib_x"], valores_esperados=[F("99.9")]), resultado())
        resumen = evaluar.resumir([bien, mal])
        self.assertEqual((resumen["preguntas"], resumen["camino"], resumen["series"], resumen["valores"],
                          resumen["cifras"], resumen["sin_pegas"], resumen["recall"]),
                         (2, "2/2", "1/2", "1/2", "16/16", "1/2", ""))


class SinModelo(unittest.TestCase):

    def test_mientras_dura_quien_redacta_se_abstiene_y_despues_vuelve_la_llamada_de_verdad(self):
        de_verdad = evaluar.consulta.pedir
        with evaluar.sin_modelo():
            self.assertEqual(evaluar.consulta.pedir("un prompt", "un modelo"), prompts.MENSAJE_SIN_DATOS)
        self.assertIs(evaluar.consulta.pedir, de_verdad)
        with self.assertRaises(RuntimeError):
            with evaluar.sin_modelo():
                raise RuntimeError("algo falla a mitad")
        self.assertIs(evaluar.consulta.pedir, de_verdad)


class ConModelo(unittest.TestCase):
    TEXTO = ("El plan dio ayudas [1]. Duró cuatro años [2].\n\nReferencias:\n[1] Plan — https://ejemplo.test/plan\n"
             "[2] Otro — https://ejemplo.test/otro")

    def medir(self, tipo="cualitativa", respuesta=TEXTO, citados=("plan",), abstencion=False, avisos=(), fuentes=("plan",)):
        apunte = {"respuesta": respuesta, "abstencion": abstencion, "avisos": list(avisos), "segundos": 3.2, "modelo_pedido": "local:1b",
                  "evidencias": [{"documento": documento, "citada": documento in citados} for documento in ("plan", "otro")],
                  "llamada": {"tokens_prompt": 100, "tokens_salida": 20, "dolares": None}}
        return evaluar.medir_respuesta(fila(tipo=tipo, fuentes_esperadas=list(fuentes)), apunte)

    def test_una_explicacion_con_sus_citas(self):
        medida = self.medir()
        self.assertEqual((medida["decide_bien"], medida["cita_lo_esperado"], medida["n_citas"], medida["pegas"]), (1, 1, 2, ""))
        self.assertEqual((medida["dolares"], medida["tokens_prompt"]), ("", 100))

    def test_cada_tipo_tiene_su_manera_de_estar_respondido(self):
        nada = {"respuesta": prompts.MENSAJE_SIN_DATOS, "citados": (), "abstencion": True}
        self.assertEqual([self.medir(tipo, **nada)["decide_bien"] for tipo in evaluar.TIPOS], [0, 0, 0, 1, ""])
        self.assertEqual([self.medir(tipo, RESPUESTA, citados=())["decide_bien"] for tipo in evaluar.TIPOS], [0, 1, 0, 0, ""])
        self.assertEqual([self.medir(tipo, "Dio ayudas [1].\n\n" + RESPUESTA)["decide_bien"] for tipo in evaluar.TIPOS],
                         [1, 1, 1, 0, ""])
        self.assertIn("se abstiene", self.medir(**nada)["pegas"])
        self.assertIn("responde y no hay evidencia", self.medir("sin_respuesta")["pegas"])

    def test_las_pegas_de_una_respuesta(self):
        self.assertEqual(self.medir(citados=("otro",))["pegas"], "no cita ningún documento esperado")
        sin_url = self.medir(respuesta=self.TEXTO.replace("https://ejemplo.test/otro", ""))
        self.assertEqual((sin_url["n_citas_sin_direccion"], sin_url["pegas"]), (1, "citas sin dirección en las referencias"))
        quitado = self.medir(avisos=["quitado (sin cita): «Fue un éxito.»", f"quitado ({consulta.SIN_PUNTOS_DEBAJO}): «Medidas:»"])
        self.assertEqual((quitado["frases_quitadas"], quitado["pegas"]), (1, "frases quitadas: 1"))

    def test_la_pasada_sigue_donde_iba_y_no_mezcla_preguntas(self):
        def responde(pregunta, modelo):
            pedidas.append((pregunta, modelo))
            return {**resultado(prompts.MENSAJE_SIN_DATOS, (), tipo="cualitativa"), "modelo": modelo, "citadas": [],
                    "abstencion": True, "motivo": "", "avisos": []}
        una, otra = fila(id="P01", pregunta="¿Una?"), fila(id="P02", pregunta="¿Otra?")
        with tempfile.TemporaryDirectory() as carpeta, mock.patch.object(consulta, "responder", responde), \
                contextlib.redirect_stdout(io.StringIO()):
            ruta, pedidas = Path(carpeta) / "respuestas.jsonl", []
            evaluar.responder_bateria([una], ["a"], ruta, {})
            hechas = evaluar.responder_bateria([una, otra], ["a", "b"], ruta, {})
            self.assertEqual(pedidas, [("¿Una?", "a"), ("¿Otra?", "a"), ("¿Una?", "b"), ("¿Otra?", "b")])
            self.assertEqual(set(hechas), {("P01", "a"), ("P02", "a"), ("P01", "b"), ("P02", "b")})
            with self.assertRaises(SystemExit):
                evaluar.responder_bateria([fila(id="P01", pregunta="¿Distinta?")], ["a"], ruta, {})


class Bateria(unittest.TestCase):
    DOCUMENTOS = {"wiki_es_66955"}
    BUENA = ["P01", "¿Qué fue el Plan Marshall?", "cualitativa", "cobertura", "Ayuda a Europa", "wiki_es_66955", "", "", ""]

    def leer(self, *filas, columnas=evaluar.COLUMNAS):
        with tempfile.TemporaryDirectory() as carpeta:
            ruta = Path(carpeta) / "bateria.csv"
            with ruta.open("w", encoding="utf-8-sig", newline="") as fichero:
                csv.writer(fichero, lineterminator="\n").writerows([columnas, *filas])
            return evaluar.leer_bateria(ruta, self.DOCUMENTOS, CATALOGO)

    def test_las_listas_se_separan_y_los_valores_son_exactos(self):
        cifra = ["P02", "¿Paro?", "mixta", "a_ciegas", "26,09", "wiki_es_66955", "paro_x|paro_m", "26.094|-3.5", ""]
        primera, segunda = self.leer(self.BUENA, cifra)
        self.assertEqual((primera["fuentes_esperadas"], primera["series_esperadas"], primera["valores_esperados"]),
                         (["wiki_es_66955"], [], []))
        self.assertEqual((segunda["series_esperadas"], segunda["valores_esperados"]),
                         (["paro_x", "paro_m"], [F("26.094"), F("-3.5")]))

    def test_cada_errata_para_el_programa_y_dice_cual_es(self):
        def con(**cambios):
            return [cambios.get(columna, valor) for columna, valor in zip(evaluar.COLUMNAS, self.BUENA)]
        erratas = {
            "tipo «historica»": con(tipo="historica"),
            "grupo «mias»": con(grupo="mias"),
            "«wiki_es_1» no está en el corpus": con(fuentes_esperadas="wiki_es_66955|wiki_es_1"),
            "«pib_x» no está en el catálogo": con(series_esperadas="pib_x"),
            "le falta la fuente esperada": con(fuentes_esperadas=""),
            "le falta la serie esperada": con(tipo="cuantitativa"),
            "no es la frase de abstención": con(tipo="sin_respuesta", respuesta_esperada="No lo sé."),
            "no es un número con punto decimal": con(valores_esperados="26,09"),
        }
        for mensaje, mala in erratas.items():
            with self.subTest(mensaje), self.assertRaises(SystemExit) as salida:
                self.leer(mala)
            self.assertIn(f"P01: ", str(salida.exception))
            self.assertIn(mensaje, str(salida.exception))
        with self.assertRaises(SystemExit) as salida:
            self.leer(self.BUENA, self.BUENA)
        self.assertIn("P01: id repetido", str(salida.exception))
        with self.assertRaises(SystemExit) as salida:
            self.leer(self.BUENA[:-1], columnas=evaluar.COLUMNAS[:-1])
        self.assertIn("las columnas tienen que ser", str(salida.exception))

    def test_la_bateria_de_control_no_tiene_erratas_ni_repite_preguntas_del_desarrollo(self):
        catalogo = {serie["indicador_id"]: serie for serie in evaluar.leer_csv(evaluar.CATALOGO / "indicadores.csv")}
        del_corpus = {documento["documento_id"] for documento in evaluar.leer_csv(evaluar.CATALOGO / "corpus.csv")}
        bateria = evaluar.leer_bateria(evaluar.BATERIA, del_corpus, catalogo)

        def llana(pregunta):
            sin_tildes = unicodedata.normalize("NFD", pregunta.lower()).encode("ascii", "ignore").decode()
            return " ".join(re.sub(r"[^a-z0-9 ]", " ", sin_tildes).split())
        del_desarrollo = {llana(usada["pregunta"]) for usada in evaluar.leer_csv(RAIZ / "evaluation" / "preguntas_repaso.csv")}
        nuevas = [llana(pregunta["pregunta"]) for pregunta in bateria if pregunta["grupo"] != "enunciado"]
        self.assertEqual(len(nuevas), len(set(nuevas)))
        self.assertEqual(set(nuevas) & del_desarrollo, set())


if __name__ == "__main__":
    unittest.main()
