"""Paso 6: evaluación, sin modelo de lenguaje y con él.

Sin modelo, pasa una batería de preguntas (evaluation/preguntas_control.csv) por el sistema de consulta con
un «modelo» que se abstiene siempre, y mide lo que no depende de quien redacta:

  camino        el tipo que eligen las reglas (cuantitativa, cualitativa o mixta) contra el esperado
  recuperación  si los documentos esperados están entre las evidencias: Recall@K, Precision@K y puesto
  umbral        si la pregunta llega al modelo o la para antes la similitud mínima
  cifras        si salen las series y los valores esperados, y si cada cifra que la respuesta dice
                haber leído coincide con observaciones.csv leído aquí, sin pasar por series.py

Uso:
    python src/6_evaluar.py                                        # la batería de control
    python src/6_evaluar.py --preguntas otra.csv --salida otro.csv # otra batería con las mismas columnas

Escribe evaluation/evaluacion_sin_modelo.csv (una fila por pregunta) y enseña el resumen.
No llama a ningún modelo de lenguaje: no gasta nada y tarda segundos.

Con modelo, la batería pasa por el sistema entero con cada modelo que redacta, y se mide:

  decisión      si responde cuando hay respuesta y se abstiene cuando no la hay
  citas         si cada [n] del texto está en las referencias con su dirección, y si alguna de las
                evidencias citadas es de los documentos esperados
  comprobación  cuántas frases se han quitado por no llevar una cita que se pueda comprobar
  coste         segundos, tokens y dólares

    python src/6_evaluar.py --pasada primera                       # con los modelos de consulta.MODELOS: LLAMA A LA API
    python src/6_evaluar.py --pasada primera --modelos gemma4:12b  # solo con esos

Cada respuesta se guarda entera en data/processed/06_respuestas_<pasada>.jsonl en cuanto llega: si se
corta, el mismo comando sigue donde iba. Las medidas van a evaluation/evaluacion_<pasada>.csv. Tras
cambiar el sistema hace falta una pasada con otro nombre: así quedan el antes y el después.
Si lo que dice una respuesta es exacto, fiel y completo no lo decide este programa: se lee a mano.
"""
import argparse
import csv
import json
import re
import statistics
import sys
import time
from contextlib import contextmanager
from fractions import Fraction
from pathlib import Path

import ollama

import clio
import consulta
import prompts
import registro
import troceado
import vectores
from muestra_clio import PROCESADOS, RAIZ
from series import MESES

BATERIA = RAIZ / "evaluation" / "preguntas_control.csv"
SALIDA = RAIZ / "evaluation" / "evaluacion_sin_modelo.csv"
CATALOGO = RAIZ / "data" / "catalog"

COLUMNAS = ["id", "pregunta", "tipo", "grupo", "respuesta_esperada", "fuentes_esperadas", "series_esperadas",
            "valores_esperados", "observaciones"]
CON_CAMINO = ("cualitativa", "cuantitativa", "mixta")   # los tipos de pregunta que tienen un camino esperado
TIPOS = CON_CAMINO + ("sin_respuesta", "premisa_falsa")
GRUPOS = ("enunciado", "cobertura", "a_ciegas")
LISTAS = ("fuentes_esperadas", "series_esperadas", "valores_esperados")   # columnas con varios valores separados por |

NUMERO = re.compile(r"(?<![\d.,])-?\d[\d.]*,\d+")                    # como los escribe el programa: 1.234,56
DE_LA_FUENTE = re.compile(r"valor de la fuente: (-?\d+(?:\.\d+)?)")  # el texto del fichero, con punto decimal
SERIE_CITADA = re.compile(r"— serie (\S+):")                         # en la línea de referencia de una serie


def leer_csv(ruta):
    if not ruta.exists():
        sys.exit(f"Falta {ruta}.")
    with ruta.open(encoding="utf-8-sig", newline="") as fichero:
        return list(csv.DictReader(fichero))


# ---------------------------------------------------------------- 1. La batería

