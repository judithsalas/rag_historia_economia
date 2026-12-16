"""Troceado del texto de Wikipedia: del bruto a secciones, padres e hijas.

Las funciones no usan la red: leen lo que ya está en data/raw/wikipedia/.

Uso, para mirar un artículo ya descargado:
    python src/troceado.py <pageid>           secciones y resumen
    python src/troceado.py <pageid> padres    tabla de padres
    python src/troceado.py <pageid> <n>       el padre número n, entero, con sus hijas
"""

import csv
import hashlib
import json
import math
import re
import sys
from collections import Counter
from pathlib import Path

from prompts import SECCIONES_DESCARTADAS

RAIZ = Path(__file__).resolve().parent.parent
BRUTOS = RAIZ / "data" / "raw" / "wikipedia"
INVENTARIO = RAIZ / "data" / "catalog" / "documentos.csv"

MAX_PADRE = 400  # palabras de un padre: es lo que lee Clío y lo que se cita
MIN_COLA = 100   # un último padre más corto que esto recibe un párrafo del anterior
# Tamaño de las hijas: el que mejor recupera de los medidos (evaluation/comparacion_hijas.csv).
# La guía pone 75 y 60 como ejemplo; con 30 palabras y el título delante, ninguna hija pasa
# de los 128 tokens que lee el modelo de embeddings.
VENTANA = 30     # palabras de una hija
PASO = 24        # cada hija empieza 24 palabras después de la anterior: se solapan 6
LARGO_ID = 16    # caracteres del hash que forman el id: 64 bits
IDIOMAS = ("es", "en")  # Wikipedias cuyos títulos de sección se han revisado
# Datos de un artículo que, con la sección y el número de padre, forman el id de un padre.
# Otro tipo de documento da los suyos (ver 1_extraer_documentos.py).
IDENTIDAD_WIKIPEDIA = ("pageid", "revid")
PARA_CITAR_WIKIPEDIA = ("titulo", "url", "revid", "fecha_revision", "fecha_extraccion", "seccion")

INTRODUCCION = "Introducción"  # nombre para el texto que va antes del primer título
# Un título de sección es una línea como «== Causas ==»; con === es una subsección
CABECERA = re.compile(r"(={2,})\s*(.+?)\s*\1")
# Caracteres que no se ven y se quitan: espacio de ancho cero y separador invisible
INVISIBLES = "​⁣"
TABLA_INVISIBLES = str.maketrans("", "", INVISIBLES)
# Final de frase: punto, interrogación o exclamación (con comilla de cierre o sin ella),
# espacios y una mayúscula, cifra o signo de apertura. Solo se usa para partir párrafos largos.
FIN_FRASE = re.compile(r'(?:(?<=[.!?…])|(?<=[.!?…][»”"])) +(?=[A-ZÁÉÍÓÚÑ¿¡«“"\d])')


# ---------- Del bruto a secciones y párrafos ----------

def leer_articulo(pageid):
    """Lee data/raw/wikipedia/<pageid>.json y devuelve los datos que acompañan a cada fragmento."""
    datos = json.loads((BRUTOS / f"{pageid}.json").read_text(encoding="utf-8"))
    pagina = datos["query"]["pages"][0]
    return {
        "pageid": pagina["pageid"],
        "revid": pagina["revisions"][0]["revid"],
        "titulo": pagina["title"],
        "idioma": pagina["pagelanguage"],  # lo dice la propia Wikipedia: "es" o "en"
        "url": pagina["fullurl"],
        "fecha_revision": pagina["revisions"][0]["timestamp"],
        "fecha_extraccion": datos["curtimestamp"],
        "texto": pagina["extract"],
    }


def temas_del_inventario():
    """Devuelve {pageid: [temas]} con los artículos de Wikipedia del inventario."""
    with INVENTARIO.open(encoding="utf-8-sig", newline="") as archivo:
        return {fila["pageid"]: fila["temas"].split("|") for fila in csv.DictReader(archivo)
                if fila["tipo"] == "wikipedia"}


def limpiar(linea):
    """Quita los caracteres invisibles y los espacios de los extremos. Nada más."""
    return linea.translate(TABLA_INVISIBLES).strip()


