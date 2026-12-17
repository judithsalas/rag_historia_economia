"""Pruebas del paso 4 (consulta) que no llaman a ningún modelo de lenguaje.

    python tests/prueba_consulta.py          # desde la raíz del proyecto; con -v las enseña una a una

Donde el sistema llamaría al modelo se pone uno de mentira que devuelve un texto fijo: así se
prueba lo que hace el código con cada respuesta posible, en segundos y sin Ollama. Las preguntas
con el camino que deben seguir se leen de evaluation/preguntas_repaso.csv (prueba «camino»).

Necesitan lo que generan los pasos 1 a 3 (data/processed/observaciones.csv y la base vectorial
de data/vectors/), que no están en el repositorio.
"""

import csv
import re
import subprocess
import sys
import tempfile
import types
import unittest
from decimal import Decimal
from pathlib import Path
from unittest import mock

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ / "src"))

import consulta  # noqa: E402  (se importa después de añadir src/ a la ruta)
import crisis    # noqa: E402
import prompts   # noqa: E402
import series    # noqa: E402
import troceado  # noqa: E402
import palabras  # noqa: E402
from palabras import PorPalabras  # noqa: E402

ABSTENCION = prompts.MENSAJE_SIN_DATOS
PLAN_MARSHALL = "¿Qué fue el Plan Marshall?"       # pregunta con evidencias de sobra para las pruebas de redacción


def leer_csv(ruta):
    with (RAIZ / ruta).open(encoding="utf-8-sig", newline="") as fichero:
        return list(csv.DictReader(fichero))


def responder(pregunta, texto_del_modelo=None, error_del_modelo=None, avisar=None):
    """Respuesta del sistema con un modelo de mentira.

    El modelo devuelve siempre «texto_del_modelo» o lanza «error_del_modelo». Sin ninguno de
    los dos, la prueba falla si el código llega a llamar al modelo.
    """
    def de_mentira(prompt, modelo, traza=None):
        if error_del_modelo:
            raise error_del_modelo
        if texto_del_modelo is None:
            raise AssertionError("no debía llamarse al modelo")
        return texto_del_modelo

    with mock.patch.object(consulta, "pedir", de_mentira):
        return consulta.responder(pregunta, "de-mentira", avisar)


class Caminos(unittest.TestCase):
    """Las reglas que deciden si una pregunta va a las series, a los documentos o a los dos."""

    def test_camino_de_cada_pregunta(self):
        for fila in leer_csv("evaluation/preguntas_repaso.csv"):
            if fila["prueba"] == "camino":
                with self.subTest(fila["pregunta"]):
                    self.assertEqual(consulta.interpretar(fila["pregunta"])["tipo"], fila["esperado"])

    def test_el_tipo_de_pregunta_dice_lo_que_pide_y_no_donde_se_busca(self):
        for pregunta, pide, camino in (
                ("¿Cuántos años tiene Freddie Mercury?", "cuantitativa", "cualitativa"),
                ("¿Cuál fue el salario mínimo de España en 2010?", "cuantitativa", "cualitativa"),
                ("¿Cuántos bancos quebraron en Estados Unidos en 1931?", "cuantitativa", "cualitativa"),
                ("¿Cuánto cayó el PIB de Grecia durante la crisis del euro y por qué?", "mixta", "cualitativa"),
                ("¿Cuál fue la causa de la crisis de 1929?", "cualitativa", "cualitativa"),
                ("¿Qué fue el Plan Marshall?", "cualitativa", "cualitativa"),
                ("¿Cuál fue el paro de España en 2013?", "cuantitativa", "cuantitativa")):
            with self.subTest(pregunta=pregunta):
                lectura = consulta.interpretar(pregunta)
                self.assertEqual((lectura["pide"], lectura["tipo"]), (pide, camino))

    def test_ambitos(self):
        casos = {"¿Cuál es la inflación que se usa en 2020?": [],            # «es» y «usa» no son países
                 "PIB de ES, USA y UK": ["ESP", "USA", "GBR"],
                 "japon, espana y canada": ["ESP", "JPN", "CAN"],            # sin tildes
                 "tras la Segunda Guerra Mundial": [],                       # «mundial» no es el Mundo
                 "la economía mundial": ["WLD"],
                 "¿qué indicador usa China?": ["CHN"]}
        for pregunta, esperado in casos.items():
            with self.subTest(pregunta):
                self.assertEqual(consulta.ambitos_de(pregunta)[0], esperado)

    def test_regiones_y_nombres_aproximados(self):
        casos = {"el PIB de la Unión Europea y de América Latina": (["LCN", "EUU"], {}),
                 "el crecimiento de Europa y Asia": (["ECS", "EAS", "SAS", "EUU"],
                                                    {"Europa": ["ECS", "EUU"], "Asia": ["EAS", "SAS"]}),
                 "el paro en África": (["SSF"], {"África": ["SSF"]}),
                 "la inflación en Asia oriental": (["EAS"], {}),             # nombre de la fuente: no es una aproximación
                 "la crisis en Asia central": (["ECS"], {"Asia central": ["ECS"]}),
                 "la transición en Europa del Este": ([], {}),               # una parte del continente: el agregado no vale
                 "el PIB de la UE": (["EUU"], {}),
                 "que la ue crezca": ([], {})}                               # la sigla, solo en mayúsculas
        for pregunta, (codigos, aproximados) in casos.items():
            with self.subTest(pregunta):
                hallados, _, aproximaciones = consulta.ambitos_de(pregunta)
                self.assertEqual((hallados, aproximaciones), (codigos, aproximados))

    def test_decadas_y_periodos_con_nombre(self):
        casos = {"la inflación de los años setenta": (1970, 1979),
                 "el paro de Estados Unidos en la década de 1930": (1930, 1939),
                 "el PIB de China en los años 80": (1980, 1989),
                 "inflation in the 1970s": (1970, 1979),
                 "el PIB de España durante la pandemia": (2019, 2023),
                 "el PIB de España durante la pandemia, en 2020": None,       # si hay un año, manda el año
                 "el PIB de España en los años 2010 y 2015": None,            # dos años sueltos, no una década
                 "en 30 años 50 países": None}
        for pregunta, esperado in casos.items():
            with self.subTest(pregunta):
                self.assertEqual(consulta.interpretar(pregunta)["rango"], esperado)

    def test_rangos(self):
        self.assertEqual(consulta.interpretar("¿Cuánto creció el PIB de Alemania desde 1990 hasta 2000?")["rango"],
                         (1990, 2000))
        self.assertIsNone(consulta.interpretar("las crisis de 1929 y 2008")["rango"])

    def test_monedas(self):
        self.assertEqual(consulta.monedas_de("el marco y la libra"), ["DEU", "GBR"])
        ambitos = lambda pregunta: consulta.interpretar(pregunta)["ambitos"]
        self.assertEqual(ambitos("¿Qué política económica siguió Franco en 1959?"), [])     # no es el franco
        self.assertEqual(ambitos("¿Cuál fue el tipo de cambio real en 2010?"), [])          # no es el real
        self.assertEqual(ambitos("¿Cuál fue el PIB real de Brasil en 2010?"), ["BRA"])


