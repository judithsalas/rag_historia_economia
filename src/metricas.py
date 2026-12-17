"""Paso 6: lleva a MLflow todo lo medido, con una ejecución por configuración.

Uso:
    python src/metricas.py
    mlflow ui --backend-store-uri sqlite:///mlruns/metricas.db --port 5001     # después, http://localhost:5001

No mide nada ni llama a ningún modelo: lee las tablas de evaluation/, que son las que valen y van a git. La
base de MLflow se rehace entera en cada ejecución, así que nunca dice algo distinto de las tablas.

Tres experimentos:
  1 Tamaño de las hijas    Recall@K y MRR de cada tamaño de ventana, paso y prefijo (src/comparar_hijas.py)
  2 Manera de buscar       Recall de cada mezcla de significado y palabras (src/comparar_busqueda.py)
  3 Preguntas de control   cada pasada de la batería, sin modelo y con cada uno (src/6_evaluar.py), y las notas
                           de cada respuesta cuando existen (src/auditoria.py): «nota_» las puso
                           una persona y «nota_de_modelo_», un modelo de lenguaje
"""

import csv
import statistics
import sys

from muestra_clio import RAIZ

EVALUACION = RAIZ / "evaluation"
BASE = RAIZ / "mlruns" / "metricas.db"
COMUN = {"umbral_similitud": 0.55, "ventana": 30, "paso": 24, "prefijo": "titulo", "embeddings": "paraphrase-multilingual-MiniLM-L12-v2"}
# Lo que cambió entre una pasada y otra: evidencias por significado, por palabras y máximo de un mismo documento
PASADAS = {"primera": {**COMUN, "k_significado": 4, "k_palabras": 1, "maximo_por_documento": "sin tope"},
           "segunda": {**COMUN, "k_significado": 5, "k_palabras": 1, "maximo_por_documento": 3}}
CRITERIOS = ("exactitud", "fidelidad", "relevancia", "completitud")


def leer(nombre):
    ruta = EVALUACION / nombre
    if not ruta.exists():
        return []
    with ruta.open(encoding="utf-8-sig", newline="") as fichero:
        return list(csv.DictReader(fichero))


def parte(filas, columna, total=None):
    """Suma de una columna entre la suma de otra o, sin ella, entre las filas que tienen valor. None si no hay."""
    con_valor = [fila for fila in filas if fila[columna] != ""]
    entre = sum(float(fila[total]) for fila in con_valor) if total else len(con_valor)
    return sum(float(fila[columna]) for fila in con_valor) / entre if entre else None


def de_las_hijas():
    """[(nombre, parámetros, métricas)] de cada tamaño de hija."""
    configuraciones = {}
    for fila in leer("comparacion_hijas.csv"):
        configuraciones.setdefault((fila["ventana"], fila["paso"], fila["prefijo"]), {})[fila["grupo"]] = fila
    ejecuciones = []
    for (ventana, paso, prefijo), grupos in configuraciones.items():
        metricas = {"hijas": float(grupos["todas"]["hijas"]), "hijas_cortadas": float(grupos["todas"]["hijas_cortadas"])}
        for grupo, fila in grupos.items():
            metricas |= {f"recall_{k}_{grupo}": float(fila[f"aciertos_{k}"]) / float(fila["preguntas"]) for k in (1, 4, 10)}
            metricas[f"mrr_{grupo}"] = float(fila["mrr"])
        ejecuciones.append((f"{ventana}/{paso}, {prefijo}", {"ventana": ventana, "paso": paso, "prefijo": prefijo}, metricas))
    return ejecuciones


def de_la_busqueda():
    return [(fila["manera"], {"manera": fila["manera"]},
             {"recall": float(fila["aciertos_4"]) / float(fila["generadas"]),
              "recall_es": float(fila["aciertos_4_es"]) / float(fila["generadas_es"]),
              "recall_en": float(fila["aciertos_4_en"]) / float(fila["generadas_en"]),
              "recall_a_mano": float(fila["aciertos_a_mano"]) / float(fila["a_mano"]),
              "precision_a_mano": float(fila["evidencias_esperadas"]) / float(fila["evidencias_a_mano"]),
              "documentos_esperados": float(fila["documentos"])})
            for fila in leer("comparacion_busqueda.csv")]