def leer_bateria(ruta, documentos, catalogo):
    """Las preguntas de la batería, con sus listas ya separadas y los valores como fracciones exactas.

    Se comprueba antes de medir nada: un id de documento mal escrito en la batería contaría
    como un fallo de la búsqueda, y no lo es.
    """
    filas = leer_csv(ruta)
    if not filas or list(filas[0]) != COLUMNAS:
        sys.exit(f"{ruta.name}: las columnas tienen que ser {', '.join(COLUMNAS)}.")
    pegas = []
    for fila in filas:
        for columna in LISTAS:
            fila[columna] = [parte for parte in fila[columna].split("|") if parte]
        suyas = []
        if fila["tipo"] not in TIPOS:
            suyas.append(f"tipo «{fila['tipo']}»")
        if fila["grupo"] not in GRUPOS:
            suyas.append(f"grupo «{fila['grupo']}»")
        suyas += [f"«{fuente}» no está en el corpus" for fuente in fila["fuentes_esperadas"] if fuente not in documentos]
        suyas += [f"«{serie}» no está en el catálogo" for serie in fila["series_esperadas"] if serie not in catalogo]
        if fila["tipo"] in ("cualitativa", "mixta") and not fila["fuentes_esperadas"]:
            suyas.append("le falta la fuente esperada")
        if fila["tipo"] in ("cuantitativa", "mixta") and not fila["series_esperadas"]:
            suyas.append("le falta la serie esperada")
        if fila["tipo"] == "sin_respuesta" and fila["respuesta_esperada"] != prompts.MENSAJE_SIN_DATOS:
            suyas.append("la respuesta esperada no es la frase de abstención")
        try:
            fila["valores_esperados"] = [Fraction(valor) for valor in fila["valores_esperados"]]
        except ValueError:
            suyas.append("un valor esperado no es un número con punto decimal")
        pegas += [f"{fila['id']}: {pega}" for pega in suyas]
    ids = [fila["id"] for fila in filas]
    pegas += [f"{repetido}: id repetido" for repetido in sorted({id_ for id_ in ids if ids.count(id_) > 1})]
    if pegas:
        sys.exit(f"{ruta.name} tiene erratas:\n  " + "\n  ".join(pegas))
    return filas


def documento_de(padre, de_wikipedia):
    """El documento_id del inventario al que pertenece un padre (los de Wikipedia solo llevan idioma y pageid)."""
    return padre.get("documento_id") or de_wikipedia[(padre["idioma"], str(padre["pageid"]))]


# ---------------------------------------------------------------- 2. Recuperación

def recuperacion(esperados, hallados):
    """Recall@K, Precision@K y puesto del primer acierto, contando por documento.

    esperados: los documentos donde está la respuesta (R). hallados: el documento de cada una
    de las K evidencias, en su orden (S_K); K es aquí el total, con la que se busca por palabras.

        Recall@K = |R ∩ S_K| / |R|        Precision@K = evidencias de S_K que son de R / K
    """
    aciertos = [documento in esperados for documento in hallados]
    return {"recall": len(set(esperados) & set(hallados)) / len(esperados),
            "precision": sum(aciertos) / len(hallados) if hallados else 0.0,
            "puesto": aciertos.index(True) + 1 if any(aciertos) else None}


# ---------------------------------------------------------------- 3. Cifras

def leer_observaciones():
    """observaciones.csv leído aquí y no con series.py: {(indicador_id, ámbito): {periodo: fracción exacta}}."""
    datos = {}
    for fila in leer_csv(PROCESADOS / "observaciones.csv"):
        datos.setdefault((fila["indicador_id"], fila["codigo_ambito"]), {})[fila["periodo"]] = Fraction(fila["valor"])
    return datos


def de_la_fuente(observaciones, serie, ambito, periodo):
    """El valor del fichero para un periodo escrito como en la respuesta («2013», «abril de 2020»), o None.

    De una serie mensual, el valor de un año es la media de sus meses con dato.
    """
    suyas = observaciones.get((serie["indicador_id"], ambito), {})
    con_mes = re.fullmatch(r"(\w+) de (\d{4})", periodo)
    if con_mes:
        return suyas.get(f"{con_mes.group(2)}-{MESES.index(con_mes.group(1)) + 1:02d}")
    if serie["frecuencia"] == "anual":
        return suyas.get(periodo)
    del_anio = [valor for clave, valor in suyas.items() if clave.startswith(periodo + "-")]
    return sum(del_anio) / len(del_anio) if del_anio else None


def leer_numero(texto):
    """Un número escrito con coma decimal y punto de millares: (valor exacto, decimales con los que está escrito)."""
    entero, _, decimales = texto.replace(".", "").partition(",")
    return Fraction(f"{entero}.{decimales}"), len(decimales)


