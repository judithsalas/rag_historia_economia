"""Consulta: de una pregunta a una respuesta con citas.

Una pregunta sigue uno de tres caminos, que decide `interpretar` con reglas (sin modelo de lenguaje):

    cuantitativa  la pregunta nombra una serie y un año: el valor sale de observaciones.csv
                  y las cuentas se hacen en Python (series.py). No se llama a ningún modelo,
                  salvo que ninguna serie tenga el dato: entonces se miran los documentos
                  antes de abstenerse, y la respuesta dice que no sale de las series.
    cualitativa   se buscan los K padres más parecidos; si el mejor no llega al umbral, la
                  respuesta es el mensaje de abstención; si llega, se añade el mejor por
                  palabras (o, en una pregunta corta con un nombre que los vectores no
                  conocen, los que hablan de él) y el modelo responde solo con el texto original de esos padres y
                  cita cada afirmación. Si la pregunta nombra una crisis, el código añade
                  debajo lo que midieron las series (crisis.py): caída del PIB, recuperación,
                  paro y precios. El modelo tampoco ve esas cifras.
    mixta         las dos cosas: el modelo escribe el contexto con los documentos y el bloque
                  de cifras lo escribe el código. El modelo nunca ve ni escribe una cifra de
                  las series. También va por aquí la pregunta que solo nombra una magnitud,
                  un lugar y una fecha («Población de la India en 1950»).

Los vectores hacen dos trabajos: encontrar los padres (colección «conocimiento») y reconocer
de qué serie se habla (colección «indicadores»). El valor de la serie nunca sale de un vector.
Si la pregunta trae el nombre de una serie tal como está en el catálogo, el vector solo
elige entre las nombradas.

La lista «Referencias:» la escribe el código con los metadatos de cada padre, no el modelo:
un modelo copia mal las direcciones web.

Lo que el modelo escribe no se entrega tal cual: `comprobar` quita toda frase que no acabe en
una cita a una evidencia que existe o que traiga una cifra que no está en la evidencia que
cita (o que esté con otra escala: «billion» no es «billones»), y la respuesta dice cuántas se
han quitado. Si no queda ninguna, la respuesta es la abstención. El código garantiza citas y
cifras; no puede garantizar que una frase sin cifras diga lo mismo que su evidencia: eso se
mide en la evaluación.
"""

import re
import time
import unicodedata
from collections import Counter
from decimal import Decimal
from functools import lru_cache

import ollama

import clio
import crisis
import prompts
import series
import troceado
import vectores
from muestra_clio import leer_padres
from palabras import PorPalabras, palabras, sin_acentos

LOCAL = "gemma4:12b"    # modelo de Ollama: ni pide conexión ni cuesta
# Modelo que redacta por defecto: el de la API de Claude que nombra .env (de pago; ver clio.DE_LA_API) y, si
# no nombra ninguno, el local. Uno cuyo nombre empieza por «claude-» va a la API.
MODELO = clio.MODELO or LOCAL
MODELOS = tuple(dict.fromkeys((MODELO, LOCAL)))   # los que compara la evaluación; la aplicación usa solo MODELO
# Cuánto razona un modelo de la API antes de redactar. Medido con 4 preguntas y el modelo mayor: con «medium»,
# de 13 a 15 s por respuesta; con «low», de 7 a 10 s, con las mismas citas y ninguna frase quitada.
ESFUERZO = "low"
# Modo rápido de la API: la misma respuesta en 3 o 4 s, al doble de precio. None = velocidad y precio normales.
VELOCIDAD = "fast"
RECARGO_RAPIDO = 2      # por lo que se multiplica el precio de una llamada servida en modo rápido
CON_MODO_RAPIDO = (clio.MODELO,)   # modelos de la API que lo admiten; si el de .env no lo admite, VELOCIDAD = None
K = 5                   # padres que se buscan por significado; si alguno vale, se suma uno por palabras (ver recuperar)
POR_DOCUMENTO = 3       # de esos, los que pueden ser del mismo documento mientras haya otros candidatos
CANDIDATOS = 12         # padres que se miran antes de quedarse con esos
CONTEXTO = 8192         # tokens de prompt y respuesta: 6 padres de 400 palabras no caben en 4096
MAX_SALIDA = 1536       # tope de la respuesta de un modelo local
# Parecido mínimo entre la pregunta y una serie para ir a por cifras cuando la pregunta no trae el nombre
# de la serie. Con 0.35, «¿Cuántos bancos quebraron en 1931?» respondía con el paro (medido con 74 preguntas
# etiquetadas: 3 por el camino equivocado con 0.35, 1 con 0.45 y 0 con 0.55).
UMBRAL_SERIE = 0.55
SERIE_CLARA = 0.60      # con este parecido, año y ninguna petición de explicación, es cuantitativa
CONCEPTO_POR_DEFECTO = "pib_per_capita"   # en una mixta sin serie reconocida: el único con datos desde 1900
AMBITOS_POR_DEFECTO = ("WLD", "USA")      # si la pregunta no nombra ninguno; se dice en la respuesta
MAX_FILAS = 30          # años que caben en la tabla de una evolución
PASOS = (1, 5, 10)      # con más años se enseña uno de cada 5 o de cada 10 (y siempre el primero y el último)
# El tipo de cambio va en moneda nacional por dólar: el de Estados Unidos es siempre 1 y darlo por defecto
# no responde nada. En ese concepto, sin país ni moneda no se da ninguna cifra.
CONCEPTO_DE_MONEDAS = "tipo_cambio"
# Monedas de los ámbitos del catálogo. Las de MONEDAS bastan para saber que se pregunta por un tipo de
# cambio («¿cuánto se apreció el yen?»). Las de MONEDAS_DUDOSAS son también palabras corrientes o apellidos
# («en el marco de», «Franco»): solo dicen el país si la pregunta ya es de tipo de cambio.
MONEDAS = {"yen": "JPN", "yenes": "JPN", "peseta": "ESP", "pesetas": "ESP", "lira": "ITA", "liras": "ITA",
           "libra esterlina": "GBR", "libras esterlinas": "GBR", "sterling": "GBR", "yuan": "CHN", "yuanes": "CHN",
           "renminbi": "CHN", "rupia": "IND", "rupias": "IND", "rupee": "IND", "rupees": "IND", "rublo": "RUS",
           "rublos": "RUS", "ruble": "RUS", "rubles": "RUS", "rouble": "RUS", "roubles": "RUS",
           "dólar canadiense": "CAN", "dólares canadienses": "CAN", "canadian dollar": "CAN",
           "real brasileño": "BRA", "reales brasileños": "BRA", "reais": "BRA"}
MONEDAS_DUDOSAS = {"libra": "GBR", "libras": "GBR", "pound": "GBR", "pounds": "GBR", "marco": "DEU", "marcos": "DEU",
                   "mark": "DEU", "marks": "DEU", "franco": "FRA", "francos": "FRA", "franc": "FRA", "francs": "FRA",
                   "euro": "EMU", "euros": "EMU"}   # «real» no entra: «tipo de cambio real» no es el de Brasil

ANIO = r"(?<!\d)((?:1[89]|20)\d\d)(?!\d)"
MES = re.compile(r"\b(" + "|".join(series.MESES) + r")\s+(?:de\s+|del\s+)?" + ANIO, re.I)
RANGO = re.compile(rf"entre\s+{ANIO}\s+y\s+{ANIO}|(?:desde|de)\s+{ANIO}\s+(?:a|al|hasta)\s+{ANIO}|{ANIO}\s*[-–—]\s*{ANIO}", re.I)
PIDE_CIFRA = re.compile(r"cu[aá]nt[oa]s?\b|qu[eé] (?:valor|nivel|tasa|porcentaje|cifra|dato)"
                        r"|c[oó]mo evolucion|evoluci[oó]n d|how much|how many", re.I)
# «¿Cuál fue…?» puede pedir una cifra o una causa: solo cuenta si no hay al lado una palabra de explicación.
QUIZA_CIFRA = re.compile(r"cu[aá]l (?:fue|era|es|ha sido)|what was", re.I)
PIDE_EXPLICACION = re.compile(r"por qu[eé]|caus[aoó]|factor|consecuenc|impacto|origen|expl[ií]ca|qui[eé]n|papel d"
                              r"|c[oó]mo (?:afect|influy|se produjo|funcion|se lleg|respond)"
                              r"|qu[eé] (?:fue|es|era|son|fueron|cambi|pas[oó]|ocurri|signific|papel|medidas|efecto)"
                              r"|\bwhy\b|how did", re.I)
# «¿Cuál fue el salario mínimo…?», «¿Qué edad…?»: piden un número aunque no haya una serie con ese dato.
PIDE_MAGNITUD = re.compile(r"(?:cu[aá]l(?:es)? (?:fue|fueron|era|eran|es|son|ha sido) (?:el|la|los|las)|qu[eé]) "
                           r"(?:salarios?|sueldos?|precios?|costes?|costos?|importes?|n[uú]mero|cantidad|edad|poblaci[oó]n"
                           r"|deuda|d[eé]ficit|tama[ñn]o)\b", re.I)
# «¿Cuánto duró…?» lleva «cuánto», pero pide un dato que está en los textos, no en las series.
DURACION = re.compile(r"cu[aá]nto (?:tiempo|dur[oó]|tard[oó])|cu[aá]ntos (?:años|meses) (?:dur|tard|pas)", re.I)
# «¿Cuánto subió…?» pide un cambio, no un nivel: con un solo año se calcula respecto al año anterior.
SUBE_O_BAJA = re.compile(r"\b(?:subi|baj(?:[oó]\b|aron|ada)|cay|ca[ií]d|creci|aument|disminu|descen|redu[jc]"
                         r"|apreci|depreci|devalu|encareci|abarat|hundi|desplom|rose|fell|increase|decrease)", re.I)
BASE_PIB = re.compile(r"(?:porcentaje|proporci[oó]n|parte|peso|%|por ciento)\s+(?:del|en el|sobre el|respecto al)\s+"
                      r"(?:PIB|producto (?:interior|interno) bruto)\b", re.I)
INFLACION = re.compile(r"\b(?:in|de)fla(?:ci|ti)", re.I)
COMPARA = re.compile(r"\bcompar", re.I)
# «¿Qué fue la crisis de deuda…?» pide una definición: que nombre una serie («deuda») no la hace de cifras.
DEFINE = re.compile(r"qu[eé] (?:fue|es|era|son|fueron|significa)\b", re.I)
NO_ES_AMBITO = re.compile(r"guerras? mundial(?:es)?|world wars?", re.I)   # «mundial» es sinónimo de Mundo
# Tras el nombre de un continente, estas palabras dicen que se pregunta solo por una parte («Europa del
# Este»): el agregado entero no respondería a eso, y no se da.
SOLO_UNA_PARTE = r"(?!\s+(?:del\s+(?:este|oeste|sur|norte)\b|oriental|occidental|central|meridional|septentrional|austral))"
# Cómo calcula la fuente el dato de un agregado (columna «agregacion» del catálogo). Lo explica el Banco
# Mundial en «What methods are used to calculate aggregates for groups of countries?» (Data Help Desk).
AGREGACION = {"media_ponderada": "media ponderada de sus economías con dato",
              "total": "suma de sus economías, con los datos que faltan estimados por la fuente",
              "mediana": "mediana de sus economías con dato"}
# Una década es un periodo sin discusión: «los años setenta», «la década de 1930», «los años 80», «1970s».
# Escrita con palabra o con dos cifras es del siglo XX.
DECENAS = dict(zip("veinte treinta cuarenta cincuenta sesenta setenta ochenta noventa".split(), range(20, 100, 10)))
DE_LA_DECADA = r"(?:decada|decenio)\s+de(?:\s+los)?(?:\s+anos)?"
DECADA = re.compile(rf"(?:{DE_LA_DECADA}|los\s+anos)\s+(?:({'|'.join(DECENAS)})\b|([1-9]0)(?!\d))"
                    rf"|{DE_LA_DECADA}\s+((?:19|20)\d0)(?!\d)|(?<!\d)((?:19|20)\d0)s\b", re.I)