def sin_modelo(filas):
    metricas = {"camino_correcto": parte(filas, "camino_correcto"), "recall_documentos": parte(filas, "recall"),
                "precision_documentos": parte(filas, "precision"), "series_halladas": parte(filas, "n_series_halladas", "n_series"),
                "valores_hallados": parte(filas, "n_valores_hallados", "n_valores"),
                "cifras_correctas": parte(filas, "n_cifras_correctas", "n_cifras"),
                "sin_pegas": sum(not fila["pegas"] for fila in filas) / len(filas)}
    return {nombre: valor for nombre, valor in metricas.items() if valor is not None}


def con_modelo(filas):
    con_respuesta = [fila for fila in filas if fila["tipo"] in ("cualitativa", "cuantitativa", "mixta")]
    sin_respuesta = [fila for fila in filas if fila["tipo"] == "sin_respuesta"]
    redactadas = [fila for fila in filas if fila["usa_modelo"] == "1"]
    metricas = {"responde_si_la_hay": parte(con_respuesta, "decide_bien"), "se_abstiene_si_no": parte(sin_respuesta, "decide_bien"),
                "cita_lo_esperado": parte(filas, "cita_lo_esperado"), "citas_sin_direccion": sum(int(fila["n_citas_sin_direccion"]) for fila in filas),
                "frases_quitadas": sum(int(fila["frases_quitadas"]) for fila in filas),
                "segundos_mediana": statistics.median(float(fila["segundos"]) for fila in redactadas) if redactadas else None,
                "segundos_maximo": max((float(fila["segundos"]) for fila in redactadas), default=None),
                "dolares": sum(float(fila["dolares"] or 0) for fila in filas)}
    return {nombre: valor for nombre, valor in metricas.items() if valor is not None}


def de_la_bateria():
    """Cada pasada, sin modelo y con cada modelo; entera y por grupo de preguntas."""
    ejecuciones = []
    for pasada, parametros in PASADAS.items():
        for nombre, medir in ((f"evaluacion_sin_modelo{'' if pasada == 'primera' else '_' + pasada}.csv", sin_modelo),
                              (f"evaluacion_{pasada}.csv", con_modelo)):
            filas = leer(nombre)
            for modelo in dict.fromkeys(fila.get("modelo", "ninguno") for fila in filas):
                suyas = [fila for fila in filas if fila.get("modelo", "ninguno") == modelo]
                metricas = medir(suyas)
                for grupo in dict.fromkeys(fila["grupo"] for fila in suyas):
                    metricas |= {f"{metrica}_{grupo}": valor for metrica, valor in medir([fila for fila in suyas if fila["grupo"] == grupo]).items()}
                for prefijo, hoja in (("nota_", f"auditoria_{pasada}_resultado.csv"), ("nota_de_modelo_", f"auditoria_{pasada}_por_modelo_resultado.csv")):
                    notas = [nota for nota in leer(hoja) if nota["modelo"] == modelo]
                    metricas |= {prefijo + criterio: parte(notas, criterio) for criterio in CRITERIOS if notas}
                ejecuciones.append((f"{pasada}, {'sin modelo' if modelo == 'ninguno' else modelo}",
                                    {**parametros, "pasada": pasada, "modelo": modelo, "preguntas": len(suyas)}, metricas))
    return ejecuciones


def main():
    import mlflow   # aquí y no arriba: tarda en cargarse y las pruebas no lo necesitan
    BASE.parent.mkdir(exist_ok=True)
    BASE.unlink(missing_ok=True)
    mlflow.set_tracking_uri(f"sqlite:///{BASE}")
    for experimento, ejecuciones in (("1 Tamaño de las hijas", de_las_hijas()), ("2 Manera de buscar", de_la_busqueda()),
                                     ("3 Preguntas de control", de_la_bateria())):
        if not ejecuciones:
            sys.exit(f"Faltan las tablas de «{experimento}» en evaluation/.")
        mlflow.set_experiment(experiment_id=mlflow.create_experiment(experimento, artifact_location=(BASE.parent / "ficheros").as_uri()))
        for nombre, parametros, metricas in ejecuciones:
            with mlflow.start_run(run_name=nombre):
                mlflow.log_params(parametros)
                mlflow.log_metrics(metricas)
        print(f"{experimento}: {len(ejecuciones)} ejecuciones")
    print(f"\nPara verlas: mlflow ui --backend-store-uri sqlite:///{BASE.relative_to(RAIZ)} --port 5001 y abrir http://localhost:5001")


if __name__ == "__main__":
    main()