def numeros_de(texto):
    """Los números con decimales de un texto y los «valor de la fuente», cada uno con sus decimales.

    Los enteros (años, números de referencia) no entran: el programa enseña todos los valores con decimales.
    """
    exactos = [(Fraction(numero), len(numero.partition(".")[2])) for numero in DE_LA_FUENTE.findall(texto)]
    return [leer_numero(numero) for numero in NUMERO.findall(texto)] + exactos


def coincide(esperado, mostrado, decimales):
    """¿Es «mostrado» el valor esperado, redondeado a los decimales con los que se enseña?

        |x − v| ≤ 0,5 · 10^(−d)      (x: lo mostrado; v: lo esperado; d: decimales de x)
    """
    return esperado is not None and abs(mostrado - esperado) <= Fraction(1, 2 * 10 ** decimales)


def bloque_de_cifras(respuesta):
    """La parte de la respuesta que escribe el programa con las series: de «Cifras (» a las notas o las referencias."""
    bloque = re.search(r"^Cifras \(.*?(?=^Notas y limitaciones:|^Referencias:)", respuesta, re.M | re.S)
    return bloque.group() if bloque else ""


def series_citadas(respuesta, catalogo):
    """Los indicador_id de las series que la respuesta pone en sus referencias."""
    por_codigo = {serie["codigo_fuente"]: indicador for indicador, serie in catalogo.items()}
    return {por_codigo[codigo] for codigo in SERIE_CITADA.findall(respuesta) if codigo in por_codigo}


def cifras_leidas(resultado, catalogo, ambitos, observaciones):
    """Cada cifra que la respuesta dice haber leído de una serie: (dónde, mostrado, decimales, valor del fichero).

    Entran las líneas «- serie (unidad), ámbito, periodo: valor», con su «valor de la fuente» si
    lo llevan, y las celdas de las tablas. Los cálculos (variaciones, máximos y mínimos) no son
    lecturas: se comprueban con los valores esperados de la batería.
    """
    leidas = []
    # El nombre de una serie y el de un ámbito pueden llevar comas: en vez de partir la línea, se
    # mira con cuál de los principios posibles empieza.
    cabezas = {f"- {serie['nombre_es']} ({serie['unidad']}), {ambito['nombre_es']}, ": (serie, codigo)
               for serie in catalogo.values() for codigo, ambito in ambitos.items()}
    for linea in bloque_de_cifras(resultado["respuesta"]).splitlines():
        cabeza = max((cabeza for cabeza in cabezas if linea.startswith(cabeza)), key=len, default=None)
        dato = cabeza and re.match(r"([^:]+): (-?\d[\d.]*,\d+)", linea[len(cabeza):])
        if not dato:
            continue
        serie, codigo = cabezas[cabeza]
        donde = f"{serie['indicador_id']}, {codigo}, {dato.group(1)}"
        del_fichero = de_la_fuente(observaciones, serie, codigo, dato.group(1))
        leidas.append((donde, *leer_numero(dato.group(2)), del_fichero))
        exacto = DE_LA_FUENTE.search(linea)
        if exacto:   # el texto de la fuente tiene que ser, tal cual, el del fichero
            leidas.append((donde + " (valor de la fuente)", Fraction(exacto.group(1)),
                           len(exacto.group(1).partition(".")[2]), del_fichero))
    titulos = {f"{serie['nombre_es']} ({serie['unidad']}) [": serie for serie in catalogo.values()}
    codigos = {ambito["nombre_es"]: codigo for codigo, ambito in ambitos.items()}
    for tabla in resultado["tablas"]:
        serie = next(serie for titulo, serie in titulos.items() if tabla["titulo"].startswith(titulo))
        for anio, *celdas in tabla["filas"]:
            leidas += [(f"{serie['indicador_id']}, {codigos[nombre]}, {anio}", *leer_numero(celda),
                        de_la_fuente(observaciones, serie, codigos[nombre], anio))
                       for nombre, celda in zip(tabla["columnas"][1:], celdas) if celda != "—"]
    return leidas


# ---------------------------------------------------------------- 4. Medir

@contextmanager
def sin_modelo():
    """Mientras dura, quien redacta se abstiene siempre: ninguna pregunta llega a un modelo de lenguaje.

    Solo se cambia la llamada (consulta.pedir). Todo lo demás lo hace el sistema de verdad, así
    que lo que se mide es lo que hace él y no una copia de sus pasos escrita aquí.
    """
    de_verdad = consulta.pedir
    consulta.pedir = lambda prompt, modelo, traza=None: prompts.MENSAJE_SIN_DATOS
    try:
        yield
    finally:
        consulta.pedir = de_verdad