class Busqueda(unittest.TestCase):
    """Qué candidatos pasan a ser evidencias, con una base de mentira de seis padres."""

    PADRES = {"a": {"titulo": "Crisis", "texto": "Sin fecha.", "seccion": "Introducción"},
              "b": {"titulo": "Crisis", "texto": "Sin fecha.", "seccion": "Causas"},
              "c": {"titulo": "Crisis", "texto": "Sin fecha.", "seccion": "Consecuencias"},
              "d": {"titulo": "Crisis", "texto": "Sin fecha.", "seccion": "Legado"},
              "discurso": {"titulo": "Discurso", "texto": "Sin fecha.", "seccion": "Inaugural Address, March 4th, 1933"},
              "articulo": {"titulo": "New Deal", "texto": "En 1933 cerraron los bancos.", "seccion": "Historia"},
              "otro": {"titulo": "Argentina", "texto": "El corralito cerró los bancos: los bancos no daban dinero.",
                       "seccion": "Corralito"}}
    PARECIDOS = [("a", 0.9), ("b", 0.8), ("c", 0.7), ("d", 0.6), ("discurso", 0.5), ("articulo", 0.4), ("otro", 0.3)]

    def recuperar(self, pregunta, parecidos=PARECIDOS, de=None):
        """Con cuatro por significado, que en una base de siete padres ya es más de la mitad. «de»: padre → su documento."""
        padres = {id_padre: {"id_padre": id_padre, "url": (de or {}).get(id_padre, id_padre), **padre} for id_padre, padre in self.PADRES.items()}
        candidatos = lambda *_: [(id_padre, similitud, {"n_hija": 0}) for id_padre, similitud in parecidos]
        de_uno = lambda _coleccion, _vector, id_padre: dict(parecidos).get(id_padre, 0.2)
        with mock.patch.object(consulta, "recursos", return_value=(None, None, None, padres)), mock.patch.object(consulta, "K", 4), \
             mock.patch.object(consulta, "indice_de_palabras", return_value=(PorPalabras(list(padres.values())), list(padres.values()))), \
             mock.patch.object(consulta.vectores, "vectorizar", return_value=[None]), \
             mock.patch.object(consulta.vectores, "similitud_de", de_uno), \
             mock.patch.object(consulta.vectores, "buscar_padres", side_effect=candidatos):
            return consulta.recuperar(pregunta)

    def por_significado(self, pregunta):
        return [evidencia["padre"]["seccion"] for evidencia in self.recuperar(pregunta) if not evidencia["por_palabras"]]

    def test_sin_anio_pasan_los_mas_parecidos(self):
        self.assertEqual(self.por_significado("¿Qué dijo Roosevelt sobre los bancos?"),
                         ["Introducción", "Causas", "Consecuencias", "Legado"])

    def test_el_anio_adelanta_a_quien_lo_lleva_en_el_texto_o_en_el_titulo_de_seccion(self):
        # Un discurso no dice su fecha en ningún párrafo: la lleva el título de su sección
        self.assertEqual(self.por_significado("¿Qué dijo Roosevelt en 1933 sobre los bancos?"),
                         ["Introducción", "Causas", "Inaugural Address, March 4th, 1933", "Historia"])

    def test_se_suma_la_mejor_por_palabras_con_su_similitud_de_verdad(self):
        evidencias = self.recuperar("¿Qué fue el corralito?")
        self.assertEqual([evidencia["n"] for evidencia in evidencias], [1, 2, 3, 4, 5])
        self.assertEqual([evidencia["por_palabras"] for evidencia in evidencias], [False] * 4 + [True])
        quinta = evidencias[-1]
        # Vale aunque su similitud (0,3) no llegue al mínimo: por eso se busca de otra manera
        self.assertEqual((quinta["padre"]["seccion"], quinta["similitud"], quinta["valida"]), ("Corralito", 0.3, True))

    def test_entre_las_de_palabras_pasa_delante_la_que_menciona_el_anio(self):
        solo_cuatro = self.PARECIDOS[:4]
        quinta = lambda pregunta: self.recuperar(pregunta, solo_cuatro)[-1]["padre"]["id_padre"]
        self.assertEqual(quinta("¿Qué pasó con el corralito y los bancos?"), "otro")
        self.assertEqual(quinta("¿Qué pasó con el corralito y los bancos en 1933?"), "articulo")

    def test_un_documento_no_se_queda_con_todos_los_puestos(self):
        informe = dict.fromkeys("abcd", "informe")
        ids = lambda parecidos: [evidencia["padre"]["id_padre"] for evidencia in self.recuperar("¿Qué dijo Roosevelt?", parecidos, informe)
                                 if not evidencia["por_palabras"]]
        self.assertEqual(ids(self.PARECIDOS), ["a", "b", "c", "discurso"])     # el cuarto del informe deja su sitio
        self.assertEqual(ids(self.PARECIDOS[:4]), ["a", "b", "c", "d"])        # sin otro documento, no se pierde

    def test_una_evidencia_no_se_repite(self):
        ids = [evidencia["padre"]["id_padre"] for evidencia in self.recuperar("Crisis: causas, consecuencias y legado")]
        self.assertEqual(sorted(ids), ["a", "b", "c", "d"])               # las cuatro que comparten palabras ya están

    def sin_parecido(self, pregunta):
        return self.recuperar(pregunta, [(id_padre, similitud / 2) for id_padre, similitud in self.PARECIDOS])

    def test_si_ninguna_llega_al_minimo_no_se_busca_por_palabras(self):
        # Quien decide si hay de qué hablar es el significado. «Bancos» sale en dos de los siete padres: no es un nombre.
        for pregunta in ("¿Qué fue el corralito?", "¿Qué son los bancos?", "Receta de tortilla"):
            evidencias = self.sin_parecido(pregunta)
            self.assertEqual([(evidencia["valida"], evidencia["por_palabras"]) for evidencia in evidencias], [(False, False)] * 4)

    def test_un_nombre_del_que_hablan_los_padres_abre_la_puerta(self):
        with mock.patch.object(palabras, "RARA", 0.2):      # con siete padres, «rara» es estar en uno solo
            evidencias = self.sin_parecido("¿Qué fue el corralito?")
            self.assertEqual([evidencia["padre"]["id_padre"] for evidencia in evidencias], ["otro", "a", "b", "c", "d"])
            self.assertEqual([(evidencia["n"], evidencia["valida"], evidencia["por_palabras"]) for evidencia in evidencias][:2],
                             [(1, True, True), (2, False, False)])
            # Dicha una sola vez («dinero», en el mismo padre) es una mención, no el tema
            self.assertFalse(any(evidencia["valida"] for evidencia in self.sin_parecido("¿Qué es el dinero?")))
            # Todas las palabras de la pregunta y en el mismo padre, no alguna («inaugural» está en el discurso)
            for pregunta in ("¿Qué fue el corralito noruego?", "¿Qué fue el corralito inaugural?"):
                self.assertFalse(any(evidencia["valida"] for evidencia in self.sin_parecido(pregunta)), pregunta)
            # Si ya estaba entre los que no llegan al mínimo, no sale dos veces
            repetido = self.recuperar("¿Qué fue el corralito?", [("otro", 0.5), ("a", 0.4), ("b", 0.3), ("c", 0.2)])
            self.assertEqual([evidencia["padre"]["id_padre"] for evidencia in repetido], ["otro", "a", "b", "c"])

    def test_con_la_base_de_verdad_las_preguntas_cortas_con_un_nombre(self):
        for pregunta, titulo in [("¿Qué fue el corralito?", "Corralito"), ("¿Quién fue George Soros?", "Black Wednesday")]:
            with self.subTest(pregunta):
                validas = [evidencia for evidencia in consulta.recuperar(pregunta) if evidencia["valida"]]
                self.assertIn(titulo, [evidencia["padre"]["titulo"] for evidencia in validas])
                self.assertLessEqual(len(validas), consulta.K)
        for pregunta in ("¿Qué es el fútbol?", "¿Quién fue Picasso?", "¿Qué es la vida?", "Hola",
                         "Receta de tortilla de patatas", "¿Cuál es la capital de Australia?"):
            with self.subTest(pregunta):
                self.assertFalse(any(evidencia["valida"] for evidencia in consulta.recuperar(pregunta)))

    def test_la_de_palabras_va_detras_de_las_que_valen(self):
        # Así las que se pasan al modelo se numeran seguidas y las series siguen detrás
        evidencias = self.recuperar("¿Qué fue el corralito?", [("a", 0.9), ("b", 0.8), ("c", 0.4), ("d", 0.3), ("otro", 0.2)])
        self.assertEqual([evidencia["padre"]["id_padre"] for evidencia in evidencias], ["a", "b", "otro", "c", "d"])
        self.assertEqual([evidencia["n"] for evidencia in evidencias if evidencia["valida"]], [1, 2, 3])

    def test_una_palabra_rara_pesa_mas_que_una_corriente(self):
        indice = PorPalabras([{"titulo": "", "seccion": "", "texto": texto} for texto in
                              ("crisis crisis crisis", "crisis del corralito", "crisis de deuda", "nada")])
        self.assertEqual(indice.mejores("la crisis del Corralitó", 4)[0], 1)    # sin tildes ni mayúsculas
        self.assertEqual(sorted(indice.mejores("la crisis", 4)), [0, 1, 2])     # «nada» no comparte ninguna palabra
        self.assertEqual(indice.mejor_trozo("la crisis del corralito", ["Otra crisis.", "Nada.", "El corralito."]), 2)

    def test_encuentra_lo_que_el_significado_no_ve(self):
        # Con la base de verdad: los dos casos que llevaron a añadirla. El padre del corralito lleva la palabra
        # en el título y en la sección, no en el texto: de él no se mira el fragmento.
        for pregunta, titulo, palabra in [("¿Qué fue el corralito argentino?", "Corralito", ""),
                                          ("¿Cómo ganó dinero George Soros con la libra en 1992?", "Black Wednesday", "Soros")]:
            with self.subTest(pregunta):
                quinta = consulta.recuperar(pregunta)[-1]
                self.assertEqual((quinta["por_palabras"], quinta["padre"]["titulo"]), (True, titulo))
                # El fragmento que se enseña es el que lleva la palabra, no otro cualquiera del mismo padre
                principio, final = troceado.tramo_de_hija(quinta["padre"]["texto"], quinta["n_hija"])
                self.assertIn(palabra, quinta["padre"]["texto"][principio:final])