def contar_palabras(textos):
    """Palabras de una serie de textos, separando por espacios."""
    return sum(len(texto.split()) for texto in textos)


def partir_en_secciones(texto):
    """Recorre el texto línea a línea y devuelve todas las secciones, en orden.

    Cada sección es {"n_seccion", "ruta", "parrafos"}: la posición de su sección principal
    (0 es la introducción), los títulos desde el nivel 2 y sus líneas de texto.
    """
    secciones, n_seccion, ruta, parrafos = [], 0, [INTRODUCCION], []
    for linea in texto.split("\n"):
        linea = limpiar(linea)
        cabecera = CABECERA.fullmatch(linea)
        if cabecera:
            secciones.append({"n_seccion": n_seccion, "ruta": ruta, "parrafos": parrafos})
            profundidad = len(cabecera.group(1)) - 1  # == es 1, === es 2, ==== es 3
            if profundidad == 1:
                n_seccion += 1                        # empieza otra sección principal
            ruta, parrafos = ruta[:profundidad - 1] + [cabecera.group(2)], []
        elif linea:
            parrafos.append(linea)
    secciones.append({"n_seccion": n_seccion, "ruta": ruta, "parrafos": parrafos})
    return secciones


def destino(seccion):
    """Qué se hace con una sección: "descartada", "sin texto" o "útil"."""
    if seccion["ruta"][0] in SECCIONES_DESCARTADAS:
        return "descartada"  # manda el título de nivel 2: arrastra a sus subsecciones
    if not seccion["parrafos"]:
        return "sin texto"   # solo título: su texto está en subsecciones o era una tabla
    return "útil"


def secciones_utiles(texto):
    """Las secciones con las que se forman los padres."""
    return [seccion for seccion in partir_en_secciones(texto) if destino(seccion) == "útil"]


# ---------- De secciones a padres ----------

def partir_parrafo(texto):
    """Un párrafo de n > 400 palabras se parte en k = ⌈n/400⌉ trozos parecidos, por finales de frase."""
    n = len(texto.split())
    if n <= MAX_PADRE:
        return [texto]
    k = math.ceil(n / MAX_PADRE)
    # Cortes posibles: (palabras que quedan a la izquierda, dónde empieza y dónde acaba el hueco)
    cortes = [(len(texto[:m.start()].split()), m.start(), m.end()) for m in FIN_FRASE.finditer(texto)]
    elegidos = set()
    for j in range(1, k):  # el corte j, lo más cerca posible de la palabra j·n/k
        libres = [corte for corte in cortes if corte not in elegidos]
        if libres:
            elegidos.add(min(libres, key=lambda corte: abs(corte[0] - j * n / k)))
    if not elegidos:       # sin ningún final de frase: no queda otra que cortar por palabras
        palabras, tamano = texto.split(), math.ceil(n / k)
        return [" ".join(palabras[i:i + tamano]) for i in range(0, n, tamano)]
    trozos, inicio = [], 0
    for _, empieza, acaba in sorted(elegidos):
        trozos.append(texto[inicio:empieza])
        inicio = acaba
    trozos.append(texto[inicio:])
    return [parte for trozo in trozos for parte in partir_parrafo(trozo)]  # por si alguno aún se pasa


def unidades_de(secciones):
    """Convierte las secciones de una sección principal en unidades que no se parten: sus párrafos.

    El título de cada subsección va en una línea propia delante de su primer párrafo.
    """
    unidades = []
    for seccion in secciones:
        subseccion = " > ".join(seccion["ruta"][1:])
        for i, parrafo in enumerate(seccion["parrafos"]):
            if i == 0 and subseccion:
                parrafo = seccion["ruta"][-1] + "\n" + parrafo
            trozos = partir_parrafo(parrafo)
            if len(trozos) > 1:
                tamanos = " + ".join(str(len(trozo.split())) for trozo in trozos)
                print(f"  aviso: párrafo de {len(parrafo.split())} palabras partido en {tamanos}"
                      f" («{' > '.join(seccion['ruta'])}»)")
            unidades += [{"subseccion": subseccion, "texto": trozo} for trozo in trozos]
    return unidades