def medir(fila, resultado, catalogo, ambitos, observaciones, de_wikipedia):
    """Lo que el sistema ha hecho con una pregunta contra lo que la batería espera de ella.

    «pegas» dice en palabras lo que no ha salido como se esperaba; vacío, todo bien.
    """
    hallados = [documento_de(evidencia["padre"], de_wikipedia) for evidencia in resultado["evidencias"]]
    bloque = bloque_de_cifras(resultado["respuesta"])
    numeros = numeros_de(bloque)
    leidas = cifras_leidas(resultado, catalogo, ambitos, observaciones)
    distintas = [donde for donde, mostrado, decimales, del_fichero in leidas if not coincide(del_fichero, mostrado, decimales)]
    sin_serie = sorted(set(fila["series_esperadas"]) - series_citadas(resultado["respuesta"], catalogo))
    sin_valor = [valor for valor in fila["valores_esperados"]
                 if not any(coincide(valor, mostrado, decimales) for mostrado, decimales in numeros)]
    medida = {"id": fila["id"], "grupo": fila["grupo"], "tipo": fila["tipo"], "camino": resultado["lectura"]["tipo"],
              "camino_correcto": "", "llega_al_modelo": int(resultado["llamada"] is not None), "da_cifras": int(bool(bloque)),
              "mejor_similitud": max((evidencia["similitud"] for evidencia in resultado["evidencias"]
                                      if not evidencia["por_palabras"]), default=""),      # la que decide el umbral
              "evidencias": "|".join(hallados), "recall": "", "precision": "", "puesto": "",
              "n_series": len(fila["series_esperadas"]), "n_series_halladas": len(fila["series_esperadas"]) - len(sin_serie),
              "n_valores": len(fila["valores_esperados"]), "n_valores_hallados": len(fila["valores_esperados"]) - len(sin_valor),
              "n_cifras": len(leidas), "n_cifras_correctas": len(leidas) - len(distintas),
              "segundos": resultado["segundos"]}
    pegas = []
    if fila["tipo"] in CON_CAMINO:
        medida["camino_correcto"] = int(medida["camino"] == fila["tipo"])
        if not medida["camino_correcto"]:
            pegas.append(f"camino {medida['camino']}")
    if fila["fuentes_esperadas"]:
        de_la_busqueda = recuperacion(fila["fuentes_esperadas"], hallados)
        medida.update(recall=round(de_la_busqueda["recall"], 3), precision=round(de_la_busqueda["precision"], 3),
                      puesto=de_la_busqueda["puesto"] or "")
        if not medida["llega_al_modelo"]:
            pegas.append("los documentos no llegan al modelo")
        elif not de_la_busqueda["puesto"]:
            pegas.append("ningún documento esperado entre las evidencias")
    if fila["tipo"] == "sin_respuesta" and bloque:
        pegas.append("da cifras")
    pegas += [f"sin la serie {serie}" for serie in sin_serie]
    pegas += [f"sin el valor {float(valor):g}" for valor in sin_valor]
    pegas += [f"cifra distinta de la del fichero: {donde}" for donde in distintas]
    medida["pegas"] = "; ".join(pegas)
    return medida


def resumir(medidas):
    """Las medidas de un grupo de preguntas en un diccionario plano: una cifra por nombre."""
    con_camino = [medida["camino_correcto"] for medida in medidas if medida["camino_correcto"] != ""]
    con_fuente = [medida for medida in medidas if medida["recall"] != ""]
    suma = lambda columna: sum(medida[columna] for medida in medidas)   # noqa: E731
    media = lambda valores: round(statistics.mean(valores), 3) if valores else ""   # noqa: E731
    return {"preguntas": len(medidas),
            "camino": f"{sum(con_camino)}/{len(con_camino)}" if con_camino else "",
            "con_documento": f"{sum(bool(medida['puesto']) for medida in con_fuente)}/{len(con_fuente)}" if con_fuente else "",
            "recall": media([medida["recall"] for medida in con_fuente]),
            "precision": media([medida["precision"] for medida in con_fuente]),
            "llegan_al_modelo": f"{suma('llega_al_modelo')}/{len(medidas)}",
            "series": f"{suma('n_series_halladas')}/{suma('n_series')}" if suma("n_series") else "",
            "valores": f"{suma('n_valores_hallados')}/{suma('n_valores')}" if suma("n_valores") else "",
            "cifras": f"{suma('n_cifras_correctas')}/{suma('n_cifras')}" if suma("n_cifras") else "",
            "sin_pegas": f"{sum(not medida['pegas'] for medida in medidas)}/{len(medidas)}"}