class Cifras(unittest.TestCase):
    """Los valores salen de observaciones.csv y las cuentas se hacen en Python, sin modelo."""

    @classmethod
    def setUpClass(cls):
        cls.texto = {(fila["indicador_id"], fila["codigo_ambito"], fila["periodo"]): fila["valor"]
                     for fila in leer_csv("data/processed/observaciones.csv")}

    def valor(self, indicador, ambito, periodo):
        return Decimal(self.texto[(indicador, ambito, periodo)])

    def test_el_valor_es_el_del_csv(self):
        casos = [("¿Cuál fue el crecimiento del PIB real de España en 2009?", ("pib_real_crec_bm", "ESP", "2009")),
                 ("¿Cuál era la tasa de paro en España en 2013?", ("desempleo_bm", "ESP", "2013")),
                 ("¿Cuál era el PIB per cápita de Estados Unidos en 1929?", ("pib_pc_maddison", "USA", "1929")),
                 ("¿Cuál fue el paro de EEUU en abril de 2020?", ("desempleo_eeuu_fred", "USA", "2020-04")),
                 ("¿Cuál fue la inflación de Alemania en 1975?", ("inflacion_ipc_bm", "DEU", "1975"))]
        for pregunta, clave in casos:
            with self.subTest(pregunta):
                resultado = responder(pregunta)
                self.assertIsNone(resultado["modelo"])
                self.assertIn("[1] ", resultado["respuesta"])
                self.assertTrue(f"valor de la fuente: {self.texto[clave]}" in resultado["respuesta"]
                                or series.en_texto(self.valor(*clave)) in resultado["respuesta"])

    def test_variacion_entre_dos_anios(self):
        esperada = 100 * (self.valor("pib_real_nivel_bm", "ESP", "2013") / self.valor("pib_real_nivel_bm", "ESP", "2008") - 1)
        respuesta = responder("¿Cuánto cayó el PIB real de España entre 2008 y 2013?")["respuesta"]
        self.assertIn(f"Variación entre 2008 y 2013: {series.en_texto(esperada)} %", respuesta)

    def test_serie_nombrada_tal_cual_sin_palabra_de_pregunta(self):
        respuesta = responder("Paro en Estados Unidos en abril de 2020")["respuesta"]
        self.assertIn("abril de 2020: 14,80", respuesta)
        self.assertFalse(respuesta.startswith("Contexto"))

    def test_los_precios_de_cada_pais_salen_de_la_serie_que_lo_cubre(self):
        # «Precios» nombra dos series: la de Estados Unidos y la del Banco Mundial.
        for pregunta, ambitos in [("¿Cuánto subieron los precios en España en 2022?", ["ESP"]),
                                  ("¿Cuánto subieron los precios en la zona euro en 2022 y por qué?", ["EMU"]),
                                  ("¿Cuánto subió el coste de la vida en Francia en 2022?", ["FRA"]),
                                  ("¿Cuánto subieron los precios en España y en Estados Unidos en 2022?", ["ESP", "USA"])]:
            with self.subTest(pregunta):
                lineas = "\n".join(consulta.cifras(consulta.interpretar(pregunta))[0])
                for ambito in ambitos:
                    self.assertIn(f"{series.en_texto(self.valor('inflacion_ipc_bm', ambito, '2022'))} ", lineas)

    def test_una_inflacion_anterior_a_1960_sale_del_indice_de_precios(self):
        medias = [sum(self.valor("ipc_eeuu_fred", "USA", f"{anio}-{mes:02d}") for mes in range(1, 13)) / 12 for anio in (1919, 1920)]
        respuesta = responder("¿Cuál fue la inflación de Estados Unidos en 1920?")["respuesta"]
        self.assertIn(f"Variación entre 1919 y 1920: {series.en_texto(100 * (medias[1] / medias[0] - 1))} %", respuesta)

    def test_los_precios_de_otra_cosa_no_son_la_inflacion(self):
        for pregunta in ("¿Cuánto subieron los precios de la vivienda en Estados Unidos en 2006?",
                         "¿Cuánto subieron los precios de la energía en la zona euro en 2022?",
                         "¿Cuánto cayeron los precios agrícolas en Estados Unidos en 1931?"):
            with self.subTest(pregunta):
                lectura = consulta.interpretar(pregunta)
                self.assertEqual((lectura["tipo"], lectura["nombradas"]), ("cualitativa", []))
        lectura = consulta.interpretar("¿Cuánto subieron los precios del petróleo en Estados Unidos en 1979?")
        self.assertEqual(lectura["nombradas"], ["petroleo_wti_fred"])
        for pregunta in ("¿Cuánto subieron los precios de España en 2022?", "¿Cuánto subieron los precios de consumo en Italia en 1980?"):
            with self.subTest(pregunta):
                self.assertEqual(consulta.interpretar(pregunta)["indicador"], "inflacion_ipc_bm")

    def test_la_moneda_dice_el_pais(self):
        esperada = 100 * (self.valor("tipo_cambio_oficial_bm", "JPN", "1985") / self.valor("tipo_cambio_oficial_bm", "JPN", "1971") - 1)
        respuesta = responder("¿Cómo evolucionó el tipo de cambio del yen entre 1971 y 1985?")["respuesta"]
        self.assertRegex(respuesta, r"Año +Japón\n")
        self.assertRegex(respuesta, r"\n +1971 +350,68\n")
        self.assertIn(f"Variación entre 1971 y 1985: {series.en_texto(esperada)} %", respuesta)
        self.assertNotIn("Estados Unidos,", respuesta)

    def test_evolucion_anio_a_anio(self):
        respuesta = responder("¿Cómo evolucionó el desempleo en España entre 2008 y 2015?")["respuesta"]
        valores = {anio: self.valor("desempleo_bm", "ESP", str(anio)) for anio in range(2008, 2016)}
        for anio, valor in valores.items():
            with self.subTest(anio):
                self.assertRegex(respuesta, rf"\n +{anio} +{series.en_texto(valor)}\n")
        maximo, minimo = max(valores, key=valores.get), min(valores, key=valores.get)
        self.assertIn(f"Máximo del periodo: {series.en_texto(valores[maximo])} en {maximo}; "
                      f"mínimo: {series.en_texto(valores[minimo])} en {minimo} [1]", respuesta)
        self.assertIn(f"Diferencia entre 2008 y 2015: {series.en_texto(valores[2015] - valores[2008])} puntos", respuesta)

    def test_evolucion_larga_uno_de_cada_cinco_anios(self):
        respuesta = responder("¿Cómo evolucionó el PIB per cápita de Estados Unidos entre 1900 y 2022?")["respuesta"]
        historica = respuesta[respuesta.index("(serie histórica)"):]
        valores = {anio: self.valor("pib_pc_maddison", "USA", str(anio)) for anio in range(1900, 2023)}
        for anio in (1900, 1905, 2020, 2022):                       # el primero, los múltiplos de 5 y el último
            self.assertRegex(historica, rf"\n +{anio} +{series.en_texto(valores[anio])}\n")
        self.assertNotRegex(historica, r"\n +1903 ")
        self.assertIn("uno de cada 5 años", historica)
        minimo = min(valores, key=valores.get)                      # se busca en los 123 años, no en los de la tabla
        self.assertIn(f"mínimo: {series.en_texto(valores[minimo])} en {minimo}", historica)

    def test_evolucion_con_cambio_de_moneda_sin_extremos_ni_variacion(self):
        respuesta = responder("¿Cómo evolucionó el tipo de cambio de la peseta entre 1995 y 2002?")["respuesta"]
        self.assertRegex(respuesta, r"\n +1998 +149,40\n +1999 +0,94\n")
        self.assertNotIn("Máximo del periodo", respuesta)
        self.assertIn("cambia de moneda en 1999", respuesta)

    def test_evolucion_de_una_serie_mensual(self):
        respuesta = responder("¿Cómo evolucionó el paro en Estados Unidos entre 1929 y 1942?")["respuesta"]
        self.assertIn("cada año es la media de sus meses", respuesta)
        self.assertIn("en 1929, 1942 la media es solo de los meses con dato", respuesta)

    def test_pib_real_por_habitante_es_el_pib_per_capita(self):
        pregunta = "¿Cómo evolucionó el PIB real por habitante de España frente al de la zona euro entre 2000 y 2023?"
        self.assertEqual(series.cargar()[0][consulta.interpretar(pregunta)["indicador"]]["concepto"], "pib_per_capita")
        respuesta = responder(pregunta)["respuesta"]
        self.assertRegex(respuesta, r"Año +España +Zona euro\n")
        self.assertRegex(respuesta, rf"\n +2023 +{series.en_texto(self.valor('pib_pc_real_bm', 'ESP', '2023'))} +"
                                    rf"{series.en_texto(self.valor('pib_pc_real_bm', 'EMU', '2023'))}\n")

    def test_cuanto_subio_con_un_anio_en_una_ratio(self):
        esperada = self.valor("desempleo_bm", "ESP", "2008") - self.valor("desempleo_bm", "ESP", "2007")
        respuesta = responder("¿Cuánto subió el paro en España durante la crisis de 2008?")["respuesta"]
        self.assertIn(f"Diferencia entre 2007 y 2008: {series.en_texto(esperada)} puntos", respuesta)

    def test_cuanto_cayo_con_un_anio_en_un_nivel(self):
        esperada = 100 * (self.valor("pib_pc_maddison", "USA", "1930") / self.valor("pib_pc_maddison", "USA", "1929") - 1)
        respuesta = responder("¿Cuánto cayó el PIB per cápita de Estados Unidos en 1930?")["respuesta"]
        self.assertIn(f"Variación entre 1929 y 1930: {series.en_texto(esperada)} %", respuesta)

    def test_a_una_tasa_no_se_le_calcula_el_cambio(self):
        respuesta = responder("¿Cuánto cayó el PIB de España en 2009?")["respuesta"]
        self.assertIn("-3,77", respuesta)
        self.assertNotIn("entre 2008 y 2009", respuesta)

    def test_sin_verbo_de_cambio_solo_se_da_el_nivel(self):
        self.assertNotIn("Diferencia", responder("¿Cuál era la tasa de paro en España en 2013?")["respuesta"])

    def test_agregado_con_su_metodo_y_sus_territorios(self):
        respuesta = responder("¿Cuánto creció el PIB de la Unión Europea en 2021?")["respuesta"]
        self.assertIn(f"Unión Europea, 2021: {series.en_texto(self.valor('pib_real_crec_bm', 'EUU', '2021'))}", respuesta)
        self.assertIn("[1] Unión Europea: agregado que calcula la fuente; cada dato es la media ponderada", respuesta)
        self.assertIn("Unión Europea (EUU): 27 economías, entre ellas Alemania, España, Francia e Italia. Lista completa", respuesta)
        self.assertIn("AUT, BEL, BGR", respuesta)

    def test_la_inflacion_de_una_region_es_una_mediana(self):
        respuesta = responder("¿Cuál fue la inflación de América Latina en los años ochenta?")["respuesta"]
        self.assertRegex(respuesta, rf"\n +1985 +{series.en_texto(self.valor('inflacion_ipc_bm', 'LCN', '1985'))}\n")
        self.assertIn("La pregunta dice «los años ochenta»: se ha leído como el periodo de 1980 a 1989.", respuesta)
        self.assertIn("cada dato es la mediana de sus economías", respuesta)

    def test_europa_y_asia_son_los_agregados_mas_cercanos(self):
        pregunta = ("¿Cómo evolucionó el crecimiento del PIB real mundial entre 2019 y 2023 y cómo se comparó "
                    "con el de Europa y Asia?")
        resultado = responder(pregunta)                 # comparar una serie entre territorios no llama al modelo
        respuesta = resultado["respuesta"]
        self.assertTrue(respuesta.startswith("Cifras ("))
        self.assertRegex(respuesta, r"Año +Europa y Asia central +Asia oriental y el Pacífico +Asia meridional +Unión Europea +Mundo\n")
        valores = [series.en_texto(self.valor("pib_real_crec_bm", codigo, "2020")) for codigo in ("ECS", "EAS", "SAS", "EUU", "WLD")]
        self.assertRegex(respuesta, r"\n +2020 +" + " +".join(valores) + r"\n")
        self.assertIn("La pregunta dice «Europa», que la fuente no publica como agregado: se dan los más cercanos, "
                      "Europa y Asia central y Unión Europea.", respuesta)
        self.assertIn("La pregunta dice «Asia», que la fuente no publica como agregado: se dan los más cercanos, "
                      "Asia oriental y el Pacífico y Asia meridional.", respuesta)
        self.assertIn("Mundo (WLD): las 7 regiones del Banco Mundial (Europa y Asia central; ", respuesta)
        self.assertIn("217 economías.", respuesta)

    def test_una_parte_de_un_continente_no_se_responde_con_el_continente(self):
        resultado = responder("¿Cuánto cayó el PIB de Europa del Este en 2020?", ABSTENCION)
        self.assertEqual(resultado["respuesta"], ABSTENCION)
        self.assertIn("«Europa Este», que no es un país o región de mi catálogo", resultado["motivo"])

    def test_la_pandemia_se_lee_como_un_periodo_y_se_dice(self):
        respuesta = responder("¿Cómo evolucionó el PIB real de España durante la pandemia y la recuperación posterior?")["respuesta"]
        for anio in range(2019, 2024):
            with self.subTest(anio):
                self.assertRegex(respuesta, rf"\n +{anio} +{series.en_texto(self.valor('pib_real_nivel_bm', 'ESP', str(anio)))}\n")
        self.assertIn("La pregunta dice «pandemia»: se ha leído como el periodo de 2019 a 2023 (el año anterior", respuesta)

    def test_una_decada_con_una_serie_nombrada_lleva_texto_y_tabla(self):
        pregunta = "¿Qué relación existió entre las crisis del petróleo y la inflación de los años setenta?"
        respuesta = responder(pregunta, "Los precios del petróleo se multiplicaron [1].")["respuesta"]
        self.assertTrue(respuesta.startswith("Los precios del petróleo se multiplicaron [1].\n\nCifras ("))
        self.assertRegex(respuesta, rf"\n +1974 +{series.en_texto(self.valor('inflacion_ipc_bm', 'USA', '1974'))}\n")

    def test_un_pais_y_el_petroleo_no_llevan_notas_de_agregado(self):
        for pregunta in ("¿Cuál era la tasa de paro en España en 2013?", "¿Cuál fue el precio del petróleo en 1973?"):
            with self.subTest(pregunta):
                respuesta = responder(pregunta)["respuesta"]
                self.assertNotIn("agregado", respuesta)
                self.assertNotIn("economías", respuesta)

    def test_magnitud_lugar_y_fecha(self):
        respuesta = responder("Población de la India en 1950 y en 2000", ABSTENCION)["respuesta"]
        self.assertTrue(respuesta.startswith("Cifras ("))           # sin «Contexto histórico» vacío
        self.assertIn("India, 1950: 359.000,00", respuesta)
        self.assertNotIn("peor de los", respuesta)                  # ni profundidad de una caída que nadie pidió

    def test_sin_dato_en_las_series_no_se_responde_con_cifras(self):
        casos = [("¿Cuál fue la inflación de Portugal en 1975?", "Portugal"),
                 ("¿Cuál fue el crecimiento del PIB de España en 1950?", "Cobertura"),
                 ("¿Cuál era la deuda pública de Japón en 2020?", "Ninguna serie"),
                 ("¿Cuál fue el tipo de cambio en 1980?", "no dice de qué país")]
        for pregunta, pista in casos:
            with self.subTest(pregunta):
                resultado = responder(pregunta, ABSTENCION)
                self.assertEqual(resultado["respuesta"], ABSTENCION)
                self.assertIn(pista, resultado["motivo"])

    def test_sin_dato_en_las_series_responden_los_documentos_y_se_dice(self):
        resultado = responder("¿Cuál fue la inflación de Alemania en 1923?", "La hiperinflación culminó en 1923 [2].")
        self.assertTrue(resultado["respuesta"].startswith(
            "La hiperinflación culminó en 1923 [2].\n\nNota: lo anterior sale de los documentos citados"))
        self.assertIn("de 1960 a 2025", resultado["respuesta"])
        self.assertIn("Referencias:\n[2] ", resultado["respuesta"])
        self.assertFalse(resultado["abstencion"])

    def test_sin_dato_en_las_series_ni_en_los_documentos(self):
        resultado = responder("¿Cuál fue la inflación de Alemania en 1923?", ABSTENCION)
        self.assertEqual(resultado["respuesta"], ABSTENCION)
        self.assertIn("El modelo no encontró", resultado["motivo"])
        self.assertIn("Cobertura", resultado["motivo"])

    def test_mixta_sin_cifras(self):
        resultado = responder("¿Cuánto cayó el PIB de Alemania en 1923 y por qué?", "Contexto [1].")
        self.assertTrue(resultado["respuesta"].startswith("Contexto [1].\n\nNota: "))
        self.assertFalse(resultado["abstencion"])