# Sucesos que se leen como un periodo si la pregunta no trae ningún año: patrón, desde, hasta y por qué esos años.
# La pandemia: la OMS la declaró en marzo de 2020 y dio por terminada la emergencia internacional en mayo de
# 2023 (lo dice «COVID-19 recession», en el corpus); 2019 entra como año de referencia para ver la caída.
PERIODOS = [(re.compile(r"pandemia|covid|coronavirus", re.I), 2019, 2023,
             "el año anterior a la pandemia de COVID-19 y hasta 2023, cuando la OMS dio por terminada la emergencia internacional")]
CITA = re.compile(r"\[(\d+)\]")
# Citas seguidas («[2][3]») con el signo que las cierra: ahí acaba un tramo de la respuesta.
GRUPO_DE_CITAS = re.compile(r"(?:\s*\[\d+\])+[.,;:]?")
# «Según [4], …» o «Según la teoría citada en [4], …»: la cita abre la frase en vez de cerrarla. Tiene que ir
# antes de la primera coma: en «Según la ley, duró cuatro años [1], y cambió Europa» el final no tiene cita.
ATRIBUYE = re.compile(r"(?:según|de acuerdo con|como (?:indica|señala|explica|recoge|cuenta|dice))\b[^.,;:]*$", re.I)
# Una frase que habla de las evidencias y no de la historia («no indican cuánto costó») no lleva cita: no afirma
# ningún hecho. La regla 5 del prompt pide la que dice qué falta, y el modelo añade advertencias por su cuenta.
DICE_QUE_FALTA = re.compile(r"^\W*(?:las evidencias no|el texto no|no se menciona|no aparecen? en las evidencias|"
                            r"no (?:dispongo|se dispone) de (?:evidencia|datos))", re.I)
FUENTES = r"(?:evidencias?|fuentes?|textos?|documentos?|fragmentos?)\b(?!\s+del?\b)"     # no «fuentes de energía»
DICEN = re.compile(r"\b(?:aborda|aclara|afirma|analiza|aparece|aporta|atribuye|cita|concreta|confirma|contiene|cuantifica|da"
                   r"|describe|detalla|dice|especifica|explica|expone|habla|identifica|incluye|indica|informa|menciona|mide"
                   r"|muestra|ofrece|permite|precisa|presenta|proporciona|recoge|señala|suma|trata|trae)n?\b", re.I)
NIEGA = rf"\b(?P<niega>no|ni|tampoco|apenas|solo)\s+(?:se\s+|l[aeo]s?\s+)?{DICEN.pattern}"
SIGUE_NEGANDO = re.compile(rf"^\W*(?P<antes>){NIEGA}", re.I)      # «…, pero no afirman que…»: el sujeto viene de antes
NINGUNA_LO_DICE = re.compile(rf"^\W*ning[uú]n[ao]?\s+(?:de\s+l[ao]s\s+)?{FUENTES}", re.I)
LAS_FUENTES_NO = re.compile(rf"\b{FUENTES}(?P<antes>.*?){NIEGA}", re.I | re.S)
NO_ESTA_EN_ELLAS = re.compile(rf"^(?P<antes>[^.]*?){NIEGA}[^.,]*?\ben\s+\w+\s+{FUENTES}", re.I)   # «como no se suman en las evidencias…»
# Con qué cautela leer lo que se acaba de citar: tiene que empezar remitiendo a ello («Esa fecha…», «Se trata de…»).
REMITE = re.compile(r"^\W*(?:es[aeo]s?|est[aeo]s?|se trata|conviene)\b", re.I)
CAUTELA = re.compile(r"\bconviene\s+(?:no\s+confundir|distinguir|\w+\s+con\s+(?:cautela|prudencia|reservas))\w*"
                     r"|\b(?:valoración|interpretación|opinión|previsión|estimación)\b[^.]*,\s+no\s+(?:de\s+)?un\s+(?:dato|hecho)\b", re.I)
PALABRAS_DE_MAS = 3     # palabras nuevas que puede traer una advertencia además de lo que advierte
# Una respuesta que se abre así no contesta (ver abre_diciendo_que_falta). «Apenas» y «solo» no están: algo traen.
DE_LAS_FUENTES = r"l[ao]s\s+(?:evidencias|fuentes|textos|documentos|fragmentos)\b"
ABRE_NEGANDO = re.compile(rf"^\W*(?:(?:{DE_LAS_FUENTES}[^.,;:]*?|en\s+{DE_LAS_FUENTES}\s+)"
                          rf"\b(?:no|ni|tampoco)\s+(?:se\s+|l[aeo]s?\s+)?{DICEN.pattern}"
                          rf"|ningun[ao]\s+de\s+{DE_LAS_FUENTES}\s+{DICEN.pattern}"
                          rf"|no\s+(?:se\s+menciona|aparecen?\s+en\s+las\s+evidencias|(?:dispongo|se\s+dispone)\s+de\s+evidencia))", re.I)
# Una frase que empieza señalando a la anterior («Según ese texto, …», «Por ello…») y a qué señala.
SENALA = re.compile(r"^\W*(?:(?:según|por|tras|con|de|en|a|ante)\s+)?(?:(?:es[aeo]s?|est[aeo]s?|dich[ao]s?)(?:\s+(?P<que>[^\W\d_]+))?|ello)\b", re.I)
# …y no puede llevar pegada una afirmación: se corta donde empieza a explicar.
EXPLICA = re.compile(r"(,?\s+(?:ya que|porque|puesto que|dado que|debido a que|aunque|pero|sino que)\b)", re.I)
PUNTO_DE_LISTA = re.compile(r"^\s*(?:[-*•]|\d+[.)])\s+")
SIN_PUNTOS_DEBAJO = "encabezado sin nada citado debajo"
NO_FALTA = "dice que falta algo que la respuesta da"
SIN_LO_ANTERIOR = "remite a una frase quitada"
NO_CUENTAN = (SIN_PUNTOS_DEBAJO, NO_FALTA, SIN_LO_ANTERIOR)   # se quitan, pero la nota no las cuenta: no les falta la cita
# Dónde acaba una frase y empieza otra: tras el punto de una palabra (no el de una sigla, «EE. UU.») y ante mayúscula.
ENTRE_FRASES = re.compile(r"(?<=[a-záéíóúüñ0-9»”\")\]][.!?])\s+(?=[A-ZÁÉÍÓÚÜÑ¿¡«“\"])")
NOTA_DE_QUITADO = ("Nota: el sistema ha quitado de esta respuesta {cuantas} que no se {podia} comprobar "
                   "(un dato sin cita, o una cifra que no está en la evidencia citada).")


@lru_cache(maxsize=None)
def recursos():
    """Lo que tarda en cargarse y se usa en cada pregunta: modelo de embeddings, colecciones y padres por id."""
    cliente = vectores.abrir()
    return (vectores.cargar_modelo(),
            cliente.get_collection(vectores.CONOCIMIENTO, embedding_function=None),
            cliente.get_collection(vectores.INDICADORES, embedding_function=None),
            {padre["id_padre"]: padre for padre in leer_padres()})


@lru_cache(maxsize=None)
def indice_de_palabras():
    """Índice de la búsqueda por palabras y los padres en el orden en que el índice los numera."""
    padres = list(recursos()[3].values())
    return PorPalabras(padres), padres


# ---------------------------------------------------------------- 1. Entender la pregunta

# Palabras que no dicen nada de lo que se pregunta: si es lo único que queda al quitar el nombre de
# la serie, los países y las fechas, la pregunta es solo «magnitud, lugar y fecha» (ver interpretar).
RELLENO = set(sin_acentos("a al de del el la los las un una en y e o u para por entre desde hasta durante año años mes "
                          "in of the and for from to between").split())


def ambitos_de(pregunta):
    """Códigos de los ámbitos del catálogo que nombra la pregunta, la pregunta sin esos nombres y los aproximados.

    Un nombre de la columna «aproxima» («Europa») no es ningún agregado de la fuente: lleva a los más
    cercanos (Europa y Asia central, Unión Europea) y se devuelve aparte, {nombre: códigos}, para decirlo.
    """
    _, ambitos, _, _ = series.cargar()
    nombres = {}    # nombre → (códigos, ¿es una aproximación?)
    for codigo, fila in ambitos.items():
        for nombre in [fila["nombre_es"], fila["nombre_en"], *fila["sinonimos"].split("|")]:
            nombres[nombre] = ([codigo], False)
        for nombre in filter(None, fila["aproxima"].split("|")):
            nombres.setdefault(nombre, ([], True))[0].append(codigo)
    resto = NO_ES_AMBITO.sub(lambda hallado: " " * len(hallado.group()), pregunta)
    hallados, aproximados = set(), {}
    for nombre, (codigos, aproximado) in sorted(nombres.items(), key=lambda par: -len(par[0])):   # «Reino Unido» antes que «UK»
        # Un sinónimo corto (ES, US, USA) solo cuenta escrito tal cual: «es» y «usa» también son verbos.
        patron = re.compile(r"(?<!\w)" + re.escape(sin_acentos(nombre)) + r"(?!\w)" + (SOLO_UNA_PARTE if aproximado else ""),
                            0 if len(nombre) <= 3 else re.I)
        for hallado in patron.finditer(sin_acentos(resto)):
            hallados.update(codigos)
            if aproximado:
                aproximados[nombre] = codigos
            resto = resto[:hallado.start()] + " " * len(hallado.group()) + resto[hallado.end():]
    return [codigo for codigo in ambitos if codigo in hallados], resto, aproximados


def periodo_de(texto):
    """Periodo que la pregunta nombra sin años: una década o un suceso de PERIODOS.

    Devuelve (nombre tal como está escrito, desde, hasta, por qué esos años) o None, y el texto sin la década:
    sus cifras («década de 1930») no son un año suelto. El nombre de un suceso se queda, que ayuda a buscar.
    """
    plano = sin_acentos(texto)
    decada = DECADA.search(plano)
    if decada:
        palabra, dos_cifras, con_decada, inglesa = decada.groups()
        desde = (1900 + (DECENAS[palabra.lower()] if palabra else int(dos_cifras))) if palabra or dos_cifras else int(con_decada or inglesa)
        escrito = texto[decada.start():decada.end()]
        return (escrito, desde, desde + 9, ""), texto[:decada.start()] + " " * len(escrito) + texto[decada.end():]
    for patron, desde, hasta, motivo in PERIODOS:
        suceso = patron.search(plano)
        if suceso:
            return (texto[suceso.start():suceso.end()], desde, hasta, motivo), texto
    return None, texto


@lru_cache(maxsize=None)
def vocabulario():
    """Palabras con las que el catálogo describe sus series y fuentes, en minúsculas y sin tildes."""
    catalogo, _, fuentes, _ = series.cargar()
    textos = [fila[campo] for fila in catalogo.values() for campo in ("nombre_es", "nombre_en", "sinonimos", "definicion_es")]
    textos += [fila[campo] for fila in fuentes.values() for campo in ("nombre", "institucion")]
    return set(re.findall(r"\w+", sin_acentos(" ".join(textos)).lower()))


def nombres_desconocidos(resto):
    """Nombres propios que quedan en la pregunta y el catálogo no conoce: «Portugal», «Atlántida».

    Sirve para no contestar con las cifras de otro sitio cuando se pregunta por un lugar sin datos.
    Regla: palabra con mayúscula inicial que no abre la frase, no es una sigla y no está en el catálogo.
    """
    palabras = re.findall(r"[\w.?!¿¡]+", resto)
    return [palabra.strip(".?!¿¡") for anterior, palabra in zip(palabras, palabras[1:])
            if palabra[0].isupper() and not palabra.strip(".?!¿¡").isupper() and anterior[-1] not in ".?!"
            and sin_acentos(palabra.strip(".?!¿¡")).lower() not in vocabulario()]