def ensenar(medidas):
    """El resumen por grupo y tipo de pregunta, y la lista de preguntas con alguna pega."""
    print(f"\nConfiguración: {consulta.K} evidencias por significado y 1 por palabras, de {consulta.CANDIDATOS} candidatos; similitud mínima "
          f"{prompts.UMBRAL_SIMILITUD}; parecido mínimo de serie {consulta.UMBRAL_SERIE}; hijas de {troceado.VENTANA} "
          f"palabras con paso {troceado.PASO}; {vectores.MODELO.split('/')[-1]}.")
    columnas = ["preguntas", "camino", "con_documento", "recall", "precision", "llegan_al_modelo", "series", "valores",
                "cifras", "sin_pegas"]
    filas = [["grupo", "tipo"] + columnas]
    grupos = [grupo for grupo in GRUPOS if any(medida["grupo"] == grupo for medida in medidas)]
    for grupo in grupos + ["todos"] * (len(grupos) > 1):
        del_grupo = [medida for medida in medidas if grupo in (medida["grupo"], "todos")]
        for tipo in [tipo for tipo in TIPOS if any(medida["tipo"] == tipo for medida in del_grupo)] + ["todos"]:
            resumen = resumir([medida for medida in del_grupo if tipo in (medida["tipo"], "todos")])
            filas.append([grupo, tipo] + [str(resumen[columna]) for columna in columnas])
    anchos = [max(len(fila[columna]) for fila in filas) for columna in range(len(filas[0]))]
    print()
    for fila in filas:
        print("  ".join(celda.ljust(ancho) for celda, ancho in zip(fila, anchos)).rstrip())
    con_pegas = [medida for medida in medidas if medida["pegas"]]
    print(f"\nPreguntas con alguna pega: {len(con_pegas)} de {len(medidas)}")
    for medida in con_pegas:
        print(f"  {medida['id']} ({medida['tipo']}): {medida['pegas']}")
    segundos = [medida["segundos"] for medida in medidas]
    print(f"\nSegundos por pregunta, sin modelo: mediana {statistics.median(segundos):.3f}, máximo {max(segundos):.3f}.")


# ---------------------------------------------------------------- 5. Con modelo

def medir_respuesta(fila, apunte):
    """Lo que se puede decir de una respuesta sin juzgar su contenido. «apunte»: lo guardado de ella.

    Una pregunta de cifras está respondida si trae el bloque de las series; una explicación, si trae
    texto con alguna cita; una mixta, si trae las dos cosas. De una premisa falsa no se decide aquí:
    tan buena es la abstención como una respuesta que la corrija.
    """
    cifras, texto = bool(bloque_de_cifras(apunte["respuesta"])), any(evidencia["citada"] for evidencia in apunte["evidencias"])
    decide_bien = {"cuantitativa": cifras, "cualitativa": texto, "mixta": cifras and texto,
                   "sin_respuesta": apunte["abstencion"]}.get(fila["tipo"], "")
    cuerpo, _, referencias = apunte["respuesta"].partition("\nReferencias:\n")
    citas = set(re.findall(r"\[(\d+)\]", cuerpo))
    con_direccion = set(re.findall(r"^\[(\d+)\].*https?://", referencias, re.M))
    citados = {evidencia["documento"] for evidencia in apunte["evidencias"] if evidencia["citada"]}
    quitadas = sum(aviso.startswith("quitado (") and not any(motivo in aviso for motivo in consulta.NO_CUENTAN) for aviso in apunte["avisos"])
    llamada = apunte["llamada"] or {}
    medida = {"id": fila["id"], "grupo": fila["grupo"], "tipo": fila["tipo"], "modelo": clio.etiqueta(apunte["modelo_pedido"]),
              "usa_modelo": int(bool(llamada)), "decide_bien": "" if decide_bien == "" else int(decide_bien),
              "abstencion": int(apunte["abstencion"]), "texto_citado": int(texto), "da_cifras": int(cifras),
              "n_citas": len(citas), "n_citas_sin_direccion": len(citas - con_direccion),
              "cita_lo_esperado": int(bool(citados & set(fila["fuentes_esperadas"]))) if fila["fuentes_esperadas"] else "",
              "frases_quitadas": quitadas, "palabras": len(cuerpo.split()), "segundos": apunte["segundos"],
              "tokens_prompt": llamada.get("tokens_prompt", ""), "tokens_salida": llamada.get("tokens_salida", ""),
              "dolares": "" if llamada.get("dolares") is None else llamada["dolares"]}
    pegas = []
    if decide_bien is False:
        pegas.append("responde y no hay evidencia" if fila["tipo"] == "sin_respuesta" else "se abstiene" if apunte["abstencion"]
                     else "responde solo con cifras" if cifras else "responde sin cifras")
    if medida["cita_lo_esperado"] == 0 and texto:
        pegas.append("no cita ningún documento esperado")
    if medida["n_citas_sin_direccion"]:
        pegas.append("citas sin dirección en las referencias")
    if quitadas:
        pegas.append(f"frases quitadas: {quitadas}")
    pegas += [aviso for aviso in apunte["avisos"] if aviso.startswith("respuesta no válida")]
    medida["pegas"] = "; ".join(pegas)
    return medida