class CalculosDeCrisis(unittest.TestCase):
    """El bloque de cálculos que acompaña a la explicación de una crisis (crisis.py)."""

    @classmethod
    def setUpClass(cls):
        # Las cuentas se repiten aquí con otro código, leyendo el fichero: las fuentes revisan sus valores
        # y un número escrito a mano dejaría de valer.
        por_anio = {}
        for fila in leer_csv(series.OBSERVACIONES):
            clave = fila["indicador_id"], fila["codigo_ambito"], int(fila["periodo"][:4])
            por_anio.setdefault(clave, []).append(float(fila["valor"]))
        cls.media = {clave: sum(valores) / len(valores) for clave, valores in por_anio.items()}

    @staticmethod
    def de(pregunta, primera=6):
        return consulta.cifras_de_crisis(consulta.interpretar(pregunta), primera)

    @staticmethod
    def con_coma(numero):
        return f"{numero:+,.2f}".replace(",", "·").replace(".", ",").replace("·", ".")

    def test_reconoce_las_crisis_por_su_nombre_y_por_su_anio(self):
        for texto, inicios in [
                ("que diferencias existen entre las crisis de 1929 y 2008?", [1929, 2008]),
                ("por que se produjo la gran depresion?", [1929]),
                ("las crisis del petroleo", [1973, 1979]), ("la crisis del petroleo de 1973", [1973]),
                ("la segunda crisis del petroleo", [1979]),
                ("la decada perdida de america latina", [1982]), ("la crisis de la deuda latinoamericana", [1982]),
                ("la gran recesion", [2008]), ("que provoco la crisis del euro?", [2011]),
                ("consecuencias de la pandemia", [2020]), ("la crisis de 1929 y la pandemia", [1929, 2020]),
                # Un año sin la palabra «crisis», otra crisis u otra década perdida no son ninguna de estas.
                ("por que quebro lehman brothers en 2008?", []), ("la crisis alimentaria mundial de 2008", []),
                ("la crisis asiatica de 1997", []), ("la decada perdida de japon", []), ("la depresion en psicologia", [])]:
            with self.subTest(texto):
                self.assertEqual([una.inicio for una in crisis.nombradas(texto)], inicios)

    def test_las_cuentas_de_1929_y_2008(self):
        texto = "\n".join(self.de("¿Qué diferencias existen entre las crisis de 1929 y 2008?")[0])
        pib = {anio: self.media["pib_real_eeuu_fred", "USA", anio] for anio in range(1929, 2021)}
        for partida, vuelta in ((1929, 1936), (2008, 2010)):
            peor = min(range(partida + 1, partida + 6), key=pib.get)
            self.assertIn(f"Caída de {partida} a {peor}, el peor de los 5 años siguientes: "
                          f"{self.con_coma(100 * (pib[peor] / pib[partida] - 1))} %; volvió al nivel de {partida} en {vuelta}", texto)
            self.assertTrue(all(pib[anio] < pib[partida] for anio in range(peor, vuelta)) and pib[vuelta] >= pib[partida])
        historico = {anio: self.media["desempleo_eeuu_hist_fred", "USA", anio] for anio in range(1929, 1935)}
        self.assertIn("1929 (1,38, media de los 9 meses con dato) a 1933", texto)
        self.assertIn(f"{self.con_coma(max(historico.values()) - historico[1929])} puntos", texto)
        ipc = [self.media["ipc_eeuu_fred", "USA", anio] for anio in (1929, 1933)]
        self.assertIn(f"Variación entre 1929 y 1933: {self.con_coma(100 * (ipc[1] / ipc[0] - 1))} %", texto)

    def test_las_crisis_que_se_comparan_se_miden_con_la_misma_serie(self):
        lineas, _, referencias = self.de("¿Qué diferencias existen entre las crisis de 1929 y 2008 en España?")
        self.assertEqual([linea.split(" (")[0] for linea in lineas if "Caída" in linea], ["- PIB per cápita real"] * 2)
        self.assertEqual(len({linea.split("[")[1][0] for linea in lineas if "Caída" in linea}), 1)
        self.assertIn("serie gdppc", referencias[0])
        # Sola, la de 2008 se mide con el PIB total, que no llega a 1929.
        self.assertTrue(self.de("¿Por qué fue tan grave la crisis de 2008 en España?")[0][1].startswith("- PIB real (US$"))

    def test_el_paro_se_cuenta_desde_su_anio_mas_bajo(self):
        paro = {anio: self.media["desempleo_bm", "ESP", anio] for anio in range(2007, 2013)}
        self.assertLess(paro[2007], paro[2008])
        self.assertIn(f"{self.con_coma(paro[2012] - paro[2007])} puntos", "\n".join(self.de("¿Por qué fue tan grave la crisis de 2008 en España?")[0]))

    def test_cada_linea_cita_una_serie_que_esta_en_las_referencias(self):
        for pregunta in ("¿Qué provocó la crisis del euro?", "¿Qué diferencias existen entre las crisis de 1929 y 2008?"):
            lineas, _, referencias = self.de(pregunta, 4)
            citadas = {numero for linea in lineas if linea.startswith("- ") for numero in re.findall(r"\[(\d+)\]", linea)}
            self.assertTrue(all(re.search(r"\[\d+\]", linea) for linea in lineas if linea.startswith("- ")))
            self.assertEqual(sorted(citadas), [str(4 + i) for i in range(len(referencias))])

    def test_si_el_pib_no_cae_se_dice_y_no_se_inventa_una_recuperacion(self):
        texto = "\n".join(self.de("¿Cómo afectó la crisis del petróleo de 1973 a España?")[0])
        self.assertIn("No bajó del nivel de 1973 en ninguno de los 5 años siguientes", texto)
        self.assertNotIn("volvió", texto)
        self.assertIn("Variación acumulada entre 1973 y 1978", texto)

    def test_si_el_pib_no_se_ha_recuperado_se_dice(self):
        # Maddison acaba en 2022 y España seguía por debajo de 2019.
        with mock.patch.object(crisis, "PIB", ("pib_per_capita",)), \
             mock.patch.dict(series.cargar()[0], {"pib_pc_real_bm": {**series.cargar()[0]["pib_pc_real_bm"], "concepto": "otro"}}):
            texto = "\n".join(self.de("¿Cómo afectó la pandemia a la economía de España?")[0])
        self.assertIn("en 2022, último año con dato, seguía por debajo del nivel de 2019", texto)

    def test_donde_mirar(self):
        for pregunta, encabezados in [
                ("¿Qué consecuencias económicas tuvo la pandemia?", ["Pandemia de COVID-19, Mundo:"]),
                ("¿En qué se parecen la crisis de 1929 y la pandemia?", ["Gran Depresión, Estados Unidos:", "Pandemia de COVID-19, Estados Unidos:"]),
                ("¿Cómo afectó la Gran Depresión a España y a Alemania?", ["Gran Depresión, España:", "Gran Depresión, Alemania:"])]:
            with self.subTest(pregunta):
                self.assertEqual([linea for linea in self.de(pregunta)[0] if linea.endswith(":")], encabezados)
        # Un lugar sin series no se sustituye por Estados Unidos.
        self.assertEqual(self.de("¿Cómo vivió Grecia la crisis del euro?"), ([], [], []))

    def test_el_bloque_va_debajo_de_la_explicacion_y_sigue_su_numeracion(self):
        resultado = responder("¿Por qué se produjo la Gran Depresión?", "La Gran Depresión empezó en Estados Unidos [1].")
        texto, _, resto = resultado["respuesta"].partition("Cifras (leídas")
        self.assertIn("La Gran Depresión empezó en Estados Unidos [1].", texto)
        primera = sum(evidencia["valida"] for evidencia in resultado["evidencias"]) + 1
        self.assertIn(f"años después [{primera}]. Cálculo:", resto)
        self.assertIn(f"\n[{primera}] Federal Reserve", resto)

    def test_el_modelo_sabe_que_hay_calculos_pero_no_los_ve(self):
        def prompt_de(pregunta):
            prompts_vistos = []
            with mock.patch.object(consulta, "pedir", lambda prompt, modelo, traza=None: prompts_vistos.append(prompt) or ABSTENCION):
                consulta.responder(pregunta, "de-mentira")
            return prompts_vistos[0]
        prompt = prompt_de("¿Por qué se produjo la Gran Depresión?")
        self.assertIn(prompts.NOTA_DE_CRISIS, prompt)
        for cuenta in ("Caída de 1929", "-26,", "+22,", "GDPCA"):
            self.assertNotIn(cuenta, prompt)
        self.assertNotIn(prompts.NOTA_DE_CRISIS, prompt_de(PLAN_MARSHALL))
        self.assertNotIn(prompts.NOTA_DE_CRISIS, prompt_de("¿Cómo vivió Grecia la crisis del euro?"))

    def test_si_los_documentos_no_responden_no_hay_bloque(self):
        resultado = responder("¿Por qué se produjo la Gran Depresión?", prompts.MENSAJE_SIN_DATOS)
        self.assertEqual(resultado["respuesta"], prompts.MENSAJE_SIN_DATOS)

    def test_sin_crisis_la_respuesta_no_cambia(self):
        self.assertNotIn("Cifras (", responder(PLAN_MARSHALL, "El Plan Marshall fue un programa de ayuda [1].")["respuesta"])