# «Los precios» a secas son los de consumo. «Los precios de la vivienda» o «los precios agrícolas» son otra
# cosa, que el catálogo no tiene: ahí la palabra no nombra ninguna serie («·» es una serie ya nombrada).
PRECIOS = ("precios", "prices")
DE_OTRA_COSA = (r"(?!\s+(?:del?(?:\s+l[oa]s?)?|of(?:\s+the)?)\s+(?!(?:consumo|" + "|".join(sorted(RELLENO)) + r")\b)[\w·]"
                r"|\s+(?:agr|industr|inmobil|energ|aliment))")


@lru_cache(maxsize=None)
def en_corto(texto):
    """Un texto sin tildes y en minúsculas, con las formas largas del PIB en la corta.

    «Producto Interior Bruto por habitante» y «PIB per cápita» son lo mismo. Sin esto, la primera se leía
    como «producto interior bruto», que es el PIB total.
    """
    texto = sin_acentos(texto).lower()
    texto = re.sub(r"\bproductos? (?:interior|interno) brutos?\b", "pib", texto)
    return re.sub(r"\bpor (?:habitante|persona|cabeza)\b", "per capita", texto)


def nombres_de_series():
    """Nombres y sinónimos con que el catálogo llama a sus series, en corto: nombre → ids.

    Se quedan fuera los que son nombres de ámbitos («Estados Unidos») y los sinónimos que son nombres
    propios («Gran Depresión», «Bretton Woods»): nombran un suceso o un lugar, no una magnitud.
    """
    catalogo, ambitos, _, _ = series.cargar()
    de_ambito = {sin_acentos(nombre).lower() for fila in ambitos.values()
                 for nombre in [fila["nombre_es"], fila["nombre_en"], *fila["sinonimos"].split("|")]}
    nombres = {}
    for indicador_id, fila in catalogo.items():
        sinonimos = [nombre for nombre in fila["sinonimos"].split("|") if not re.search(r"\b[A-ZÁÉÍÓÚÑ][a-záéíóúñ]", nombre)]
        for nombre in [fila["nombre_es"], fila["nombre_en"], *sinonimos]:
            clave = en_corto(nombre.strip())
            if clave and clave not in de_ambito:
                nombres.setdefault(clave, set()).add(indicador_id)
    de_cambio = {indicador_id for indicador_id, fila in catalogo.items() if fila["concepto"] == CONCEPTO_DE_MONEDAS}
    for moneda in MONEDAS:
        nombres.setdefault(sin_acentos(moneda), set()).update(de_cambio)
    return nombres


def monedas_de(pregunta):
    """Códigos de los ámbitos cuya moneda nombra la pregunta: «yenes» es Japón."""
    texto = sin_acentos(pregunta).lower()
    hallados = {codigo for moneda, codigo in {**MONEDAS, **MONEDAS_DUDOSAS}.items()
                if re.search(r"(?<!\w)" + re.escape(sin_acentos(moneda)) + r"(?!\w)", texto)}
    return [codigo for codigo in series.cargar()[1] if codigo in hallados]


def magnitudes_nombradas(texto):
    """Por cada nombre de serie que aparece tal cual en un texto, las series que se llaman así; y el texto sin esos nombres."""
    resto = en_corto(texto)
    halladas = []
    for nombre, ids in sorted(nombres_de_series().items(), key=lambda par: -len(par[0])):   # «PIB per cápita» antes que «PIB»
        patron = re.compile(r"(?<!\w)" + re.escape(nombre) + r"(?!\w)" + (DE_OTRA_COSA if nombre in PRECIOS else ""))
        if patron.search(resto):
            halladas.append(ids)
            resto = patron.sub(lambda hallado: "·" * len(hallado.group()), resto)
    return halladas, resto


def series_nombradas(texto):
    """Las series que nombra un texto, todas juntas, y el texto sin sus nombres."""
    halladas, resto = magnitudes_nombradas(texto)
    return set().union(*halladas), resto


def otra_magnitud(halladas, indicador, resto, ambitos, anios):
    """El concepto de la segunda magnitud que nombra una pregunta («el petróleo y la inflación»), o None.

    Es el de la primera magnitud nombrada que no puede ser la principal. Un tipo de cambio no acompaña a
    nada: necesita una moneda, y «dólar» sale en preguntas que no tratan de él. Tampoco el PIB, si la
    principal se mide en porcentaje de él («¿cuánto pesaba el comercio en el PIB?»).
    """
    catalogo = series.cargar()[0]
    principal = catalogo[indicador]["concepto"]
    for ids in halladas:
        conceptos = {catalogo[otro]["concepto"] for otro in ids}
        es_la_base = catalogo[indicador]["unidad"] == "% del PIB" and any(concepto.startswith("pib") for concepto in conceptos)
        if principal not in conceptos and CONCEPTO_DE_MONEDAS not in conceptos and not es_la_base:
            return catalogo[serie_de(resto, con_mas_dato(ids, ambitos, anios))[0]]["concepto"]
    return None


def con_mas_dato(nombradas, ambitos, anios):
    """De las series nombradas, las que tienen dato en más ámbitos de la pregunta, en alguno de sus años.

    «Precios» nombra dos series: el índice de Estados Unidos (desde 1913) y la inflación del Banco Mundial
    (22 ámbitos, desde 1960). El vector no sabe de cobertura: para España elegía la primera y no había dato.
    Como `cifras` da todas las series de un mismo concepto, aquí cuenta el concepto entero. Si empatan, o
    si ninguna tiene dato, se devuelven todas y decide el vector.
    """
    catalogo, _, _, _ = series.cargar()

    def con_dato(concepto):
        hermanas = [indicador_id for indicador_id, fila in catalogo.items() if fila["concepto"] == concepto]
        return sum(any(series.valor(indicador_id, ambito, anio) for indicador_id in hermanas for anio in anios)
                   for ambito in ambitos)
    cuantos = {indicador_id: con_dato(catalogo[indicador_id]["concepto"]) for indicador_id in nombradas}
    return {indicador_id for indicador_id in nombradas if cuantos[indicador_id] == max(cuantos.values())}


def serie_de(texto, candidatas=()):
    """La serie del catálogo que más se parece a un texto: (indicador_id, similitud). Con candidatas, solo entre ellas."""
    modelo, _, indicadores, _ = recursos()
    hallado = indicadores.query(query_embeddings=[vectores.vectorizar(modelo, [texto])[0]],
                                n_results=indicadores.count(), include=["distances"])
    ordenadas = [(indicador_id, 1 - distancia) for indicador_id, distancia in zip(hallado["ids"][0], hallado["distances"][0])]
    return next((par for par in ordenadas if par[0] in candidatas), ordenadas[0])


def lo_que_pide(pregunta, camino):
    """Tipo de pregunta que se enseña: cuantitativa si pide un número, cualitativa si pide una explicación y mixta si las dos cosas.

    No es lo mismo que el camino, que dice dónde se busca: «¿Cuántos bancos quebraron…?» pide un número,
    pero no hay ninguna serie con ese dato y se busca en los documentos.
    """
    if camino != "cualitativa" or not (PIDE_CIFRA.search(pregunta) or PIDE_MAGNITUD.search(pregunta)):
        return camino
    return "mixta" if PIDE_EXPLICACION.search(pregunta) else "cuantitativa"


def interpretar(pregunta):
    """Lo que las reglas entienden de una pregunta: ámbitos, periodo, serie y camino a seguir."""
    pregunta = unicodedata.normalize("NFC", pregunta).strip()
    ambitos, resto, aproximados = ambitos_de(pregunta)
    periodo, resto = periodo_de(resto)
    mes = MES.search(resto)
    rango = RANGO.search(resto)
    anios = list(dict.fromkeys(int(anio) for anio in re.findall(ANIO, resto)))
    # Un periodo con nombre («los años setenta», «la pandemia») solo cuenta si la pregunta no trae ningún año.
    periodo = None if anios else periodo
    if periodo:
        anios = [periodo[1], periodo[2]]
    sin_ambitos = resto
    # La serie se busca con lo que queda al quitar países y fechas: así pesa el indicador.
    resto = " ".join(re.sub(ANIO, " ", MES.sub(" ", resto)).split())
    # Si la pregunta nombra una serie tal cual («paro», «población»), se elige entre las nombradas:
    # el vector de una pregunta muy corta («Paro en en») no se parece a nada. Y, de ellas, entre las
    # que tienen el dato.
    # «Qué porcentaje del PIB representaba el turismo» no pregunta por el PIB: es la base del porcentaje.
    resto = BASE_PIB.sub(" ", resto)
    halladas, sobrante = magnitudes_nombradas(resto)
    nombradas = set().union(*halladas)
    indicador, parecido = serie_de(resto, con_mas_dato(nombradas, ambitos, anios)) if resto else (None, 0.0)
    solo_serie = bool(nombradas) and not set(re.findall(r"\w+", sobrante)) - RELLENO
    # En una pregunta de tipo de cambio que no nombra ningún país, la moneda dice cuál es.
    if indicador and not ambitos and series.cargar()[0][indicador]["concepto"] == CONCEPTO_DE_MONEDAS:
        ambitos = monedas_de(pregunta)
    desconocidos = [] if ambitos else nombres_desconocidos(sin_ambitos)

    duracion = bool(DURACION.search(pregunta))
    cifra = bool(PIDE_CIFRA.search(pregunta)) and not duracion
    explicacion = bool(PIDE_EXPLICACION.search(pregunta)) or duracion
    hay_serie = bool(anios) and (bool(nombradas) or parecido >= UMBRAL_SERIE)
    # Comparar dos crisis pide contexto y cifras. Comparar la evolución de una serie entre territorios
    # («…y cómo se comparó con el de Europa y Asia») es solo una pregunta de cifras: sigue a la regla siguiente.
    if anios and COMPARA.search(pregunta) and not (nombradas and cifra and not explicacion):
        tipo = "mixta"
    elif hay_serie and not explicacion and (cifra or QUIZA_CIFRA.search(pregunta) or parecido >= SERIE_CLARA):
        tipo = "cuantitativa"
    elif hay_serie and cifra and explicacion:
        tipo = "mixta"
    elif anios and solo_serie:
        # «Crisis del petróleo de 1973»: sin verbo no se sabe si se quiere la cifra o el suceso. Las dos cosas.
        tipo = "mixta"
    elif nombradas and (rango or periodo) and not DEFINE.search(pregunta):
        # «…y la inflación de los años setenta»: con una serie nombrada y un periodo, a la explicación la
        # acompaña la evolución de esa serie.
        tipo = "mixta"
    else:
        tipo = "cualitativa"

    # «tipo»: el camino, dónde se busca; «pide»: el tipo de pregunta, lo que se enseña.
    lectura = {"pregunta": pregunta, "tipo": tipo, "pide": lo_que_pide(pregunta, tipo), "ambitos": ambitos, "desconocidos": desconocidos,
               "anios": anios, "rango": None, "mes": None, "periodo": periodo, "aproximados": aproximados,
               "indicador": indicador, "parecido": round(parecido, 3), "nombradas": sorted(nombradas),
               "otro_concepto": otra_magnitud(halladas, indicador, resto, ambitos, anios) if anios and halladas else None}
    if rango:
        desde, hasta = sorted(int(anio) for anio in rango.groups() if anio)
        lectura["rango"] = (desde, hasta) if desde < hasta else None
    elif periodo:
        lectura["rango"] = (periodo[1], periodo[2])
    if mes:
        lectura["mes"] = (series.MESES.index(mes.group(1).lower()) + 1, int(mes.group(2)))
    return lectura


# ---------------------------------------------------------------- 2. Cifras (sin modelo de lenguaje)

def presentar(numero, exacto=None):
    """Un valor para leerlo: dos decimales y, si eso lo redondea, el texto de la fuente al lado."""
    if numero != 0 and abs(numero) < Decimal("0.005"):
        return f"{numero:f}".replace(".", ",")
    corto = series.en_texto(numero)
    if exacto is not None and Decimal(corto.replace(".", "").replace(",", ".")) != numero:
        return f"{corto} (valor de la fuente: {exacto})"
    return corto