def responder_bateria(bateria, modelos, ruta, de_wikipedia):
    """Pasa la batería por el sistema con cada modelo. Devuelve {(id, modelo): apunte} y lo deja escrito en «ruta»."""
    hechas = {}
    if ruta.exists():
        for linea in ruta.read_text(encoding="utf-8").splitlines():
            apunte = json.loads(linea)
            hechas[apunte["id"], apunte["modelo_pedido"]] = apunte
    cambiadas = [fila["id"] for fila in bateria for modelo in modelos
                 if hechas.get((fila["id"], modelo), {"pregunta": fila["pregunta"]})["pregunta"] != fila["pregunta"]]
    if cambiadas:
        sys.exit(f"{ruta.name} tiene respuestas a otras preguntas ({', '.join(cambiadas)}): usa otro nombre de pasada.")
    for modelo in modelos:
        faltan = [fila for fila in bateria if (fila["id"], modelo) not in hechas]
        print(f"\n{clio.nombre_de(modelo)}: {len(bateria) - len(faltan)} ya respondidas, faltan {len(faltan)}", flush=True)
        for fila in faltan:
            resultado = consulta.responder(fila["pregunta"], modelo)
            apunte = {"id": fila["id"], "modelo_pedido": modelo, **registro.apunte_de(fila["pregunta"], resultado)}
            for guardada, evidencia in zip(apunte["evidencias"], resultado["evidencias"]):
                guardada["documento"] = documento_de(evidencia["padre"], de_wikipedia)
            with ruta.open("a", encoding="utf-8") as fichero:
                fichero.write(json.dumps(apunte, ensure_ascii=False) + "\n")
            hechas[fila["id"], modelo] = apunte
            print(f"  {fila['id']}  {apunte['segundos']:5.1f} s  {'se abstiene' if apunte['abstencion'] else 'responde'}", flush=True)
    return hechas


def ensenar_respuestas(medidas):
    """Por modelo y grupo: decisiones acertadas, citas, frases quitadas, espera y coste; y las preguntas con pega."""
    de = lambda valores: f"{sum(valores)}/{len(valores)}" if valores else ""   # noqa: E731
    filas = [["modelo", "grupo", "responde si la hay", "se abstiene si no", "cita lo esperado", "frases quitadas",
              "mediana (s)", "máximo (s)", "dólares"]]
    for modelo in dict.fromkeys(medida["modelo"] for medida in medidas):
        for grupo in [*GRUPOS, "todos"]:
            suyas = [medida for medida in medidas if medida["modelo"] == modelo and grupo in (medida["grupo"], "todos")]
            if not suyas:
                continue
            segundos = [medida["segundos"] for medida in suyas if medida["usa_modelo"]]
            filas.append([modelo, grupo, de([medida["decide_bien"] for medida in suyas if medida["tipo"] in CON_CAMINO]),
                          de([medida["decide_bien"] for medida in suyas if medida["tipo"] == "sin_respuesta"]),
                          de([medida["cita_lo_esperado"] for medida in suyas if medida["cita_lo_esperado"] != ""]),
                          str(sum(medida["frases_quitadas"] for medida in suyas)),
                          f"{statistics.median(segundos):.1f}" if segundos else "", f"{max(segundos):.1f}" if segundos else "",
                          f"{sum(medida['dolares'] or 0 for medida in suyas):.2f}"])
    anchos = [max(len(fila[columna]) for fila in filas) for columna in range(len(filas[0]))]
    print()
    for fila in filas:
        print("  ".join(celda.ljust(ancho) for celda, ancho in zip(fila, anchos)).rstrip())
    print("\n(la espera es solo de las preguntas en las que redacta el modelo)\n\nPreguntas con alguna pega:")
    for medida in medidas:
        if medida["pegas"]:
            print(f"  {medida['modelo']}  {medida['id']} ({medida['tipo']}): {medida['pegas']}")