class Magnitudes(unittest.TestCase):
    """Qué serie se entiende cuando la pregunta la nombra de otra manera, o nombra dos."""

    def lee(self, pregunta):
        lectura = consulta.interpretar(pregunta)
        concepto = series.cargar()[0][lectura["indicador"]]["concepto"] if lectura["nombradas"] else None
        return lectura["tipo"], concepto, lectura["otro_concepto"]

    def test_nombres_largos_del_pib(self):
        for pregunta, concepto in [("¿Cuál fue el Producto Interior Bruto por habitante de Francia en 1990?", "pib_per_capita"),
                                   ("¿Cuál fue el producto interno bruto por persona de Italia en 1990?", "pib_per_capita"),
                                   ("¿Cómo evolucionó el PIB real de Francia entre 2000 y 2010?", "pib_real_nivel"),
                                   ("¿Cómo evolucionó el crecimiento del PIB real de Francia entre 2000 y 2010?", "pib_real_crecimiento")]:
            with self.subTest(pregunta):
                self.assertEqual(self.lee(pregunta), ("cuantitativa", concepto, None))

    def test_el_pib_como_base_de_un_porcentaje_no_es_la_magnitud(self):
        self.assertEqual(self.lee("¿Qué porcentaje del PIB de Francia representaba la agricultura en 1990?")[1], None)
        self.assertEqual(self.lee("¿Qué porcentaje del PIB era la deuda pública de España en 2010?")[1:], ("deuda_publica", None))
        self.assertEqual(self.lee("¿Cuánto pesaba el comercio exterior en el PIB de Francia en 2000?")[1:], ("apertura_comercial", None))

    def test_que_causo_pide_una_explicacion(self):
        self.assertEqual(self.lee("¿Qué causó la inflación en Francia en 1974 y cuánto subió?")[0], "mixta")

    def test_dos_magnitudes_salen_las_dos(self):
        pregunta = "¿Cómo evolucionaron el paro y la inflación en España entre 2008 y 2013?"
        self.assertEqual(set(self.lee(pregunta)[1:]), {"desempleo", "inflacion"})
        respuesta = responder(pregunta, ABSTENCION)["respuesta"]
        self.assertIn("Tasa de paro (% de la población activa) [", respuesta)
        self.assertIn("Inflación (IPC) (% anual) [", respuesta)
        self.assertIn("\n[1] ", respuesta)
        self.assertIn("\n[2] ", respuesta)
        self.assertEqual(respuesta.count("Notas y limitaciones:"), 1)


class SoloLaFrase(unittest.TestCase):
    """Si las evidencias no traen la respuesta, la frase del enunciado y nada más."""

    def test_una_respuesta_que_se_abre_diciendo_que_falta_es_una_abstencion(self):
        for principio in (f"{ABSTENCION[:-1]} sobre quién lo propuso.",
                          "Las evidencias no recogen la tasa de paro de Dinamarca en 2015, así que no puedo darla.",
                          "Los fragmentos del discurso del 3 de diciembre no tratan el arancel.",
                          "En las evidencias no se menciona ese dato.", "Ninguna de las evidencias indica su coste."):
            with self.subTest(principio):
                resultado = responder(PLAN_MARSHALL, f"{principio} Sí recogen otra cosa parecida [1].")
                self.assertEqual((resultado["respuesta"], resultado["abstencion"]), (ABSTENCION, True))

    def test_lo_que_si_contesta_se_queda(self):
        for texto in ("El plan fue una ayuda [1]. Las evidencias no recogen cuánto costó.",          # dice al final lo que falta
                      "Las evidencias apenas tratan el coste. El plan fue una ayuda [1].",
                      "Las evidencias no recogen que Alemania abandonara el euro. Es uno de sus miembros [1].",   # niega la premisa
                      "El texto de la ley no mencionaba el oro [1]."):
            with self.subTest(texto):
                self.assertFalse(responder(PLAN_MARSHALL, texto)["abstencion"])

    def test_la_frase_suelta_no_se_queda_en_mitad_de_una_respuesta(self):
        texto = responder(PLAN_MARSHALL, f"El plan fue una ayuda [1].\n\n{ABSTENCION}")["respuesta"]
        self.assertNotIn(ABSTENCION, texto)
        self.assertNotIn("ha quitado", texto)

    def test_no_dice_que_falta_la_cifra_que_va_debajo(self):
        pregunta = "¿Qué ocurrió en la crisis rusa de 1998 y cuánto cayó el PIB de Rusia ese año?"
        falta = "Las evidencias no mencionan cuánto cayó el PIB de Rusia."
        respuesta = responder(pregunta, f"La crisis fue grave [1]. {falta}")["respuesta"]
        self.assertNotIn(falta, respuesta)
        self.assertIn("La crisis fue grave [1].", respuesta)
        self.assertIn("1998: -5,30", respuesta)
        # Lo que falta de otra cosa sí se dice
        otra = "Las evidencias no mencionan cuánto subió el paro."
        self.assertIn(otra, responder(pregunta, f"La crisis fue grave [1]. {otra}")["respuesta"])

    def test_la_frase_que_remite_a_una_quitada_se_va_con_ella(self):
        mala = "Un informe de 2999 lo explica [1]."
        for coja in ("Según ese texto, los países ganaron [1].", "Por ello cambió todo [1]."):
            with self.subTest(coja):
                texto = responder(PLAN_MARSHALL, f"El plan fue una ayuda [1]. {mala} {coja} Hubo más países [2].")["respuesta"]
                self.assertNotIn(coja, texto)
                self.assertIn("El plan fue una ayuda [1]. Hubo más países [2].", texto)
                self.assertIn("ha quitado de esta respuesta una frase", texto)
        # Si lo que señala está en la pregunta, se entiende sola
        self.assertIn("Este plan ayudó [1].", responder(PLAN_MARSHALL, f"{mala} Este plan ayudó [1].")["respuesta"])