def empaquetar(unidades):
    """Junta unidades seguidas en paquetes de hasta 400 palabras y equilibra la cola."""
    palabras = lambda grupo: contar_palabras(unidad["texto"] for unidad in grupo)  # noqa: E731
    paquetes, actual = [], []
    for unidad in unidades:
        if actual and palabras(actual) + palabras([unidad]) > MAX_PADRE:
            paquetes.append(actual)  # la siguiente ya no cabe: se cierra el paquete
            actual = []
        actual.append(unidad)
    if actual:
        paquetes.append(actual)
    # Si el último queda corto, recibe el último párrafo del anterior, siempre que quepa
    # y que el anterior no se quede corto a su vez
    while (len(paquetes) > 1 and palabras(paquetes[-1]) < MIN_COLA
           and palabras(paquetes[-2][:-1]) >= MIN_COLA
           and palabras(paquetes[-1]) + palabras(paquetes[-2][-1:]) <= MAX_PADRE):
        paquetes[-1].insert(0, paquetes[-2].pop())
    return paquetes


def crear_id(*partes):
    """Id estable: primeros 16 caracteres del sha1 de las partes unidas con «:»."""
    clave = ":".join(str(parte) for parte in partes)
    return hashlib.sha1(clave.encode("utf-8")).hexdigest()[:LARGO_ID]


def formar_padres(articulo, temas=(), identidad=IDENTIDAD_WIKIPEDIA):
    """Devuelve los padres de un artículo o documento. Ninguno sale de su sección principal.

    Cada padre lleva todos los datos del documento menos el texto entero; `identidad`
    nombra los que forman su id.
    """
    por_seccion = {}
    for seccion in secciones_utiles(articulo["texto"]):
        por_seccion.setdefault(seccion["n_seccion"], []).append(seccion)
    padres = []
    for n_seccion, secciones in por_seccion.items():
        for paquete in empaquetar(unidades_de(secciones)):
            texto = "\n".join(unidad["texto"] for unidad in paquete)
            n_padre = len(padres) + 1
            padres.append({
                "id_padre": crear_id(*(articulo[campo] for campo in identidad), n_seccion, n_padre),
                # los datos del documento, en su orden: en Wikipedia, de pageid a fecha_extraccion
                **{campo: valor for campo, valor in articulo.items() if campo != "texto"},
                "temas": list(temas),
                "n_seccion": n_seccion,
                "seccion": secciones[0]["ruta"][0],
                # subsecciones que abarca, sin repetir y en su orden
                "subsecciones": list(dict.fromkeys(u["subseccion"] for u in paquete if u["subseccion"])),
                "n_padre": n_padre,
                "n_palabras": len(texto.split()),
                "texto": texto,
            })
    return padres


# ---------- De padres a hijas ----------

def inicios_de_ventanas(n, ventana=VENTANA, paso=PASO):
    """Palabra en la que empieza cada hija de un padre de n palabras."""
    if n <= ventana:
        return [0]
    m = 1 + math.ceil((n - ventana) / paso)  # número de hijas
    return [paso * j for j in range(m - 1)] + [n - ventana]


def formar_hijas(padre, ventana=VENTANA, paso=PASO):
    """Ventanas de palabras sobre el texto del padre; la última acaba donde acaba el padre.

    Otro tamaño que el de las constantes solo lo pide la comparación de tamaños (comparar_hijas.py).
    """
    palabras = padre["texto"].split()
    hijas = []
    for n_hija, inicio in enumerate(inicios_de_ventanas(len(palabras), ventana, paso), start=1):
        trozo = palabras[inicio:inicio + ventana]
        hijas.append({
            "id_hija": crear_id(padre["id_padre"], n_hija),
            "id_padre": padre["id_padre"],
            "n_hija": n_hija,
            "n_palabras": len(trozo),
            "texto": " ".join(trozo),
        })
    return hijas


def tramo_de_hija(texto, n_hija, ventana=VENTANA, paso=PASO):
    """Dónde está una hija en el texto de su padre: (principio, final), en caracteres.

    `texto[principio:final]` son las palabras de la hija tal como están en el padre, con sus saltos
    de línea. Sirve para enseñar qué fragmento coincidió con una pregunta.
    """
    palabras = list(re.finditer(r"\S+", texto))
    inicio = inicios_de_ventanas(len(palabras), ventana, paso)[n_hija - 1]
    trozo = palabras[inicio:inicio + ventana]
    return trozo[0].start(), trozo[-1].end()