def pide_contexto(pregunta):
    """Si la pregunta compara o pide una explicación (y no solo nombra una magnitud, un lugar y una fecha)."""
    return bool(COMPARA.search(pregunta) or PIDE_EXPLICACION.search(pregunta))


def evolucion(serie, codigos, desde, hasta, numero, notas, tablas=None):
    """Líneas con la evolución de una serie entre dos años: tabla año a año, extremos y variación.

    La tabla lleva una fila por año y una columna por ámbito. Con más de MAX_FILAS años se enseña uno
    de cada 5 o de cada 10; el máximo y el mínimo se buscan siempre en todos los años del periodo.
    Si se da «tablas», se le añade la misma tabla por celdas (título, columnas y filas), para quien
    quiera dibujarla en vez de leerla como texto alineado.
    """
    _, ambitos, _, _ = series.cargar()
    indicador_id = serie["indicador_id"]
    tramos = {codigo: series.tramo(indicador_id, codigo, desde, hasta) for codigo in codigos}
    tramos = {codigo: del_tramo for codigo, del_tramo in tramos.items() if del_tramo}
    if not tramos:
        return []
    paso = next((paso for paso in PASOS if (hasta - desde + 1) / paso <= MAX_FILAS), PASOS[-1])
    con_dato = sorted({anio for del_tramo in tramos.values() for anio in del_tramo})
    filas = [anio for anio in con_dato if anio % paso == 0 or anio in (con_dato[0], con_dato[-1])]
    celdas = [["Año"] + [ambitos[codigo]["nombre_es"] for codigo in tramos]]
    celdas += [[str(anio)] + [presentar(del_tramo[anio]["valor"]) if anio in del_tramo else "—" for del_tramo in tramos.values()]
               for anio in filas]
    anchos = [max(len(fila[columna]) for fila in celdas) for columna in range(len(celdas[0]))]
    detalles = ["valores con dos decimales"]
    if serie["frecuencia"] != "anual":
        detalles.append("cada año es la media de sus meses")
    if paso > 1:
        detalles.append(f"uno de cada {paso} años; el máximo y el mínimo se buscan en todos")
    lineas = [f"{serie['nombre_es']} ({serie['unidad']}) [{numero}]. Por año, {'; '.join(detalles)}:"]
    if tablas is not None:
        tablas.append({"titulo": lineas[0], "columnas": celdas[0], "filas": celdas[1:]})
    lineas += ["  " + "  ".join(celda.ljust(ancho) if columna == 0 else celda.rjust(ancho)
                               for columna, (celda, ancho) in enumerate(zip(fila, anchos))) for fila in celdas]
    for codigo, del_tramo in tramos.items():
        nombre = f"{serie['nombre_es']} ({serie['unidad']}), {ambitos[codigo]['nombre_es']}"
        incompletos = [str(anio) for anio, dato in del_tramo.items() if "meses con dato" in dato["detalle"]]
        if incompletos:
            notas.append(f"{nombre}: en {', '.join(incompletos)} la media es solo de los meses con dato, no de los 12.")
        if series.cruza_cambio_de_moneda(indicador_id, codigo, desde, hasta):
            # Ni extremos ni variación: antes y después del cambio las cifras están en monedas distintas.
            notas.append(f"{nombre}: no se calcula la variación entre {desde} y {hasta} porque la serie "
                         f"cambia de moneda en {series.CAMBIO_DE_MONEDA[(indicador_id, codigo)]}.")
            continue
        if len(del_tramo) > 2:
            (anio_maximo, maximo), (anio_minimo, minimo) = series.extremos(del_tramo)
            lineas.append(f"- {nombre}. Máximo del periodo: {presentar(maximo)} en {anio_maximo}; "
                          f"mínimo: {presentar(minimo)} en {anio_minimo} [{numero}]")
        calculo = series.entre(indicador_id, codigo, desde, hasta)
        if calculo:
            lineas.append(f"- {nombre}. {calculo['nombre']}: {presentar(calculo['valor'])} {calculo['unidad']} "
                          f"[{numero}]. Cálculo: {calculo['formula']}")
    return lineas


def enumerar(nombres):
    """«a, b y c»; «a e Italia»; con punto y coma si algún nombre ya lleva comas."""
    coma = "; " if any("," in nombre for nombre in nombres) else ", "
    y = " e " if sin_acentos(nombres[-1]).lower().startswith(("i", "hi")) else " y "
    return y.join(filter(None, [coma.join(nombres[:-1]), nombres[-1]]))


def composicion(codigo):
    """Frase que dice qué territorios incluye un agregado: el enunciado pide identificarlos."""
    _, ambitos, _, _ = series.cargar()
    miembros = ambitos[codigo]["composicion"].split("|")
    if all(miembro in ambitos for miembro in miembros):    # el Mundo se compone de regiones del propio catálogo
        economias = sum(len(ambitos[miembro]["composicion"].split("|")) for miembro in miembros)
        return (f"{ambitos[codigo]['nombre_es']} ({codigo}): las {len(miembros)} regiones del Banco Mundial "
                f"({enumerar([ambitos[miembro]['nombre_es'] for miembro in miembros])}), {economias} economías.")
    conocidos = [ambitos[miembro]["nombre_es"] for miembro in miembros if miembro in ambitos]
    return (f"{ambitos[codigo]['nombre_es']} ({codigo}): {len(miembros)} economías"
            + (f", entre ellas {enumerar(conocidos)}" if conocidos else "")
            + f". Lista completa, en códigos ISO 3166: {', '.join(miembros)}.")


def referencia_de_serie(numero, serie):
    """La línea de «Referencias:» de una serie: cita de la fuente, código, dirección y fecha de extracción."""
    _, _, fuentes, observaciones = series.cargar()
    fecha = max(fecha for (indicador, _), periodos in observaciones.items()
                if indicador == serie["indicador_id"] for _, _, fecha in periodos.values())
    return (f"[{numero}] {fuentes[serie['fuente_id']]['cita']} — serie {serie['codigo_fuente']}: {serie['nombre_es']} — "
            f"{serie['url_serie']} (extraído el {fecha})")


def nota_de_agregados(numero, serie, codigos):
    """Cómo calcula la fuente el dato de una región o del Mundo."""
    ambitos = series.cargar()[1]
    return (f"[{numero}] {enumerar([ambitos[codigo]['nombre_es'] for codigo in codigos])}: "
            + ("agregado que calcula" if len(codigos) == 1 else "agregados que calcula")
            + f" la fuente; cada dato es la {AGREGACION[serie['agregacion']]}.")


def notas_de_aproximados(lectura):
    """Los nombres de la pregunta que la fuente no publica («Europa») y el agregado que se ha usado."""
    ambitos = series.cargar()[1]
    return [f"La pregunta dice «{nombre}», que la fuente no publica como agregado: "
            + ("se da el más cercano, " if len(codigos) == 1 else "se dan los más cercanos, ")
            + enumerar([ambitos[codigo]["nombre_es"] for codigo in codigos]) + "."
            for nombre, codigos in lectura["aproximados"].items()]


def cifras_de_crisis(lectura, primera_referencia=1):
    """Cálculos que acompañan a una explicación sobre una crisis. Devuelve (líneas, notas, referencias).

    Sin ninguna crisis conocida en la pregunta, sin dato o con un lugar que el catálogo no conoce, las
    líneas vienen vacías: la explicación se queda como está. Lo que se calcula está en crisis.py.
    """
    halladas = crisis.nombradas(sin_acentos(lectura["pregunta"]).lower())
    if not halladas or lectura["desconocidos"]:
        return [], [], []
    _, ambitos, _, _ = series.cargar()
    lineas, notas, numeros, agregados = [], [], {}, {}
    por_defecto = []
    for una in halladas:
        # Al comparar varias, la pandemia se mira también en Estados Unidos: en el mismo sitio que las demás.
        suyo = AMBITOS_POR_DEFECTO[1] if len(halladas) > 1 and una.ambito == AMBITOS_POR_DEFECTO[0] else una.ambito
        for ambito in lectura["ambitos"] or [suyo]:
            medidas = crisis.medir(una, ambito, halladas)
            if not medidas:
                continue
            if not lectura["ambitos"] and ambitos[ambito]["nombre_es"] not in por_defecto:
                por_defecto.append(ambitos[ambito]["nombre_es"])
            lineas += ([""] if lineas else []) + [f"{una.nombre}, {ambitos[ambito]['nombre_es']}:"]
            for serie, frase, formula in medidas:
                numero = numeros.setdefault(serie["indicador_id"], primera_referencia + len(numeros))
                lineas.append(f"- {serie['nombre_es']} ({serie['unidad']}). {frase} [{numero}]"
                              + (f". Cálculo: {formula}" if formula else ""))
                if ambitos[ambito]["tipo"] == "agregado" and ambito not in agregados.setdefault(serie["indicador_id"], []):
                    agregados[serie["indicador_id"]].append(ambito)
    if not lineas:
        return [], [], []
    catalogo = series.cargar()[0]
    if por_defecto:
        notas.append("La pregunta no nombra ningún país o región: se " + ("da " if len(por_defecto) == 1 else "dan ")
                     + enumerar(por_defecto) + ".")
    notas += notas_de_aproximados(lectura)
    notas.append("Estos cálculos miden lo que pasó después de cada fecha, no qué parte se debe a la crisis. El año de partida "
                 "es el de PIB más alto (o paro más bajo) entre el del inicio de la crisis y el anterior.")
    for indicador, numero in numeros.items():
        serie = catalogo[indicador]
        if serie["notas"]:
            notas.append(f"[{numero}] {serie['notas']}")
        if agregados.get(indicador) and serie["agregacion"] in AGREGACION:
            notas.append(nota_de_agregados(numero, serie, agregados[indicador]))
    notas += [composicion(codigo) for codigo in ambitos if any(codigo in suyos for suyos in agregados.values())]
    return lineas, notas, [referencia_de_serie(numero, catalogo[indicador]) for indicador, numero in numeros.items()]