class Redaccion(unittest.TestCase):
    """Lo que el código hace con lo que el modelo devuelve."""

    def test_las_referencias_las_escribe_el_codigo(self):
        respuesta = responder(PLAN_MARSHALL, "El plan fue un programa de ayuda [1][3].\n\n"
                                             "Referencias:\n[1] Algo — http://inventado")["respuesta"]
        self.assertNotIn("inventado", respuesta)
        self.assertIn("Referencias:\n[1] ", respuesta)
        self.assertEqual(respuesta.count("\n["), 2)                 # solo las dos evidencias citadas

    def test_la_frase_es_la_del_enunciado(self):
        self.assertEqual(ABSTENCION, "No dispongo de evidencia suficiente para responder.")

    def test_abstencion_del_modelo(self):
        sin_punto = ABSTENCION.rstrip(".")
        for texto in (ABSTENCION, sin_punto, f"«{sin_punto}»", f'"{ABSTENCION}"',
                      f"{sin_punto} sobre quién propuso el plan [2].",                  # una cita no la convierte en respuesta
                      f"{ABSTENCION} Las evidencias tratan de otro asunto."):
            with self.subTest(texto):
                resultado = responder(PLAN_MARSHALL, texto)
                self.assertEqual(resultado["respuesta"], ABSTENCION)
                self.assertIn("El modelo no encontró", resultado["motivo"])

    def test_una_parte_citada_es_una_respuesta_parcial_si_va_delante(self):
        sin_punto = ABSTENCION.rstrip(".")
        texto = f"El plan fue un programa de ayuda [1]. {sin_punto} sobre quién lo propuso."
        resultado = responder(PLAN_MARSHALL, texto)
        self.assertFalse(resultado["abstencion"])
        self.assertTrue(resultado["respuesta"].startswith(texto))
        self.assertIn("Referencias:\n[1] ", resultado["respuesta"])

    def test_respuesta_sin_ninguna_cita(self):
        self.assertEqual(responder(PLAN_MARSHALL, "Un párrafo sin ninguna cita.")["respuesta"], ABSTENCION)

    def test_bajo_el_umbral_no_se_llama_al_modelo(self):
        resultado = responder("Receta de tortilla de patatas")
        self.assertEqual(resultado["respuesta"], ABSTENCION)
        self.assertIsNone(resultado["modelo"])

    def test_respuesta_cortada(self):
        resultado = responder(PLAN_MARSHALL, error_del_modelo=consulta.clio.RespuestaInvalida("respuesta cortada (length)"))
        self.assertTrue(resultado["abstencion"])
        self.assertIn("no válida", resultado["avisos"][0])

    def test_mixta_texto_cifras_y_referencias_numeradas_detras(self):
        resultado = responder("Compara la crisis de 1929 y la de 2008", "Contexto [1].")
        self.assertTrue(resultado["respuesta"].startswith("Contexto [1].\n\nCifras ("))
        self.assertIn("-32,67 %", resultado["respuesta"])
        self.assertIn("[6] ", resultado["respuesta"])               # las series, detrás de las 5 evidencias
        self.assertNotIn("[5] ", resultado["respuesta"])
        self.assertGreaterEqual(len({evidencia["padre"]["titulo"] for evidencia in resultado["evidencias"]}), 2)

    def test_mixta_sin_texto_las_cifras_responden(self):
        resultado = responder("Compara 1929 y 2008", ABSTENCION)
        self.assertTrue(resultado["respuesta"].startswith("Contexto histórico: " + ABSTENCION))
        self.assertFalse(resultado["abstencion"])

    def test_lo_quitado_no_sale_y_la_respuesta_lo_dice(self):
        resultado = responder(PLAN_MARSHALL, "El plan fue un programa de ayuda [1]. Fue el mayor éxito de la historia.")
        self.assertIn("Nota: el sistema ha quitado de esta respuesta una frase que no se podía comprobar",
                      resultado["respuesta"])
        self.assertNotIn("mayor éxito", resultado["respuesta"])
        self.assertIn("Referencias:\n[1] ", resultado["respuesta"])
        self.assertTrue(resultado["avisos"][0].startswith("quitado (sin cita)"))
        self.assertFalse(resultado["abstencion"])

    def test_nota_en_plural(self):
        respuesta = responder(PLAN_MARSHALL, "El plan fue un programa de ayuda [1].\n- Fue muy popular.\n- Tuvo un éxito rotundo.")["respuesta"]
        self.assertIn("2 frases que no se podían comprobar", respuesta)

    def test_una_frase_de_enlace_sin_cita_no_lleva_nota(self):
        texto = "El Plan Marshall tuvo varias características.\n\nEl plan fue un programa de ayuda [1]."
        resultado = responder(PLAN_MARSHALL, texto)
        self.assertTrue(resultado["respuesta"].startswith(texto + "\n\nReferencias:"))
        self.assertEqual(resultado["avisos"], [])

    def test_sin_nada_quitado_no_hay_nota(self):
        resultado = responder(PLAN_MARSHALL, "El plan fue un programa de ayuda [1].")
        self.assertNotIn("Nota: el sistema", resultado["respuesta"])
        self.assertEqual(resultado["avisos"], [])

    def test_solo_se_listan_las_referencias_que_quedan_citadas(self):
        respuesta = responder(PLAN_MARSHALL, "El plan fue un programa de ayuda [1]. Otro dato [9].")["respuesta"]
        self.assertEqual(respuesta.count("\n["), 1)
        self.assertNotIn("[9]", respuesta)

    def test_todo_quitado_es_una_abstencion_con_su_motivo(self):
        resultado = responder(PLAN_MARSHALL, "El plan fue un programa de ayuda [9].")
        self.assertEqual(resultado["respuesta"], ABSTENCION)
        self.assertTrue(resultado["abstencion"])
        self.assertIn("ninguna de sus frases", resultado["motivo"])
        self.assertIn("descartada", resultado["avisos"][-1])


DE_LA_API = "claude-de-prueba"                # identificadores inventados: los de verdad están en .env
SIN_MODO_RAPIDO = "claude-sin-modo-rapido"    # y aquí no hacen falta


class ModeloDeLaAPI(unittest.TestCase):
    """Lo que se le pide a un modelo de la API de Claude, con un cliente de mentira: no se gasta nada."""

    def pedir(self, modelo, fallos=(), traza=None):
        pedidos, fallos = [], list(fallos)

        def crear(**pedido):
            pedidos.append(pedido)
            if fallos:
                raise fallos.pop(0)
            return types.SimpleNamespace(stop_reason="end_turn", content=[types.SimpleNamespace(type="text", text="Hecho [1].")],
                                         usage=types.SimpleNamespace(input_tokens=10, output_tokens=5))

        cliente = types.SimpleNamespace(messages=types.SimpleNamespace(create=crear))
        with mock.patch.object(consulta.clio, "cliente_claude", lambda: cliente), \
                mock.patch.object(consulta, "CON_MODO_RAPIDO", (DE_LA_API,)):
            return consulta.pedir("un prompt", modelo, traza), pedidos

    def error(self, codigo):
        fallo = RuntimeError("límite")
        fallo.status_code = codigo
        return fallo

    def test_poco_razonamiento_y_modo_rapido_sin_temperatura(self):
        texto, pedidos = self.pedir(DE_LA_API)
        self.assertEqual(texto, "Hecho [1].")
        self.assertEqual(pedidos[0]["output_config"], {"effort": consulta.ESFUERZO})
        self.assertEqual(pedidos[0]["speed"], "fast")
        self.assertNotIn("temperature", pedidos[0])       # estos modelos no dejan fijarla

    def test_un_modelo_sin_modo_rapido_no_lo_pide(self):
        _, pedidos = self.pedir(SIN_MODO_RAPIDO)
        self.assertNotIn("speed", pedidos[0])

    def test_si_el_modo_rapido_llega_a_su_limite_se_pide_a_velocidad_normal(self):
        texto, pedidos = self.pedir(DE_LA_API, fallos=[self.error(429)])
        self.assertEqual(texto, "Hecho [1].")
        self.assertEqual(["speed" in pedido for pedido in pedidos], [True, False])

    def test_otro_error_no_se_repite(self):
        with self.assertRaises(RuntimeError):
            self.pedir(DE_LA_API, fallos=[self.error(500)])

    def test_la_evaluacion_compara_el_modelo_de_la_aplicacion_y_uno_local(self):
        self.assertEqual(consulta.MODELOS[0], consulta.MODELO)
        self.assertTrue(any(not consulta.clio.es_de_claude(modelo) for modelo in consulta.MODELOS))

    def test_el_identificador_del_modelo_se_lee_de_env(self):
        with tempfile.TemporaryDirectory() as carpeta, mock.patch.object(consulta.clio, "RAIZ", Path(carpeta)):
            self.assertEqual(consulta.clio.de_env("MODELO_API_CLAUDE"), "")         # sin fichero .env
            Path(carpeta, ".env").write_text(f"MODELO_API_CLAUDE={DE_LA_API}\nVACIA=\n", encoding="utf-8")
            self.assertEqual(consulta.clio.de_env("MODELO_API_CLAUDE"), DE_LA_API)
            self.assertEqual((consulta.clio.de_env("VACIA"), consulta.clio.de_env("NO_ESTA")), ("", ""))

    def test_fuera_de_este_ordenador_un_modelo_de_la_api_no_sale_con_su_identificador(self):
        with mock.patch.object(consulta.clio, "DE_LA_API", {"mayor": DE_LA_API, "intermedio": "", "menor": ""}):
            self.assertEqual(consulta.clio.etiqueta(DE_LA_API), "api-claude-mayor")
            self.assertEqual(consulta.clio.etiqueta(SIN_MODO_RAPIDO), "api-claude-otro")     # .env no lo nombra
        self.assertEqual(consulta.clio.nombre_de(DE_LA_API), "API de Claude")
        for local in ("gemma4:12b", "llama3.2:3b"):
            self.assertEqual((consulta.clio.etiqueta(local), consulta.clio.nombre_de(local)), (local, local))

    def test_lo_que_va_al_repositorio_no_nombra_los_modelos_de_la_api(self):
        """Ni el identificador que .env da a cada modelo ni el nombre que se deduce de él están en lo que git subiría."""
        identificadores = [modelo for modelo in consulta.clio.DE_LA_API.values() if consulta.clio.es_de_claude(modelo)]
        listado = subprocess.run(["git", "ls-files", "-co", "--exclude-standard", "-z"], cwd=RAIZ, capture_output=True, text=True)
        if not identificadores or listado.returncode:
            self.skipTest("sin identificadores en .env o sin git: no hay nada que buscar")
        formas = set()
        for modelo in identificadores:
            letras = [parte for parte in modelo.split("-") if not parte.isdigit()]
            cifras = [parte for parte in modelo.split("-") if parte.isdigit()]
            # de «marca-familia-5-5»: el identificador, «marca familia» y «familia 5.5»
            formas |= {modelo, " ".join(letras), f"{letras[-1]} {'.'.join(cifras)}"}
        for ruta in filter(None, listado.stdout.split("\0")):
            if (RAIZ / ruta).is_file():
                texto = (RAIZ / ruta).read_bytes().decode("utf-8", errors="ignore").lower()
                for forma in formas:
                    self.assertNotIn(forma.lower(), texto, ruta)

    def test_la_traza_apunta_el_consumo_y_si_se_sirvio_en_modo_rapido(self):
        traza = {}
        self.pedir(DE_LA_API, traza=traza)
        self.assertEqual(traza, {"tokens_prompt": 10, "tokens_salida": 5, "rapido": True})

    def test_la_traza_no_dice_modo_rapido_si_se_sirvio_a_velocidad_normal(self):
        tras_el_limite, sin_modo_rapido = {}, {}
        self.pedir(DE_LA_API, fallos=[self.error(429)], traza=tras_el_limite)
        self.pedir(SIN_MODO_RAPIDO, traza=sin_modo_rapido)
        self.assertEqual((tras_el_limite["rapido"], sin_modo_rapido["rapido"]), (False, False))