def trocear(articulo, temas=(), identidad=IDENTIDAD_WIKIPEDIA):
    """Devuelve (padres, hijas) de un artículo leído con leer_articulo() o de otro documento."""
    padres = formar_padres(articulo, temas, identidad)
    hijas = [hija for padre in padres for hija in formar_hijas(padre)]
    return padres, hijas


# ---------- Comprobaciones ----------

def comprobar(padres, hijas, identidad=IDENTIDAD_WIKIPEDIA, para_citar=PARA_CITAR_WIKIPEDIA):
    """Devuelve la lista de errores de unos padres y sus hijas; vacía si todo está bien.

    Vale igual para las listas recién formadas que para las leídas de los JSON. `identidad`
    y `para_citar` nombran los campos que forman el id y los que no pueden faltar.
    """
    errores = []
    ids = [padre["id_padre"] for padre in padres] + [hija["id_hija"] for hija in hijas]
    errores += [f"id repetido: {i}" for i, veces in Counter(ids).items() if veces > 1]
    errores += [f"id con formato raro: {i}" for i in ids if not re.fullmatch(f"[0-9a-f]{{{LARGO_ID}}}", i)]

    por_id = {}
    for padre in padres:
        lugar = f"padre {padre['n_padre']} de «{padre['titulo']}»"
        por_id[padre["id_padre"]] = padre
        palabras = len(padre["texto"].split())
        if not 0 < palabras <= MAX_PADRE or palabras != padre["n_palabras"]:
            errores.append(f"{lugar}: mide {palabras} palabras y n_palabras dice {padre['n_palabras']}")
        if padre["id_padre"] != crear_id(*(padre[campo] for campo in identidad),
                                         padre["n_seccion"], padre["n_padre"]):
            errores.append(f"{lugar}: el id no corresponde a sus datos")
        if padre.get("idioma") not in IDIOMAS:
            errores.append(f"{lugar}: su idioma es «{padre.get('idioma')}» y debería ser uno de {IDIOMAS}")
        for campo in para_citar:
            if not padre[campo]:
                errores.append(f"{lugar}: falta «{campo}», que hace falta para citar")

    hijas_de = {}
    for hija in hijas:
        hijas_de.setdefault(hija["id_padre"], []).append(hija)
    errores += [f"hijas sin padre: id_padre {i}" for i in hijas_de.keys() - por_id.keys()]
    for id_padre, padre in por_id.items():
        lugar = f"padre {padre['n_padre']} de «{padre['titulo']}»"
        palabras = padre["texto"].split()
        inicios = inicios_de_ventanas(len(palabras))
        suyas = hijas_de.get(id_padre, [])
        if [hija["n_hija"] for hija in suyas] != list(range(1, len(inicios) + 1)):
            errores.append(f"{lugar}: tiene {len(suyas)} hijas y deberían ser {len(inicios)}")
            continue
        for hija, inicio in zip(suyas, inicios):
            if hija["texto"] != " ".join(palabras[inicio:inicio + VENTANA]):
                errores.append(f"{lugar}: la hija {hija['n_hija']} no es un tramo de su texto")
            if hija["id_hija"] != crear_id(id_padre, hija["n_hija"]):
                errores.append(f"{lugar}: el id de la hija {hija['n_hija']} no corresponde a sus datos")
    return errores


def avisos_de(texto):
    """Lo que no es un error pero conviene mirar. Devuelve tres listas de secciones."""
    secciones = partir_en_secciones(texto)
    sin_texto, dos_puntos, lineas_por_seccion = [], [], {}
    for i, seccion in enumerate(secciones):
        if destino(seccion) == "descartada":
            continue
        ruta = seccion["ruta"]
        siguiente = secciones[i + 1]["ruta"] if i + 1 < len(secciones) else []
        tiene_subsecciones = len(siguiente) > len(ruta) and siguiente[:len(ruta)] == ruta
        if not seccion["parrafos"]:
            if not tiene_subsecciones:  # su contenido era una tabla, una lista o texto de otro artículo
                sin_texto.append(" > ".join(ruta))
            continue
        if seccion["parrafos"][-1].endswith(":"):  # anuncia algo que el texto plano no trae
            dos_puntos.append(" > ".join(ruta))
        lineas_por_seccion.setdefault((seccion["n_seccion"], ruta[0]), []).extend(seccion["parrafos"])
    # Parece una lista: tres líneas o más y más de la mitad con menos de 12 palabras
    listas = [nombre for (_, nombre), lineas in lineas_por_seccion.items()
              if len(lineas) >= 3 and sum(len(linea.split()) < 12 for linea in lineas) > len(lineas) / 2]
    return {"sin_texto": sin_texto, "acaban_en_dos_puntos": dos_puntos, "parecen_lista": listas}