def cifras(lectura, primera_referencia=1, concepto=None, tablas=None):
    """Valores y cálculos que pide la pregunta. Devuelve (líneas, notas, referencias, motivo).

    «tablas», si se da, recibe por celdas las tablas que van en las líneas (ver evolucion).

    Entran todas las series del catálogo con el mismo concepto que tengan dato: si dos fuentes
    dan la misma magnitud, se enseñan las dos y no se elige una en silencio. Si ninguna tiene
    dato, las líneas vienen vacías y «motivo» dice qué cubre cada serie.

    Si la pregunta no nombra ningún ámbito del catálogo: con un nombre propio desconocido
    («Portugal») no se da ninguna cifra; sin él, se dan los ámbitos por defecto y se avisa.
    """
    catalogo, ambitos, _, observaciones = series.cargar()
    concepto = concepto or catalogo[lectura["indicador"]]["concepto"]
    lineas, notas, referencias, cobertura, agregados = [], [], [], [], []
    disponibles = "; ".join(fila["nombre_es"] for fila in ambitos.values())
    if lectura["desconocidos"]:
        return [], [], [], (f"La pregunta nombra «{' '.join(lectura['desconocidos'])}», que no es un país o región "
                            f"de mi catálogo. Ámbitos con series: {disponibles}.")
    pedidos, por_defecto = lectura["ambitos"], False
    if not pedidos and concepto == CONCEPTO_DE_MONEDAS:
        con_serie = {codigo for fila in catalogo.values() if fila["concepto"] == concepto for codigo in fila["ambitos"].split("|")}
        return [], [], [], ("La pregunta pide un tipo de cambio y no dice de qué país o de qué moneda. Las series van en "
                            "moneda nacional por dólar de Estados Unidos. Ámbitos con serie: "
                            + ", ".join(fila["nombre_es"] for codigo, fila in ambitos.items() if codigo in con_serie) + ".")
    for serie in (fila for fila in catalogo.values() if fila["concepto"] == concepto):
        numero = primera_referencia + len(referencias)
        suyas = []
        de_la_serie = serie["ambitos"].split("|")
        # Sin ámbito en la pregunta: el único de la serie, si solo tiene uno, o los de por defecto.
        elegidos = pedidos or (de_la_serie if len(de_la_serie) == 1 else AMBITOS_POR_DEFECTO)
        suyos = [codigo for codigo in de_la_serie if codigo in elegidos]
        con_dato = []
        if lectura["rango"]:
            # «¿Cómo evolucionó…?»: no bastan los dos extremos, el máximo puede estar en medio.
            suyas = evolucion(serie, suyos, *lectura["rango"], numero, notas, tablas)
        for ambito in suyos:
            nombre = f"{serie['nombre_es']} ({serie['unidad']}), {ambitos[ambito]['nombre_es']}"
            periodos = sorted(observaciones.get((serie["indicador_id"], ambito), {}))
            if periodos:
                cobertura.append(f"{nombre}: de {periodos[0]} a {periodos[-1]}")
            if lectura["rango"]:
                con_dato += [ambito] if series.tramo(serie["indicador_id"], ambito, *lectura["rango"]) else []
                continue
            if lectura["mes"]:
                mes, anio = lectura["mes"]
                datos, calculos = [series.valor(serie["indicador_id"], ambito, anio, mes)], []
            else:
                datos = [series.valor(serie["indicador_id"], ambito, anio) for anio in lectura["anios"]]
                # Si se compara o se pide explicación, interesa además cuánto se hundió la serie tras cada fecha.
                calculos = [series.minimo_tras(serie["indicador_id"], ambito, anio) for anio in lectura["anios"]
                            ] if lectura["tipo"] == "mixta" and pide_contexto(lectura["pregunta"]) else []
                # En una tasa de variación no hace falta: el valor del año ya es el cambio respecto al anterior.
                # En un índice de precios, ese cambio es la inflación: se calcula también si se pregunta por ella.
                if (SUBE_O_BAJA.search(lectura["pregunta"]) and serie["tipo_medida"] != "tasa_variacion"
                        or INFLACION.search(lectura["pregunta"]) and serie["concepto"] == "indice_precios_consumo"):
                    calculos += [series.entre(serie["indicador_id"], ambito, anio - 1, anio) for anio in lectura["anios"]]
            con_dato += [ambito] if any(datos) else []
            for dato in filter(None, datos):
                detalle = f" ({dato['detalle']})" if dato["detalle"] else ""
                suyas.append(f"- {nombre}, {dato['periodo']}: {presentar(dato['valor'], dato['exacto'])}{detalle} [{numero}]")
            for calculo in filter(None, calculos):
                suyas.append(f"- {nombre}. {calculo['nombre']}: {presentar(calculo['valor'])} {calculo['unidad']} "
                             f"[{numero}]. Cálculo: {calculo['formula']}")
        if suyas:
            por_defecto = por_defecto or (not pedidos and len(de_la_serie) > 1)
            lineas += ([""] if lineas and lectura["rango"] else []) + suyas    # las tablas, separadas
            referencias.append(referencia_de_serie(numero, serie))
            if serie["notas"]:
                notas.append(f"[{numero}] {serie['notas']}")
            # De un agregado hay que decir cómo lo calcula la fuente y, más abajo, qué territorios incluye.
            suyos_agregados = [codigo for codigo in con_dato if ambitos[codigo]["tipo"] == "agregado"]
            if suyos_agregados and serie["agregacion"] in AGREGACION:
                notas.append(nota_de_agregados(numero, serie, suyos_agregados))
                agregados += [codigo for codigo in suyos_agregados if codigo not in agregados]
    notas += [composicion(codigo) for codigo in ambitos if codigo in agregados]
    # Delante de todo, lo que el programa ha entendido de la pregunta sin que ella lo diga tal cual.
    leido = []
    if lectura["periodo"]:
        nombre, desde, hasta, motivo = lectura["periodo"]
        leido.append(f"La pregunta dice «{nombre}»: se ha leído como el periodo de {desde} a {hasta}"
                     + (f" ({motivo})." if motivo else "."))
    notas[:0] = leido + notas_de_aproximados(lectura)
    if por_defecto:
        notas.insert(0, "La pregunta no nombra ningún país o región: se dan por defecto "
                     + " y ".join(ambitos[codigo]["nombre_es"] for codigo in AMBITOS_POR_DEFECTO)
                     + f". Ámbitos con series: {disponibles}.")
    motivo = "" if lineas else ("Ninguna serie tiene dato para ese ámbito y ese periodo. "
                                + ("Cobertura: " + "; ".join(cobertura) + "." if cobertura else
                                   "Ninguna serie de ese concepto cubre los ámbitos de la pregunta."))
    return lineas, notas, referencias, motivo


def cifras_pedidas(lectura, primera_referencia=1, concepto=None, tablas=None):
    """Las cifras de la magnitud principal y, si la pregunta nombra otra y hay dato, también las suyas (ver cifras)."""
    lineas, notas, referencias, motivo = cifras(lectura, primera_referencia, concepto, tablas)
    if lineas and lectura["otro_concepto"] and not concepto:
        suyas, sus_notas, sus_referencias, _ = cifras(lectura, primera_referencia + len(referencias), lectura["otro_concepto"], tablas)
        lineas = lineas + ([""] if suyas else []) + suyas
        notas = notas + [nota for nota in sus_notas if nota not in notas] if suyas else notas
        referencias = referencias + sus_referencias
    return lineas, notas, referencias, motivo


def conceptos_de(referencias):
    """Los conceptos de las series a las que apuntan unas referencias (ver referencia_de_serie)."""
    return {fila["concepto"] for fila in series.cargar()[0].values()
            if any(f"— serie {fila['codigo_fuente']}:" in referencia for referencia in referencias)}


# ---------------------------------------------------------------- 3. Documentos

def menciona(padre, anios):
    """¿Lleva el padre alguno de esos años en su texto o en el título de su sección?"""
    return any(anio in padre["texto"] or anio in padre["seccion"] for anio in anios)


# Palabras que preguntan y no dicen de qué: «¿Qué fue el corralito?» pregunta solo por «corralito».
PREGUNTAN = frozenset("que fue son era eran quien quienes como cual cuales cuanto cuanta cuantos cuantas por hay "
                      "significa llama llamaba llaman funciona consiste consistio paso ocurrio sucedio sabes explica explicame "
                      "what was who were how did does".split())


def repartir(candidatos, documento_de, cuantos, tope=POR_DOCUMENTO):
    """Los primeros candidatos, sin pasar de «tope» del mismo documento mientras queden de otros."""
    elegidos, sobrantes, llevan = [], [], Counter()
    for candidato in candidatos:
        llevan[documento_de(candidato)] += 1
        (elegidos if llevan[documento_de(candidato)] <= tope else sobrantes).append(candidato)
    return (elegidos + sobrantes)[:cuantos]


def de_que_trata(pregunta):
    """Las palabras con contenido de una pregunta, sin tildes, sin años y sin repetir."""
    return [palabra for palabra in dict.fromkeys(palabras(pregunta))
            if not palabra.isdigit() and palabra not in PREGUNTAN and palabra not in DE_ENLACE and palabra not in RELLENO]