class Llamada(unittest.TestCase):
    """Lo que se envía al modelo y lo que devuelve quedan en el resultado: de ahí lo lee el registro de consultas."""

    def test_queda_el_prompt_exacto_y_lo_que_el_modelo_devolvio(self):
        crudo = "El Plan Marshall fue un programa de ayuda a Europa [1]. Y esta frase no lleva cita."
        resultado = responder(PLAN_MARSHALL, crudo)
        llamada = resultado["llamada"]
        self.assertEqual((llamada["modelo"], llamada["crudo"]), ("de-mentira", crudo))   # crudo: antes de quitar nada
        self.assertNotIn("no lleva cita", resultado["respuesta"])
        self.assertIn(PLAN_MARSHALL, llamada["prompt"])
        self.assertIn(ABSTENCION, llamada["prompt"])
        for evidencia in resultado["evidencias"]:
            # Al modelo va el texto original de cada evidencia que pasa el mínimo, entero.
            self.assertIn(f"[{evidencia['n']}] ", llamada["prompt"])
            self.assertIn(evidencia["padre"]["texto"], llamada["prompt"])
        self.assertGreaterEqual(llamada["segundos"], 0)

    def test_sin_llamada_no_hay_nada_enviado(self):
        self.assertIsNone(responder("¿Cuál fue el paro de España en 2013?")["llamada"])     # cifras
        self.assertIsNone(responder("Receta de tortilla de patatas")["llamada"])            # no llega al mínimo

    def test_de_una_respuesta_que_no_vale_queda_lo_que_se_envio(self):
        resultado = responder(PLAN_MARSHALL, error_del_modelo=consulta.clio.RespuestaInvalida("respuesta cortada"))
        self.assertTrue(resultado["abstencion"])
        self.assertIn(PLAN_MARSHALL, resultado["llamada"]["prompt"])
        self.assertNotIn("crudo", resultado["llamada"])


class Etapas(unittest.TestCase):
    """Los avisos que da el sistema mientras responde: son lo que la página enseña durante la espera."""

    def etapas_de(self, pregunta, texto_del_modelo=None):
        avisos = []
        resultado = responder(pregunta, texto_del_modelo, avisar=lambda etapa, **datos: avisos.append((etapa, datos)))
        return [etapa for etapa, _ in avisos], dict(avisos), resultado

    def test_una_cifra_no_busca_ni_redacta(self):
        etapas, datos, _ = self.etapas_de("¿Cuál fue el paro de España en 2013?")
        self.assertEqual(etapas, ["lectura", "cifras"])
        self.assertEqual(datos["lectura"], {"tipo": "cuantitativa"})
        self.assertTrue(datos["cifras"]["con_dato"])

    def test_una_explicacion_avisa_de_cada_etapa_en_su_orden(self):
        etapas, datos, _ = self.etapas_de(PLAN_MARSHALL, "El Plan Marshall fue un programa de ayuda de Estados Unidos a Europa [1].")
        self.assertEqual(etapas, ["lectura", "buscando", "evidencias", "redactando", "comprobada"])
        self.assertGreaterEqual(datos["evidencias"]["validas"], 1)
        self.assertEqual(datos["redactando"]["modelo"], "de-mentira")
        self.assertEqual(datos["comprobada"], {"responde": True, "quitadas": 0})

    def test_sin_evidencias_no_se_avisa_de_redaccion(self):
        etapas, datos, resultado = self.etapas_de("Receta de tortilla de patatas")
        self.assertEqual(etapas, ["lectura", "buscando", "evidencias"])
        self.assertEqual(datos["evidencias"]["validas"], 0)
        self.assertTrue(resultado["abstencion"])

    def test_avisar_no_cambia_la_respuesta(self):
        texto = "El Plan Marshall fue un programa de ayuda de Estados Unidos a Europa [1]."
        con, sin = responder(PLAN_MARSHALL, texto, avisar=lambda etapa, **datos: None), responder(PLAN_MARSHALL, texto)
        self.assertEqual(con["respuesta"], sin["respuesta"])


class Comprobar(unittest.TestCase):
    """consulta.comprobar: lo que no se puede comprobar no se entrega."""

    EVIDENCIAS = [
        {"n": 1, "padre": {"pageid": 1, "titulo": "Plan Marshall", "seccion": "Historia",
                           "texto": "El Congreso aprobó 12 400 millones de dólares en 1948. El plan duró cuatro años."}},
        {"n": 2, "padre": {"pageid": 2, "titulo": "New Deal", "seccion": "Cien Días",
                           "texto": "Los Cien Días fueron del 9 de marzo al 16 de junio de 1933."}}]
    BUENA = "El plan duró cuatro años [1]."

    def comprobar(self, texto):
        return consulta.comprobar(texto, self.EVIDENCIAS, PLAN_MARSHALL)

    def motivos(self, texto):
        return [motivo.split(":")[0] for motivo, _ in self.comprobar(texto)[1]]

    def test_respuesta_bien_citada_sale_igual(self):
        texto = "El Congreso aprobó 12.400 millones en 1948 [1]. " + self.BUENA       # «12.400» es «12 400»
        self.assertEqual(self.comprobar(texto), (texto, []))

    def test_todo_un_parrafo_con_la_cita_al_final(self):
        self.assertEqual(self.motivos("El Congreso aprobó fondos. " + self.BUENA), [])

    def test_dos_evidencias_al_final_de_la_frase(self):
        self.assertEqual(self.motivos("Hubo 12 400 millones y todo acabó el 16 de junio [1][2]."), [])

    def test_signos_sueltos_tras_la_cita_no_son_una_frase(self):
        self.assertEqual(self.motivos("El plan (que duró cuatro años [1])."), [])

    def test_frase_sin_cita_detras_de_la_ultima_cita(self):
        self.assertEqual(self.comprobar(self.BUENA + " Fue un éxito rotundo."),
                         (self.BUENA, [("sin cita", "Fue un éxito rotundo.")]))

    def test_frase_de_enlace_detras_de_la_ultima_cita_se_queda(self):
        texto = "El Congreso aprobó fondos en 1948 [1]. " + self.BUENA + " Estas fueron sus características principales."
        self.assertEqual(self.comprobar(texto), (texto, []))

    def test_parrafo_de_enlace_sin_cita_se_queda(self):
        texto = "El Plan Marshall tuvo varias características.\n\n" + self.BUENA
        self.assertEqual(self.comprobar(texto), (texto, []))

    def test_frase_que_repite_lo_ya_citado_se_queda(self):
        texto = "El Congreso aprobó fondos [1]. " + self.BUENA + " En resumen, el Congreso aprobó el plan."
        self.assertEqual(self.comprobar(texto), (texto, []))

    def test_frase_sin_cita_con_una_cifra_se_quita(self):
        self.assertEqual(self.comprobar(self.BUENA + " El plan duró hasta 1951."),
                         (self.BUENA, [("sin cita", "El plan duró hasta 1951.")]))

    def test_frase_sin_cita_con_un_nombre_nuevo_se_quita(self):
        self.assertEqual(self.comprobar(self.BUENA + " Además, el plan fue de la ONU."),
                         (self.BUENA, [("sin cita", "Además, el plan fue de la ONU.")]))

    def test_la_cola_se_mira_frase_a_frase(self):
        texto, quitado = self.comprobar(self.BUENA + " Estas fueron sus características. Fue un éxito rotundo.")
        self.assertEqual(texto, self.BUENA + " Estas fueron sus características.")
        self.assertEqual(quitado, [("sin cita", "Fue un éxito rotundo.")])

    def test_la_frase_de_lo_que_falta_no_ampara_a_la_siguiente(self):
        texto, quitado = self.comprobar(self.BUENA + " Las evidencias no mencionan quién lo propuso. Fue un éxito rotundo.")
        self.assertEqual(texto, self.BUENA + " Las evidencias no mencionan quién lo propuso.")
        self.assertEqual(quitado, [("sin cita", "Fue un éxito rotundo.")])

    def test_las_advertencias_sobre_las_evidencias_se_quedan(self):
        for advertencia in ("Las evidencias, en cambio, no ofrecen cifras sobre su coste en Alemania.",
                            "En las evidencias tampoco aparecen los países que lo rechazaron.",
                            "Ninguna de las evidencias da un coste total.",
                            "Como estas partidas no se suman en las evidencias, no puedo dar un coste global.",
                            "Esta fuente lo presenta como una secuencia temporal y no afirma que fuera la causa.",
                            "Conviene precisar que las evidencias describen esa emisión, pero no afirman que fuera la causa.",
                            "Las evidencias no dan el reparto. Solo recogen una parte del total.",
                            "Esa fecha no encaja con 1948, así que conviene tomarla con cautela.",
                            "Se trata de una valoración del texto, no de un dato."):
            with self.subTest(advertencia):
                self.assertEqual(self.comprobar(f"{self.BUENA} {advertencia}"), (f"{self.BUENA} {advertencia}", []))

    def test_una_advertencia_no_sirve_para_contar_un_hecho(self):
        for frase in ("Las evidencias muestran una quiebra bancaria provocada por especuladores y no mencionan más.",
                      "Las evidencias hablan de Stalin y no dicen nada más.",               # nombre que nadie ha citado
                      "Las evidencias, Stalin incluido, no ofrecen más.",
                      "Solo recogen que Stalin lo rechazó.",
                      "Las evidencias solo indican que los bancos franceses quebraron por especulación.",
                      "Según las evidencias, el plan no ofrece ayudas.",
                      "Las fuentes de energía no permiten crecer.",
                      "Las evidencias no mencionan los 13.000 millones finales.",           # cifra que no está en ellas
                      "El plan fracasó, así que conviene tomarlo con cautela.",
                      "El Gobierno actuó con cautela.",
                      "No permiten el comercio."):                                          # sin nada antes: ¿quiénes?
            with self.subTest(frase):
                self.assertEqual(self.comprobar(f"{self.BUENA} {frase}"), (self.BUENA, [("sin cita", frase)]))

    def test_a_la_advertencia_se_le_corta_la_afirmacion_que_lleva_pegada(self):
        self.assertEqual(self.comprobar(self.BUENA + " Las evidencias no dan cifras, pero no bajó la inflación.")[0],
                         self.BUENA + " Las evidencias no dan cifras.")

    def test_solo_advertencias_no_son_una_respuesta(self):
        self.assertEqual(self.comprobar("Ninguna de las evidencias da un coste total.")[0], "")

    def test_la_cita_puede_abrir_la_frase(self):
        for frase in ("Según [1], el plan duró cuatro años.", "De acuerdo con [1], el Congreso aprobó fondos en 1948.",
                      "Según la historia que recoge [1], el plan duró cuatro años"):
            with self.subTest(frase):
                self.assertEqual(self.comprobar(frase), (frase, []))

    def test_la_cita_que_abre_una_frase_vale_solo_para_ella(self):
        texto, quitado = self.comprobar("Según [1], el plan duró cuatro años. Fue un éxito rotundo.")
        self.assertEqual((texto, quitado), ("Según [1], el plan duró cuatro años.", [("sin cita", "Fue un éxito rotundo.")]))
        # …y sus cifras tienen que estar en la evidencia, como las de cualquier otra.
        self.assertIn("1951", self.comprobar(self.BUENA + " Según [1], acabó en 1951.")[1][0][0])
        # Con la cita detrás del hecho, lo que sigue a la cita no la tiene.
        self.assertEqual(self.comprobar("Según la ley, duró cuatro años [1], lo que cambió Europa.")[0], "")
        self.assertEqual(self.comprobar("Según la ley el plan duró cuatro años [1]. Fue un éxito rotundo.")[0],
                         "Según la ley el plan duró cuatro años [1].")

    def test_final_de_enlace_tras_la_ultima_cita_de_una_frase(self):
        texto = "El Congreso aprobó fondos [1], entre otras medidas."
        self.assertEqual(self.comprobar(texto), (texto, []))

    def test_solo_frases_de_enlace_no_son_una_respuesta(self):
        self.assertEqual(self.comprobar("El Plan Marshall tuvo varias características.")[0], "")

    def test_el_punto_de_una_sigla_no_parte_la_frase(self):
        self.assertEqual(consulta.ENTRE_FRASES.split("Lo pagó EE. UU. en parte. Fue un éxito."),
                         ["Lo pagó EE. UU. en parte.", "Fue un éxito."])

    def test_si_la_frase_sigue_tras_su_ultima_cita_se_va_entera(self):
        texto, quitado = self.comprobar("El plan ayudó a Europa [2]. El Congreso aprobó fondos [1], "
                                        "y el plan duró cuatro años [1], lo que cambió Europa.")
        self.assertEqual(texto, "El plan ayudó a Europa [2].")                    # la frase anterior no se toca
        self.assertEqual(len(quitado), 1)
        self.assertEqual(quitado[0][0], "sin cita")
        self.assertTrue(quitado[0][1].startswith("El Congreso") and quitado[0][1].endswith("cambió Europa."))

    def test_cifra_que_no_esta_en_ninguna_evidencia(self):
        texto, quitado = self.comprobar(self.BUENA + " Se aprobó en 1947 [1].")
        self.assertEqual(texto, self.BUENA)
        self.assertIn("1947", quitado[0][0])

    def test_cifra_que_esta_en_otra_evidencia_y_no_en_la_citada(self):
        texto, quitado = self.comprobar("Los Cien Días acabaron el 16 de junio de 1933 [1]. " + self.BUENA)
        self.assertEqual(texto, self.BUENA)
        self.assertIn("16", quitado[0][0])
        self.assertIn("1933", quitado[0][0])

    def test_la_misma_cifra_con_su_evidencia(self):
        self.assertEqual(self.motivos("Los Cien Días acabaron el 16 de junio de 1933 [2]."), [])

    def test_cita_a_una_evidencia_que_no_existe(self):
        texto, quitado = self.comprobar(self.BUENA + " Fue obra de Truman [3].")
        self.assertEqual(texto, self.BUENA)
        self.assertIn("no existe", quitado[0][0])

    def test_encabezado_con_un_punto_citado(self):
        texto, quitado = self.comprobar("El plan tuvo estas características:\n- Fue muy popular.\n- Duró cuatro años [1].")
        self.assertEqual(texto, "El plan tuvo estas características:\n- Duró cuatro años [1].")
        self.assertEqual(quitado, [("sin cita", "- Fue muy popular.")])

    def test_la_cita_de_la_presentacion_vale_para_los_puntos_de_su_lista(self):
        lista = "El Congreso fue por partes [1]:\n- fondos por 12.400 millones;\n- un plazo de cuatro años."
        self.assertEqual(self.comprobar(lista), (lista, []))
        self.assertEqual(self.comprobar(lista.replace(":\n", ":\n\n")), (lista.replace(":\n", ":\n\n"), []))
        # …pero sus cifras tienen que estar en esa evidencia,
        texto, quitado = self.comprobar(lista + "\n- y acabó el 16 de junio.")                # está en la 2, no en la 1
        self.assertEqual(texto, lista)
        self.assertIn("16", quitado[0][0])
        # …y solo vale para la lista: ni para el párrafo que la sigue ni para una lista posterior.
        for detras in ("Fue un éxito rotundo.", "Además, hubo otros efectos:\n- Fue muy popular."):
            with self.subTest(detras):
                self.assertEqual(self.comprobar(f"{lista}\n\n{detras}")[0], lista)

    def test_encabezado_sin_nada_citado_debajo(self):
        texto = self.BUENA + "\n\nOtras características:\n- Fue muy popular."
        self.assertEqual(self.comprobar(texto)[0], self.BUENA)
        self.assertEqual(self.motivos(texto), ["sin cita", consulta.SIN_PUNTOS_DEBAJO])

    def test_encabezado_al_final_de_un_parrafo(self):
        texto = self.BUENA + " Sus características:\n- Se aprobó en 1948 [1]."
        self.assertEqual(self.comprobar(texto), (texto, []))                      # se queda en su sitio

    def test_encabezado_al_final_de_un_parrafo_sin_nada_citado_debajo(self):
        texto = self.BUENA + " Sus características:\n- Fue muy popular."
        self.assertEqual(self.comprobar(texto)[0], self.BUENA)
        self.assertEqual(self.motivos(texto), ["sin cita", consulta.SIN_PUNTOS_DEBAJO])

    def test_encabezado_con_una_cifra_es_una_afirmacion(self):
        self.assertEqual(self.comprobar("En 1951 pasó esto:\n- El plan duró cuatro años [1].")[0],
                         "- El plan duró cuatro años [1].")

    def test_el_punto_de_lista_conserva_su_marca(self):
        self.assertEqual(self.comprobar("- En 1947 no pasó nada [1]. Duró cuatro años [1].")[0], "- Duró cuatro años [1].")

    def test_la_frase_de_lo_que_falta_se_queda(self):
        texto = self.BUENA + " Las evidencias no mencionan quién lo propuso."
        self.assertEqual(self.comprobar(texto), (texto, []))

    def test_la_frase_de_lo_que_falta_dicha_de_otra_forma(self):
        for frase in ("No se dispone de evidencia suficiente para responder sobre quién lo propuso.",
                      "No aparece en las evidencias quién lo propuso.",
                      "No aparecen en las evidencias los nombres de quienes lo propusieron."):
            with self.subTest(frase):
                self.assertEqual(self.comprobar(self.BUENA + " " + frase), (self.BUENA + " " + frase, []))

    def test_la_frase_de_lo_que_falta_se_corta_donde_empieza_a_explicar(self):
        texto = self.BUENA + " Las evidencias no mencionan una causa única, ya que los historiadores no se ponen de acuerdo."
        self.assertEqual(self.comprobar(texto)[0], self.BUENA + " Las evidencias no mencionan una causa única.")

    def test_la_frase_de_lo_que_falta_no_trae_cifras_nuevas(self):
        texto, quitado = self.comprobar(self.BUENA + " Las evidencias no mencionan que empezó en 1951.")
        self.assertEqual(texto, self.BUENA)
        self.assertEqual(len(quitado), 1)

    def test_solo_la_frase_de_lo_que_falta_no_es_una_respuesta(self):
        self.assertEqual(self.comprobar("Las evidencias no mencionan quién lo propuso.")[0], "")