# ---------- Para mirar el resultado en la terminal ----------

def mostrar_secciones(texto):
    print(f"  {'sección':58} {'párrafos':>8} {'palabras':>8}  destino")
    totales = {}
    for seccion in partir_en_secciones(texto):
        palabras = contar_palabras(seccion["parrafos"])
        nombre = "   " * (len(seccion["ruta"]) - 1) + seccion["ruta"][-1]
        print(f"  {nombre[:58]:58} {len(seccion['parrafos']):>8} {palabras:>8}  {destino(seccion)}")
        n, p, w = totales.get(destino(seccion), (0, 0, 0))
        totales[destino(seccion)] = (n + 1, p + len(seccion["parrafos"]), w + palabras)
    print()
    for nombre, (n, p, w) in totales.items():
        print(f"  {nombre}: {n} secciones, {p} párrafos, {w} palabras")
    print(f"  caracteres invisibles quitados: {sum(texto.count(c) for c in INVISIBLES)}")


def mostrar_padres(padres, hijas):
    n_hijas = Counter(hija["id_padre"] for hija in hijas)
    print(f"  {'nº':>3}  {'id_padre':16}  {'sección':46} {'subsec.':>7} {'palabras':>8} {'hijas':>5}")
    for padre in padres:
        print(f"  {padre['n_padre']:>3}  {padre['id_padre']}  {padre['seccion'][:46]:46} "
              f"{len(padre['subsecciones']):>7} {padre['n_palabras']:>8} {n_hijas[padre['id_padre']]:>5}")


def mostrar_padre(padres, hijas, n):
    if not 1 <= n <= len(padres):
        sys.exit(f"Este artículo tiene {len(padres)} padres: elige un número entre 1 y {len(padres)}.")
    padre = padres[n - 1]
    for campo, valor in padre.items():
        if campo != "texto":
            print(f"  {campo}: {valor}")
    print("  texto:")
    for linea in padre["texto"].split("\n"):
        print(f"    {linea}")
    print("  hijas:")
    for hija in hijas:
        if hija["id_padre"] == padre["id_padre"]:
            palabras = hija["texto"].split()
            print(f"    {hija['n_hija']}  {hija['id_hija']}  {hija['n_palabras']} palabras: "
                  f"{' '.join(palabras[:6])} … {' '.join(palabras[-4:])}")


if __name__ == "__main__":
    if len(sys.argv) not in (2, 3):
        sys.exit(__doc__)
    pageid = sys.argv[1]
    if not (BRUTOS / f"{pageid}.json").exists():
        sys.exit(f"No está data/raw/wikipedia/{pageid}.json: descárgalo con 1_extraer_wikipedia.py.")
    articulo = leer_articulo(pageid)
    temas = temas_del_inventario().get(str(articulo["pageid"]), [])
    print(f"{articulo['titulo']} (pageid {articulo['pageid']}, idioma {articulo['idioma']}, "
          f"revisión {articulo['revid']}, temas: {', '.join(temas) or 'ninguno'})")
    padres, hijas = trocear(articulo, temas)
    modo = sys.argv[2] if len(sys.argv) == 3 else "secciones"
    if modo == "padres":
        mostrar_padres(padres, hijas)
    elif modo.isdigit():
        mostrar_padre(padres, hijas, int(modo))
    else:
        mostrar_secciones(articulo["texto"])
        tamanos = sorted(padre["n_palabras"] for padre in padres)
        print(f"  padres: {len(padres)} (de {tamanos[0]} a {tamanos[-1]} palabras, "
              f"mediana {tamanos[len(tamanos) // 2]}) | hijas: {len(hijas)}")