def recuperar(pregunta, comparados=()):
    """Las evidencias de una pregunta, numeradas desde 1: K por significado y, si alguna vale, una por palabras.

    La similitud de un padre es la de su mejor hija; «n_hija» dice cuál es, para poder enseñar
    el fragmento por el que se encontró (en la de palabras, la hija con las palabras de la
    pregunta que más pesan). «valida» dice si se pasa al modelo: las de por significado, si
    llegan al mínimo de similitud.

    Si la pregunta nombra un año, entre los CANDIDATOS más parecidos pasan delante los que
    mencionan ese año en su texto o en el título de su sección (un discurso lleva su fecha
    en el título, no en lo que dice). Medido con las 4.177 preguntas generadas que llevan
    año: el padre esperado está entre los 4 primeros en el 84,1 % en vez de en el 79,4 %.

    Un informe largo puede quedarse con todos los puestos: con «causas de la crisis de 2008 en el sur de
    Europa», los cuatro eran del mismo. Por eso hay un tope por documento (ver repartir).

    Al comparar dos años se busca por separado con cada uno (la pregunta sin el otro año) y se
    toma la mitad de cada búsqueda: si no, el suceso con más texto se queda con los K padres.

    La evidencia por palabras («por_palabras») es la mejor de BM25 que no esté ya, y va detrás de
    las válidas. No se le pide el mínimo de similitud: existe para encontrar lo que el significado
    no ve, y con el mínimo se perdían «corralito» y la libra de 1992 (0,53 las dos). Pero solo se
    busca si alguna de las otras lo pasa: quien decide si hay de qué hablar es el significado.

    Con una excepción: una pregunta corta con un nombre propio («¿Qué fue el corralito?») no se parece
    a nada, porque el vector no conoce la palabra. Si ninguna llega al mínimo, valen los padres (hasta K)
    que hablan de todas las palabras de la pregunta: ver PorPalabras.que_tratan_de. Si tampoco los hay,
    no queda ninguna evidencia válida y el sistema se abstiene sin llamar al modelo.

    Con todo ello, el padre esperado de las preguntas generadas está entre las evidencias en el 91,1 %;
    con cuatro por significado y nada más, en el 80,6 % (comparar_busqueda.py).
    """
    modelo, conocimiento, _, padres = recursos()
    consultas = [pregunta]
    if len(comparados) == 2:
        consultas = [" ".join(re.sub(rf"(?<!\d){otro}(?!\d)", " ", pregunta).split()) for otro in reversed(comparados)]
    hallados, de_las_consultas = {}, vectores.vectorizar(modelo, consultas)
    for consulta, vector in zip(consultas, de_las_consultas):
        anios = re.findall(ANIO, consulta)
        candidatos = vectores.buscar_padres(conocimiento, vector, CANDIDATOS)
        # sort es estable: dentro de cada grupo se conserva el orden por similitud
        candidatos.sort(key=lambda hallado: not menciona(padres[hallado[0]], anios))
        for id_padre, similitud, metadatos in repartir(candidatos, lambda hallado: padres[hallado[0]]["url"], K // len(consultas)):
            if similitud > hallados.get(id_padre, (0, None))[0]:
                hallados[id_padre] = (similitud, metadatos["n_hija"])
    evidencias = [{"similitud": round(similitud, 3), "n_hija": n_hija, "padre": padres[id_padre], "por_palabras": False}
                  for id_padre, (similitud, n_hija) in sorted(hallados.items(), key=lambda par: -par[1][0])]
    for evidencia in evidencias:
        evidencia["valida"] = evidencia["similitud"] >= prompts.UMBRAL_SIMILITUD
    validas = sum(evidencia["valida"] for evidencia in evidencias)
    indice, numerados = indice_de_palabras()
    if validas:
        otros, cuantos = indice.mejores(pregunta, CANDIDATOS), 1
    else:
        otros, cuantos = indice.que_tratan_de(pregunta, de_que_trata(pregunta), CANDIDATOS), K
    anios = re.findall(ANIO, pregunta)
    otros = [numerados[i] for i in otros if not validas or numerados[i]["id_padre"] not in hallados]
    de_palabras = []
    for padre in sorted(otros, key=lambda padre: not menciona(padre, anios))[:cuantos]:
        similitud = max(vectores.similitud_de(conocimiento, vector, padre["id_padre"]) for vector in de_las_consultas)
        hijas = troceado.formar_hijas(padre)
        n_hija = hijas[indice.mejor_trozo(pregunta, [hija["texto"] for hija in hijas])]["n_hija"]
        de_palabras.append({"similitud": round(similitud, 3), "n_hija": n_hija, "padre": padre,
                            "por_palabras": True, "valida": True})
    # Un padre que no llegaba al mínimo y ahora vale por sus palabras no se enseña dos veces.
    ahora_valen = {evidencia["padre"]["id_padre"] for evidencia in de_palabras}
    evidencias = [evidencia for evidencia in evidencias if evidencia["padre"]["id_padre"] not in ahora_valen]
    evidencias[validas:validas] = de_palabras
    return [{"n": n, **evidencia} for n, evidencia in enumerate(evidencias, start=1)]


def lugar_de(padre):
    """Dónde está un padre dentro de su documento: la sección y, en un PDF, las páginas."""
    if "pageid" in padre:
        return padre["seccion"]
    lugar = padre["seccion"] or "sin título de sección"
    if padre.get("pagina_inicial"):
        primera, ultima = padre["pagina_inicial"], padre["pagina_final"]
        lugar += f", p. {primera}" if primera == ultima else f", pp. {primera}–{ultima}"
    return lugar


def procedencia_de(padre):
    """Quién publica un padre, qué revisión es (en Wikipedia) y cuándo se extrajo."""
    extraido = f"extraído el {padre['fecha_extraccion'][:10]}"
    if "pageid" in padre:
        return f"Wikipedia en {'inglés' if padre['idioma'] == 'en' else 'español'}, revisión {padre['revid']}, {extraido}"
    return f"{padre['autor']}, {extraido}"


def referencia(evidencia):
    """Línea de «Referencias:» de un padre: título, sección, URL, revisión y fecha de extracción."""
    padre = evidencia["padre"]
    return f"[{evidencia['n']}] {padre['titulo']} — {lugar_de(padre)} — {padre['url']} ({procedencia_de(padre)})"


def pedir(prompt, modelo, traza=None):
    """El texto que un modelo devuelve para un prompt.

    Si se da «traza» (un diccionario), apunta en ella lo que ha consumido la llamada: tokens de
    entrada y de salida y, en un modelo de la API, si se ha servido en modo rápido (cuesta el doble).
    """
    if clio.es_de_claude(modelo):
        # En estos modelos la temperatura no se puede fijar: la regla de 0.1 solo vale para Ollama.
        cliente = clio.cliente_claude()
        pedido = {"model": modelo, "max_tokens": clio.MAX_SALIDA_CLAUDE, "messages": [{"role": "user", "content": prompt}],
                  "output_config": {"effort": ESFUERZO}}
        rapido = {"speed": VELOCIDAD} if VELOCIDAD and modelo in CON_MODO_RAPIDO else {}
        with clio.avisos_de_claude():
            try:
                mensaje = cliente.messages.create(**pedido, **rapido)
            except Exception as error:
                # El modo rápido tiene su propio límite de peticiones: si se alcanza (error 429), se pide a velocidad normal.
                if not rapido or getattr(error, "status_code", None) != 429:
                    raise
                mensaje, rapido = cliente.messages.create(**pedido), {}
        texto, pega, consumo = clio.leer_mensaje(mensaje)
        consumo = {"tokens_prompt": consumo["tokens_prompt"], "tokens_salida": consumo["tokens_salida"],
                   "rapido": bool(rapido)}
    else:
        respuesta = ollama.chat(model=modelo, messages=[{"role": "user", "content": prompt}], think=False,
                                options={"temperature": prompts.TEMPERATURA, "seed": clio.SEMILLA,
                                         "num_ctx": CONTEXTO, "num_predict": MAX_SALIDA},
                                keep_alive=clio.EN_MEMORIA)
        texto = respuesta["message"]["content"]
        pega = None if respuesta.get("done_reason") == "stop" else f"respuesta cortada ({respuesta.get('done_reason')})"
        consumo = {"tokens_prompt": respuesta.get("prompt_eval_count"), "tokens_salida": respuesta.get("eval_count"),
                   "rapido": False}
    if traza is not None:
        traza.update(consumo)
    if pega:
        raise clio.RespuestaInvalida(pega)
    return texto.strip()


MILES_CON_ESPACIO = re.compile(r"(?<=\d)[\s\u00a0\u202f](?=\d{3}(?!\d))")


def digitos_de(texto):
    """Las cifras de un texto, solo con sus dígitos: «12 400», «12.400» y «12,400» son la misma."""
    return {re.sub(r"\D", "", cifra) for cifra in clio.NUMERO.findall(MILES_CON_ESPACIO.sub("", texto)) if len(cifra) > 1}


# Exponente de la palabra que sigue a una cifra. «Billion» no es «billón»: son mil millones.
ESCALAS = {"mil": 3, "thousand": 3, "millon": 6, "millones": 6, "million": 6, "mil millones": 9, "millardos": 9,
           "billion": 9, "bn": 9, "billon": 12, "billones": 12, "millones de millones": 12, "trillion": 12, "tn": 12}
CANTIDAD = re.compile(rf"({clio.NUMERO.pattern})(?:[\s-]*({'|'.join(sorted(ESCALAS, key=len, reverse=True))})\b)?")
# «Entre 260.000 y 270.000 millones», «€260 to €270 billion»: la primera cifra lleva la escala de la segunda.
ENTRE_DOS = re.compile(r"\s*(?:[-–—]|y|e|a|o|u|and|to|or)\s*(?:[a-z]{0,3}[$€£]\s*)?")


def lecturas_de(cifra):
    """Los números que puede ser una cifra escrita: «1.100» es 1100 en español y 1,1 en inglés."""
    separadores, grupos = re.findall(r"[.,]", cifra), re.split(r"[.,]", cifra)
    entero, decimal = Decimal("".join(grupos)), Decimal("".join(grupos[:-1]) + "." + grupos[-1]) if separadores else None
    if not separadores or len(separadores) > 1 and len(set(separadores)) == 1:     # «12400» o «1.675.615»
        return {entero}
    if len(separadores) > 1 or len(grupos[-1]) != 3:                               # «8.438,7» o «6.7»
        return {decimal}
    return {entero, decimal}


def cantidades_de(texto):
    """Las cifras de un texto con su escala: lista de (cómo está escrita, dígitos, exponentes, valores).

    El valor es la cifra por 10 elevado al exponente de su palabra de escala (0 si no lleva ninguna).
    """
    texto = MILES_CON_ESPACIO.sub("", texto)
    plano = sin_acentos(texto).lower()
    cantidades, siguiente = [], None
    for hallado in reversed(list(CANTIDAD.finditer(plano))):     # del final al principio: la escala se hereda hacia atrás
        cifra, escala = hallado.groups()
        exponentes = {ESCALAS[escala] if escala else 0}
        heredada = not escala and siguiente and siguiente[1] and ENTRE_DOS.fullmatch(plano, hallado.end(), siguiente[0])
        if heredada:
            exponentes.add(siguiente[1])
        siguiente = (hallado.start(), ESCALAS[escala] if escala else siguiente[1] if heredada else 0)
        cantidades.append((texto[hallado.start():hallado.end()], re.sub(r"\D", "", cifra), exponentes,
                           {numero.scaleb(exponente) for numero in lecturas_de(cifra) for exponente in exponentes}))
    return cantidades


def cifras_ajenas(frase, fuente):
    """Las cifras de una frase que no están en el texto de su fuente, tal como la frase las escribe.

    - Si la fuente trae esos dígitos con una escala, tiene que ser la misma: «6.7 billion» no es «6.7 billones».
    - Si no, vale la que tiene el mismo valor («£1.1 billion» y «1.100 millones de libras») o, donde la
      fuente no le pone escala al lado (una tabla «en millones»), los mismos dígitos.
    - Una cifra de un solo dígito solo se mira en el primer caso: los textos la escriben a menudo con letra.
    """
    valores, exponentes = set(), {}      # exponentes: dígitos → escalas con que los escribe la fuente
    for _, digitos, suyos, sus_valores in cantidades_de(fuente):
        valores |= sus_valores
        exponentes.setdefault(digitos, set()).update(suyos)
    ajenas = []
    for escrita, digitos, suyos, sus_valores in cantidades_de(frase):
        escalas = exponentes.get(digitos, set()) - {0}
        if suyos != {0} and escalas:
            ajena = not suyos & escalas
        else:
            ajena = len(digitos) > 1 and digitos not in exponentes and not sus_valores & valores
        if ajena:
            ajenas.append(escrita)
    return sorted(ajenas)


def cierra_frase(tramo):
    """¿El tramo acaba una frase? «… [3].» y «… . [3]» sí; «… [3],» y «… [3]» no."""
    return tramo.rstrip().endswith(".") or CITA.sub("", tramo).rstrip().endswith((".", "!", "?"))


def pega_de(frase, padres, pregunta):
    """Por qué no se puede comprobar una frase citada, o «» si se puede."""
    numeros = {int(n) for n in CITA.findall(frase)}
    if numeros - set(padres):
        return f"cita una evidencia que no existe: {sorted(numeros - set(padres))}"
    fuente = " ".join(prompts.cabecera(padres[n]) + " " + padres[n]["texto"] for n in numeros)
    # Los años de la pregunta sí valen: «en 1933» puede venir de ella.
    ajenas = cifras_ajenas(CITA.sub(" ", frase), fuente + " " + pregunta)
    return f"cifras que no están en la evidencia citada: {', '.join(ajenas)}" if ajenas else ""


# Palabras con las que se enlaza o se presenta y que por sí solas no cuentan ningún hecho:
# una frase sin cita puede usarlas (ver es_de_enlace).
DE_ENLACE = frozenset(sin_acentos("""
    para como pero este esta estos estas entre sobre desde hasta también además porque cuando donde mientras aunque sino
    tras ante bajo cada todo toda todos todas otro otra otros otras mismo misma mismos mismas mucho mucha muchos muchas
    poco pocos varios varias algún alguna algunos algunas cual cuales quien quienes cuyo cuya esto esos esas ello ellos
    ellas aquel aquella aquellos sido fueron eran estar estaba estaban haber había habían hubo tiene tienen tuvo tuvieron
    puede pueden pudo pudieron hacer hizo hicieron según durante mediante contra hacia menos tanto solo luego entonces
    pues dicho dicha dichos lugar parte forma manera modo caso tales debido respecto frente junto antes después ahora
    siempre nunca aquí allí siendo unos unas
    causa causas factor factores consecuencia consecuencias efecto efectos medida medidas característica características
    aspecto aspectos razón razones motivo motivos punto puntos elemento elementos hechos cuestión cuestiones
    principal principales siguiente siguientes diversos diversas distintos distintas importante importantes general
    primer primero primera segundo segunda tercer tercero tercera último última finalmente resumen resumir resume
    conjunto continuación ejemplo concreto decir embargo consiguiente contexto ámbito términos serie situación proceso
    incluye incluyen destaca destacan existe existen
""").lower().split())


def palabras_de(texto):
    """Las palabras de un texto, sin tildes y en minúsculas (las citas no cuentan)."""
    return re.findall(r"[^\W\d_]+", sin_acentos(CITA.sub(" ", texto)).lower())


def ya_dicha(palabra, dichas):
    """¿Está la palabra, o una de su familia («económica», «económico»), entre las ya dichas? Se compara el principio."""
    return any(palabra[:corte] == otra[:corte] for otra in dichas for corte in [max(5, min(len(palabra), len(otra)) - 2)])


def novedades(frase, dichas):
    """Lo que una frase trae y no está en «dichas»: (nombres propios, palabras con contenido)."""
    # La primera palabra lleva mayúscula por abrir la frase: no se mira como nombre propio.
    nombres = [palabra for palabra in re.findall(r"[^\W\d_]+", CITA.sub(" ", frase))[1:]
               if palabra[0].isupper() and not ya_dicha(sin_acentos(palabra).lower(), dichas)]
    nuevas = [palabra for palabra in palabras_de(frase)
              if len(palabra) >= 4 and palabra not in DE_ENLACE and not ya_dicha(palabra, dichas)]
    return nombres, nuevas


def es_de_enlace(frase, dichas, pregunta):
    """¿Una frase sin cita solo presenta o enlaza lo que la respuesta ya dice con cita?

    Los hechos llevan cita; las frases de enlace, no. El programa no entiende la frase: mira si trae
    algo que no esté ya dicho. No puede tener cifras (salvo las de la pregunta) ni nombres propios
    nuevos, y todas sus palabras con contenido (4 letras o más, fuera las DE_ENLACE) tienen que estar
    en «dichas»: las palabras de la pregunta y de las frases citadas de la respuesta.
    """
    return not digitos_de(frase) - digitos_de(pregunta) and not any(novedades(frase, dichas))


def habla_de_las_evidencias(trozo, dichas, digitos, sigue):
    """¿El trozo dice algo de las evidencias (qué no traen, con qué cautela leerlas) y no de la historia?

    «digitos»: las cifras que puede llevar, que son las de las evidencias y la pregunta. «sigue»: si
    lo anterior ya hablaba de las evidencias, y por eso puede faltar el sujeto («Solo recogen…»).
    """
    if digitos_de(trozo) - digitos or re.match(r"\W*(?:según|de acuerdo con)\b", trozo, re.I):
        return False        # «Según las evidencias, el país no…» cuenta un hecho
    if DICE_QUE_FALTA.search(trozo) or NINGUNA_LO_DICE.search(trozo):
        return True
    # En lo demás, lo que se afirma no puede ser la ocasión de contar un hecho sin cita: ni nombres propios
    # que la respuesta no haya citado ya, ni más de PALABRAS_DE_MAS palabras nuevas.
    niega = LAS_FUENTES_NO.search(trozo) or NO_ESTA_EN_ELLAS.search(trozo) or sigue and SIGUE_NEGANDO.search(trozo)
    cautela = CAUTELA.search(trozo)
    if niega:       # «lo presenta como una secuencia y no afirma…»: lo de antes; con «solo recogen…», también lo de después
        afirma = niega["antes"] + (trozo[niega.end():] if niega["niega"].lower() == "solo" else "")
    elif cautela and REMITE.search(trozo):   # «esa fecha no encaja, así que conviene tomarla con cautela»: todo menos la cautela
        afirma = REMITE.sub(" ", CAUTELA.sub(" ", trozo))
    else:
        return False
    # novedades() no mira si la primera palabra es un nombre: si no es la que abre la frase, se le pone otra delante.
    nombres, nuevas = novedades(("" if trozo.startswith(afirma) else "y ") + DICEN.sub(" ", afirma), dichas)
    return not nombres and len(nuevas) <= PALABRAS_DE_MAS


def advertencia_de(frase, dichas, digitos, sigue):
    """Lo que queda de una frase sin cita que habla de las evidencias: entera, o hasta donde empieza a contar algo.

    «Las evidencias no dan cifras, aunque la crisis fue grave» queda en «Las evidencias no dan cifras.»
    Devuelve «» si no es una frase de esas.
    """
    trozos = EXPLICA.split(frase)               # trozo, conector, trozo, conector, trozo…
    # La negación puede venir tras el primer conector: «las evidencias describen esa emisión, pero no afirman…».
    hasta = next((n for n in (1, 3) if n <= len(trozos)
                  and habla_de_las_evidencias("".join(trozos[:n]), dichas, digitos, sigue)), 0)
    if not hasta:
        return ""
    while hasta < len(trozos) and habla_de_las_evidencias(trozos[hasta + 1], dichas, digitos, True):
        hasta += 2
    return frase if hasta >= len(trozos) else "".join(trozos[:hasta]).rstrip(" ,;:") + "."


def abre_diciendo_que_falta(texto):
    """¿La respuesta empieza diciendo que las evidencias no traen lo que se pregunta?

    El prompt pide entonces solo la frase de abstención, pero un modelo puede contarlo con sus palabras y
    seguir con datos parecidos (del paro de 2015 pasa al de 2021). Si lo que falta es solo una parte, el
    prompt pide decirlo al final. «No recogen que Alemania abandonara el euro» es otra cosa: niega lo que la
    pregunta da por hecho, y eso sí es una respuesta.
    """
    primera = ENTRE_FRASES.split(texto.strip(), maxsplit=1)[0]
    hallado = ABRE_NEGANDO.match(primera)
    return bool(hallado) and not re.match(r"\s+que\b", primera[hallado.end():])


def sin_cojas(texto, original, quitado, pregunta):
    """Quita también la frase que remite a otra quitada justo antes: «Según ese texto, …», sin el texto.

    Si lo que señala está en la pregunta («Esta crisis…»), se entiende sin la frase anterior y se queda.
    """
    del_tema = set(palabras_de(pregunta))
    pendientes = [trozo for motivo, trozo in quitado if motivo not in NO_CUENTAN]
    while pendientes:
        trozo = pendientes.pop(0)
        donde = original.find(trozo)
        if donde < 0:
            continue
        siguiente = ENTRE_FRASES.split(re.sub(r"^[\s.\]]+", "", original[donde + len(trozo):]), maxsplit=1)[0].split("\n")[0].strip()
        senala = SENALA.match(siguiente)
        if senala and siguiente in texto and not (senala["que"] and ya_dicha(sin_acentos(senala["que"]).lower(), del_tema)):
            texto = texto.replace(siguiente, "", 1)
            quitado.append((SIN_LO_ANTERIOR, siguiente))
            pendientes.append(siguiente)
    return re.sub(r"\n{3,}", "\n\n", re.sub(r"(?m)^ +| +$", "", re.sub(r"(?<=\S) {2,}", " ", texto))).strip()


def sin_negar_lo_que_hay(texto, conceptos):
    """Quita las frases sin cita que dicen que falta algo que la respuesta sí da. Devuelve (texto, quitado).

    Son dos: la frase de abstención suelta en mitad de una respuesta con citas, y «las evidencias no mencionan
    cuánto cayó el PIB» encima de la cifra que lo dice. «conceptos»: los de las series que van debajo.
    """
    catalogo, quitado, lineas = series.cargar()[0], [], []
    for linea in texto.split("\n"):
        frases = []
        for frase in ENTRE_FRASES.split(linea):
            sobra = False
            if not CITA.search(frase):
                niega = DICE_QUE_FALTA.search(frase) or LAS_FUENTES_NO.search(frase) or NINGUNA_LO_DICE.search(frase)
                nombrados = {catalogo[indicador_id]["concepto"] for indicador_id in series_nombradas(frase)[0]}
                sobra = (frase.strip().rstrip(".") == prompts.MENSAJE_SIN_DATOS.rstrip(".")
                         or bool(niega and conceptos) and bool(nombrados & set(conceptos)))
            if sobra:
                quitado.append((NO_FALTA, frase.strip()))
            else:
                frases.append(frase)
        if frases or not linea:
            lineas.append(" ".join(frases))
    return re.sub(r"\n{3,}", "\n\n", "\n".join(lineas)).strip(), quitado


def comprobar(texto, evidencias, pregunta):
    """Quita de la respuesta del modelo lo que no se puede comprobar. Devuelve (texto, quitado).

    Los hechos llevan cita. La unidad es la frase citada: lo que va desde el final de la frase anterior
    hasta la cita que cierra la frase (una cita vale para todo lo escrito desde la cita anterior de su
    párrafo). Se queda si cita evidencias que existen y todas sus cifras están en ellas. Lo que va
    detrás de la última cita de un párrafo no tiene fuente (salvo los puntos de una lista, a los que les
    vale la cita de la frase que la presenta): de sus frases solo se quedan las de enlace
    (ver es_de_enlace), las que hablan de las evidencias y no de la historia (ver advertencia_de) y el
    encabezado de una lista con algo citado debajo. «quitado»: lista de (motivo, texto).
    """
    padres = {evidencia["n"]: evidencia["padre"] for evidencia in evidencias}
    todas = digitos_de(" ".join(padre["texto"] for padre in padres.values()) + " " + pregunta)
    # Primera pasada. De cada línea: las frases citadas que se pueden comprobar, la frase citada que
    # se queda abierta (sigue después de su última cita) y la cola, que es lo que va sin cita.
    leidas, quitado = [], []
    de_la_lista = ""         # citas de la frase que presenta la lista en la que se está, si las lleva
    for linea in texto.split("\n"):
        if not linea.strip():
            leidas.append(None)
            continue
        if not PUNTO_DE_LISTA.match(linea):
            de_la_lista = ""
        elif de_la_lista and not CITA.search(linea):
            # «Subieron otros impuestos [3]:» y debajo los puntos: la cita de la presentación vale para ellos.
            pega = pega_de(linea + de_la_lista, padres, pregunta)
            if pega:
                quitado.append((pega, linea.strip()))
            leidas.append({"linea": linea, "buenas": [] if pega else [linea], "abierta": "", "cola": ""})
            continue
        # 1. Tramos que acaban en cita, y la cola que queda sin cita.
        tramos, fin = [], 0
        for grupo in GRUPO_DE_CITAS.finditer(linea):
            hasta = grupo.end()
            if ATRIBUYE.match(ENTRE_FRASES.split(linea[fin:grupo.start()])[-1].lstrip()):
                acaba = ENTRE_FRASES.search(linea, hasta)
                acaba = acaba.start() if acaba else len(linea)
                if not CITA.search(linea, hasta, acaba):
                    hasta = acaba                           # «Según [4], …» y ninguna otra cita en la frase
            tramos.append(linea[fin:hasta])
            fin = hasta
        cola = linea[fin:].strip()
        if tramos and cola and not re.search(r"\w", cola):
            tramos[-1], cola = tramos[-1] + cola, ""        # un paréntesis o un punto sueltos no son una frase
        # 2. Los tramos se juntan en frases: una frase llega hasta el tramo que la cierra.
        frases, abierta = [], []
        for tramo in tramos:
            abierta.append(tramo)
            if cierra_frase(tramo):
                frases.append("".join(abierta))
                abierta = []
        abierta = "".join(abierta)
        if abierta and not cola:
            frases, abierta = frases + [abierta], ""        # el párrafo acaba en una cita sin punto
        # 3. Cada frase citada: evidencias que existen y cifras que están en ellas.
        buenas = []
        for frase in frases:
            pega = pega_de(frase, padres, pregunta)
            if pega:
                quitado.append((pega, frase.strip()))
            else:
                buenas.append(frase)
        leidas.append({"linea": linea, "buenas": buenas, "abierta": abierta, "cola": cola})
        if linea.rstrip().endswith(":") and not PUNTO_DE_LISTA.match(linea) and buenas and not cola:
            de_la_lista = "".join(GRUPO_DE_CITAS.findall(buenas[-1])[-1:])
    # Lo que la respuesta dice con cita, más la pregunta: de ahí no puede salirse una frase de enlace.
    dichas = set(palabras_de(" ".join([pregunta] + [frase for leida in leidas if leida
                                                    for frase in leida["buenas"] + [leida["abierta"]]])))
    # Segunda pasada. De cada línea: (lo que queda, clase, si es un punto de lista, si va pegada a la anterior).
    lineas = []
    for leida in leidas:
        if leida is None:
            lineas.append(("", "blanco", False, False))
            continue
        linea, buenas, abierta = leida["linea"], leida["buenas"], leida["abierta"]
        # 4. Las frases de la cola, una a una: la que habla de las evidencias, el encabezado, la de enlace o un dato sin fuente.
        sueltas = [frase for frase in ENTRE_FRASES.split(leida["cola"]) if frase]
        tipos = []
        for i, frase in enumerate(sueltas):
            advertencia = advertencia_de(frase, dichas, todas, sigue=bool(tipos) and tipos[-1][1] == "falta")
            if advertencia:
                tipos.append((advertencia, "falta"))
            elif i == len(sueltas) - 1 and frase.endswith(":") and not digitos_de(frase) - digitos_de(pregunta):
                tipos.append((frase, "encabezado"))      # puede ir solo en su línea o al final de un párrafo
            else:
                tipos.append((frase, "enlace" if es_de_enlace(frase, dichas, pregunta) else ""))
        if abierta:
            # La cola empieza acabando una frase citada: si ese final no se sostiene, la frase se va entera.
            final, tipo = tipos[0]
            pega = pega_de(abierta, padres, pregunta) if tipo else "sin cita"
            if not pega:
                buenas = buenas + [abierta]
            elif tipo in ("falta", "encabezado"):
                quitado.append((pega, abierta.strip()))
            else:
                quitado.append((pega, f"{abierta} {final}".strip()))
                tipos = tipos[1:]
        quitado += [("sin cita", frase) for frase, tipo in tipos if not tipo]
        encabezado = next((frase for frase, tipo in tipos if tipo == "encabezado"), "")
        sin_cita = " ".join(frase for frase, tipo in tipos if tipo in ("falta", "enlace"))
        resto = " ".join(filter(None, ["".join(buenas).strip(), sin_cita]))
        marca = PUNTO_DE_LISTA.match(linea)
        if marca and buenas and not PUNTO_DE_LISTA.match(resto):
            resto = marca.group() + resto               # se quitó la primera frase de un punto de lista
        if resto or not encabezado:
            lineas.append((resto, ("texto" if buenas else "enlace") if resto else "quitada", bool(marca), False))
        if encabezado:
            lineas.append((encabezado, "encabezado", False, bool(resto)))
    # Un encabezado solo se queda si de lo que presenta (los puntos de lista que lo siguen o,
    # si no hay lista, la línea siguiente) queda algo con cita.
    final = []
    for i, (linea, clase, _, pegada) in enumerate(lineas):
        if clase == "encabezado":
            debajo = [(otra, punto) for _, otra, punto, _ in lineas[i + 1:] if otra != "blanco"]
            puntos = [otra for otra, punto in debajo[:next((j for j, (_, punto) in enumerate(debajo) if not punto), len(debajo))]]
            if "texto" not in (puntos or [otra for otra, _ in debajo[:1]]):
                quitado.append((SIN_PUNTOS_DEBAJO, linea))
                continue
        if clase == "quitada":
            continue
        if pegada and final:
            final[-1] += " " + linea                    # el encabezado que cerraba un párrafo sigue en su sitio
        else:
            final.append(linea)
    if not any(clase == "texto" for _, clase, _, _ in lineas):
        return "", quitado            # no queda ninguna frase con cita: no hay nada que entregar
    return re.sub(r"\n{3,}", "\n\n", "\n".join(final)).strip(), quitado


def se_abstiene(texto):
    """¿Lo que devuelve el modelo es la abstención? Empieza por la frase y no cita nada, o no dice nada más.

    «No dispongo de evidencia suficiente para responder sobre el precio de X [2].» es una abstención con
    una cita puesta. Si detrás de la frase viene otra con su cita, es una respuesta parcial y sigue adelante.
    """
    limpio = texto.strip(" \n\t\"'«»“”*_")
    if not limpio.lower().startswith(prompts.MENSAJE_SIN_DATOS.rstrip(".").lower()):
        return False
    return not CITA.search(limpio) or not re.search(r"[.!?:]\s+\S", CITA.sub("", limpio).rstrip())


def redactar(pregunta, evidencias, modelo, nota="", traza=None, conceptos=()):
    """Respuesta del modelo con las evidencias: (texto comprobado, números citados, lo quitado).

    Texto vacío = abstención. «nota» es una frase del sistema que se pone detrás de la pregunta
    (ver prompts.NOTA_MIXTA) y «conceptos», los de las series que la respuesta lleva debajo. Si se da «traza» (un diccionario), quedan en ella el prompt exacto que
    se envía («prompt»), lo que el modelo devuelve antes de comprobarlo («crudo»), los segundos de la
    llamada y lo que `pedir` apunta del consumo.
    """
    traza = {} if traza is None else traza
    bloques = "\n\n".join(f"[{evidencia['n']}] {prompts.cabecera(evidencia['padre'])}\n{evidencia['padre']['texto']}"
                          for evidencia in evidencias)
    traza["prompt"] = prompts.PROMPT_RESPONDER.format(mensaje_sin_datos=prompts.MENSAJE_SIN_DATOS, evidencias=bloques,
                                                      aviso_escalas=prompts.aviso_escalas(bloques),
                                                      pregunta=f"{pregunta}\n{nota}".strip())
    inicio = time.perf_counter()
    try:
        texto = traza["crudo"] = pedir(traza["prompt"], modelo, traza)
    finally:
        traza["segundos"] = round(time.perf_counter() - inicio, 1)   # también si la respuesta no vale
    if se_abstiene(texto) or abre_diciendo_que_falta(texto):
        return "", [], []
    # Si el modelo añade su propia lista de referencias a pesar del prompt, se corta: la escribe el código.
    texto = re.split(r"\n\W*Referencias\W*\n", texto + "\n", maxsplit=1, flags=re.I)[0].strip()
    original = texto
    texto, quitado = comprobar(texto, evidencias, pregunta)
    texto = sin_cojas(texto, original, quitado, pregunta)
    texto, negadas = sin_negar_lo_que_hay(texto, conceptos)
    quitado += negadas
    if not CITA.search(texto):
        return "", [], quitado
    return texto, sorted({int(n) for n in CITA.findall(texto)}), quitado


# ---------------------------------------------------------------- 4. Responder

def responder(pregunta, modelo=MODELO, avisar=None):
    """Responde una pregunta. Devuelve un diccionario con «respuesta» (el texto completo) y cómo se llegó a ella.

    «avisar», si se da, es una función a la que se llama en cada etapa con su nombre y sus datos
    (lectura, buscando, evidencias, redactando, comprobada, cifras): quien pregunta puede enseñar
    por dónde va la respuesta mientras espera. No cambia nada de lo que se responde.
    """
    avisar = avisar or (lambda etapa, **datos: None)
    inicio = time.perf_counter()
    lectura = interpretar(pregunta)
    avisar("lectura", tipo=lectura["pide"])
    # «citadas»: números de las evidencias que la respuesta cita; «tablas»: las de las cifras, por celdas;
    # «llamada»: lo que se envió al modelo, lo que devolvió y lo que consumió (None si no se llamó a ninguno).
    resultado = {"lectura": lectura, "evidencias": [], "citadas": [], "tablas": [], "avisos": [], "motivo": "",
                 "modelo": None, "llamada": None}
    partes, referencias, validas = [], [], []
    compara = bool(COMPARA.search(lectura["pregunta"]))
    # «Compara 1929 y 2008» no nombra ninguna serie: salvo que una se reconozca con claridad, la de por defecto.
    sin_serie = not lectura["nombradas"] and lectura["parecido"] < (SERIE_CLARA if compara else UMBRAL_SERIE)
    concepto = CONCEPTO_POR_DEFECTO if sin_serie else None

    lineas, sin_dato, de_crisis = [], "", None
    if lectura["tipo"] == "cuantitativa":
        lineas, notas, suyas, sin_dato = cifras_pedidas(lectura, concepto=concepto, tablas=resultado["tablas"])
        avisar("cifras", con_dato=bool(lineas))

    # Los documentos se miran si la pregunta no es solo de cifras o si las series no tienen la cifra pedida:
    # la inflación alemana de 1923 no está en ninguna serie (empiezan en 1960), pero sí en los textos.
    if lectura["tipo"] != "cuantitativa" or not lineas:
        comparados = lectura["anios"] if compara and not lectura["rango"] else ()
        avisar("buscando")
        evidencias = resultado["evidencias"] = recuperar(lectura["pregunta"], comparados)
        # Primera capa de la abstención: si ningún padre se parece ni habla del nombre por el que se pregunta,
        # no se llama al modelo.
        validas = [evidencia for evidencia in evidencias if evidencia["valida"]]
        por_palabras = sum(evidencia["por_palabras"] for evidencia in evidencias)
        avisar("evidencias", validas=len(validas) - por_palabras, por_palabras=por_palabras,
               mejor=max((evidencia["similitud"] for evidencia in evidencias), default=0), minimo=prompts.UMBRAL_SIMILITUD)
        if validas:
            resultado["modelo"] = modelo
            resultado["llamada"] = {"modelo": modelo}
            avisar("redactando", modelo=modelo, evidencias=len(validas))
            try:
                # Las cifras que irán debajo se calculan antes, para que el modelo sepa que van aparte (no cuáles
                # son) y no diga que faltan.
                nota, debajo = "", []
                if lectura["tipo"] == "mixta":
                    debajo = cifras_pedidas(lectura, concepto=concepto)[2]
                    nota = prompts.NOTA_MIXTA if debajo else ""
                elif lectura["tipo"] == "cualitativa":
                    # A la explicación de una crisis la acompaña lo que midieron las series.
                    de_crisis = cifras_de_crisis(lectura, primera_referencia=len(validas) + 1)
                    nota, debajo = prompts.NOTA_DE_CRISIS if de_crisis[0] else "", de_crisis[2]
                texto, citadas, quitado = redactar(lectura["pregunta"], validas, modelo, nota, resultado["llamada"],
                                                   conceptos_de(debajo))
                resultado["avisos"] = [f"quitado ({motivo}): «{trozo}»" for motivo, trozo in quitado]
            except clio.RespuestaInvalida as error:
                # Una respuesta cortada o rechazada no se entrega a medias.
                texto, citadas, quitado, resultado["avisos"] = "", [], [], [f"respuesta no válida del modelo: {error}"]
            frases = sum(motivo not in NO_CUENTAN for motivo, _ in quitado)
            avisar("comprobada", responde=bool(texto), quitadas=frases)
            if texto:
                partes.append(texto)
                resultado["citadas"] = citadas
                if frases:
                    # Lo que no se puede comprobar no se entrega, y se dice.
                    partes.append(NOTA_DE_QUITADO.format(cuantas="una frase" if frases == 1 else f"{frases} frases",
                                                         podia="podía" if frases == 1 else "podían"))
                referencias += [referencia(evidencia) for evidencia in validas if evidencia["n"] in citadas]
            elif quitado:
                resultado["avisos"].append("no queda ninguna frase con una cita comprobable: respuesta descartada")
                resultado["motivo"] = "El modelo respondió, pero ninguna de sus frases llevaba una cita que se pudiera comprobar."
            else:
                resultado["motivo"] = "El modelo no encontró la respuesta en los documentos recuperados."
        else:
            mejor = evidencias[0]["similitud"] if evidencias else 0
            con_coma = lambda numero: f"{numero:.2f}".replace(".", ",")  # noqa: E731
            resultado["motivo"] = (f"El documento más parecido tiene similitud {con_coma(mejor)} y el mínimo es "
                                   f"{con_coma(prompts.UMBRAL_SIMILITUD)}.")

    if lectura["tipo"] == "mixta":
        # Las referencias de las series se numeran detrás de las de los documentos.
        lineas, notas, suyas, sin_dato = cifras_pedidas(lectura, primera_referencia=len(validas) + 1, concepto=concepto,
                                                        tablas=resultado["tablas"])
        avisar("cifras", con_dato=bool(lineas))
    elif partes and de_crisis and de_crisis[0]:
        # Si los documentos no responden, los cálculos tampoco salen: acompañan a una explicación.
        lineas, notas, suyas = de_crisis
        avisar("cifras", con_dato=True)

    if lineas:
        if not partes and lectura["tipo"] == "mixta" and pide_contexto(lectura["pregunta"]):
            # Se pedía contexto y la parte de documentos se abstiene; la de cifras responde.
            partes.append(f"Contexto histórico: {prompts.MENSAJE_SIN_DATOS}")
        partes.append("\n".join(["Cifras (leídas de las series y calculadas por el programa, no por el modelo):"]
                                + lineas + (["", "Notas y limitaciones:"] + notas if notas else [])))
        referencias += suyas
    elif sin_dato:
        if partes:
            # Responden los documentos lo que las series no tienen: hay que decirlo, no es una cifra de las series.
            partes.append(f"Nota: lo anterior sale de los documentos citados, no de las series estadísticas. {sin_dato}")
        resultado["motivo"] = " ".join(filter(None, [resultado["motivo"], sin_dato]))

    if partes:
        resultado["respuesta"] = "\n\n".join(partes + ["Referencias:\n" + "\n".join(referencias)])
    else:
        resultado["respuesta"] = prompts.MENSAJE_SIN_DATOS
    resultado["abstencion"] = not partes
    resultado["segundos"] = round(time.perf_counter() - inicio, 1)
    return resultado