class Cantidades(unittest.TestCase):
    """«Billion» no es «billón»: una cifra se compara con su palabra de escala."""

    FUENTE = ("The contracts were worth HK$6.7 billion [US$1 billion]; losses of US$1.71 trillion; GDP fell from €242 billion "
              "in 2008 to €179 billion in 2014; £1.1 billion in lost sales; €22.6bn; between €260 and €270 billion; 300,000 jobs. "
              "Costó 85 300 millones y 4,3 billones de marcos; 12.400 millones. En millones de dólares: 45 600.")

    def test_la_misma_cantidad_vale_aunque_se_escriba_de_otra_forma(self):
        for frase in ("6.7 mil millones", "6.700 millones", "1.000 millones de dólares", "1,71 billones", "1.100 millones de libras",
                      "1,100 millones de libras", "22.600 millones", "85.300 millones", "4.3 billones", "12,4 mil millones",
                      "300 mil empleos", "300.000 empleos", "entre 260 y 270 mil millones", "entre 260.000 y 270.000 millones",
                      "de 242 mil millones en 2008 a 179 mil millones en 2014"):
            with self.subTest(frase):
                self.assertEqual(consulta.cifras_ajenas(frase, self.FUENTE), [])

    def test_los_mismos_digitos_con_otra_escala_son_otra_cantidad(self):
        for frase in ("6.7 billones", "1 billón", "1.71 mil millones", "4,3 mil millones", "12.400 mil millones", "1,1 billones",
                      "300 millones", "270 billones"):
            with self.subTest(frase):
                self.assertEqual(consulta.cifras_ajenas(f"Fueron {frase} de dólares", self.FUENTE), [frase])

    def test_en_un_intervalo_la_primera_cifra_lleva_la_escala_de_la_segunda(self):
        fuente = "It cost between €1.2 and €1.5 billion."
        self.assertEqual(consulta.cifras_ajenas("Costó entre 1200 y 1500 millones", fuente), [])
        self.assertEqual(consulta.cifras_ajenas("Costó entre 1.2 billones y 1.5 billones", fuente), ["1.2 billones", "1.5 billones"])

    def test_si_la_fuente_no_pone_la_escala_al_lado_bastan_los_digitos(self):
        self.assertEqual(consulta.cifras_ajenas("45.600 millones de dólares", self.FUENTE), [])

    def test_una_cifra_de_un_digito_sin_escala_en_la_fuente_no_se_mira(self):
        self.assertEqual(consulta.cifras_ajenas("3 millones de parados y 5 bancos", self.FUENTE), [])

    def test_la_frase_con_la_escala_cambiada_no_se_entrega(self):
        evidencias = [{"n": 1, "padre": {"pageid": 1, "titulo": "Black Monday", "seccion": "", "texto": self.FUENTE}}]
        texto, quitado = consulta.comprobar("Hubo pérdidas de 1.71 billones [1]. Los contratos valían 6.7 billones [1].", evidencias, "")
        self.assertEqual(texto, "Hubo pérdidas de 1.71 billones [1].")
        self.assertEqual(quitado[0][0], "cifras que no están en la evidencia citada: 6.7 billones")

    def test_el_aviso_al_modelo_solo_va_si_hace_falta(self):
        self.assertIn("nunca «6.7 billones»", prompts.aviso_escalas("US$1.71 trillion"))
        self.assertEqual(prompts.aviso_escalas("12 400 millones de dólares"), "")


if __name__ == "__main__":
    unittest.main()