def escribir(medidas, ruta):
    with ruta.open("w", encoding="utf-8-sig", newline="") as fichero:
        escritor = csv.DictWriter(fichero, fieldnames=list(medidas[0]), lineterminator="\n")
        escritor.writeheader()
        escritor.writerows(medidas)


def main():
    lector = argparse.ArgumentParser(description="Evalúa el sistema con una batería de preguntas.")
    lector.add_argument("--preguntas", type=Path, default=BATERIA, help="batería (por defecto, la de control)")
    lector.add_argument("--salida", type=Path, help="CSV con las medidas (por defecto, en evaluation/)")
    lector.add_argument("--pasada", help="nombre de una pasada con modelo (llama a la API y al modelo local)")
    lector.add_argument("--modelos", nargs="+", default=list(consulta.MODELOS), help="los que redactan, con --pasada")
    opciones = lector.parse_args()
    if opciones.pasada and not re.fullmatch(r"[a-z0-9_]+", opciones.pasada) or opciones.pasada == "sin_modelo":
        lector.error("el nombre de la pasada lleva solo minúsculas sin tilde, cifras y «_», y no puede ser «sin_modelo»")

    inventario = leer_csv(CATALOGO / "documentos.csv")
    del_corpus = {fila["documento_id"] for fila in leer_csv(CATALOGO / "corpus.csv")}
    de_wikipedia = {(fila["idioma"], fila["pageid"]): fila["documento_id"] for fila in inventario if fila["tipo"] == "wikipedia"}
    catalogo = {fila["indicador_id"]: fila for fila in leer_csv(CATALOGO / "indicadores.csv")}
    ambitos = {fila["codigo_ambito"]: fila for fila in leer_csv(CATALOGO / "ambitos.csv")}
    observaciones = leer_observaciones()
    bateria = leer_bateria(opciones.preguntas, del_corpus, catalogo)

    if opciones.pasada:
        ruta = PROCESADOS / f"06_respuestas_{opciones.pasada}.jsonl"
        consulta.recursos()
        consulta.indice_de_palabras()
        try:
            hechas = responder_bateria(bateria, opciones.modelos, ruta, de_wikipedia)
        except (clio.FalloDelServicio, ConnectionError, ollama.ResponseError) as error:
            sys.exit(f"\nPasada sin terminar: {error}\nLo respondido está guardado: el mismo comando sigue donde iba.")
        medidas = [medir_respuesta(fila, hechas[fila["id"], modelo]) for modelo in opciones.modelos for fila in bateria]
        salida = opciones.salida or SALIDA.with_name(f"evaluacion_{opciones.pasada}.csv")
        escribir(medidas, salida)
        ensenar_respuestas(medidas)
        print(f"\nEscrito {salida}\nRespuestas enteras en {ruta}")
        return

    opciones.salida = opciones.salida or SALIDA
    print(f"{len(bateria)} preguntas de {opciones.preguntas.name}, sin modelo de lenguaje…")
    consulta.recursos()   # el modelo de embeddings y la base se cargan antes: su espera no es de ninguna pregunta
    medidas = []
    with sin_modelo():
        for fila in bateria:
            inicio = time.perf_counter()
            resultado = consulta.responder(fila["pregunta"], "ninguno")
            # el sistema apunta décimas de segundo; sin modelo, una pregunta son milésimas
            resultado["segundos"] = round(time.perf_counter() - inicio, 3)
            medidas.append(medir(fila, resultado, catalogo, ambitos, observaciones, de_wikipedia))
    escribir(medidas, opciones.salida)
    ensenar(medidas)
    print(f"\nEscrito {opciones.salida}")


if __name__ == "__main__":
    main()
