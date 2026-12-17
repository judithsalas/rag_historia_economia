# RAG de Historia de la Economía (siglos XX y XXI)

Caso práctico de Aprendizaje Automático (4.º Ingeniería Matemática, UAX).
Asistente que responde preguntas de historia económica citando la fuente de cada
afirmación y de cada cifra. Si no tiene evidencias, responde:
"No dispongo de evidencia suficiente para responder."

## Estructura

```text
rag_historia_economia/
├── docs/
│   ├── bitacora.md         Aprendizajes de cada paso
│   └── assignment/         Enunciado (PDF) y guía docente. No va a git
├── reference/              Material del profesor sin modificar. No va a git
├── data/
│   ├── catalog/            Metadatos escritos a mano: indicadores, fuentes y ámbitos
│   │                       (bilingües), inventario de fuentes de texto (temas y
│   │                       documentos) y corpus de trabajo (qué documentos se
│   │                       procesan). Reglas y diccionario de datos en sus README
│   ├── raw/                Se descarga con los scripts del paso 1, no va a git
│   │   ├── wikipedia/      Respuestas tal cual de la API de Wikipedia (paso 1)
│   │   ├── documentos/     Páginas web, PDF y textos planos tal cual y su registro de descargas (paso 1)
│   │   └── series/         Respuestas tal cual del Banco Mundial, Maddison y FRED, y el
│   │                       registro de descargas con la huella de cada una (paso 1)
│   ├── processed/          Padres e hijas de cada texto y observaciones.csv con las
│   │                       series (paso 1); respuestas del modelo y BBDD 1: tabla de
│   │                       conocimiento (pasos 2 y 3). Se genera, no va a git
│   └── vectors/            BBDD 2: base vectorial Chroma, con un vector por hija y otro
│                           por serie (paso 4). Se genera, no va a git
├── src/                    Código del sistema
│   ├── 1_extraer_wikipedia.py  Descarga los artículos del corpus y escribe padres e hijas
│   ├── 1_extraer_series.py Descarga las series del catálogo y escribe observaciones.csv
│   ├── 1_extraer_documentos.py  Descarga las páginas web, los PDF y los textos planos del corpus y escribe sus padres e hijas
│   ├── 2_procesar_conocimiento.py  Pide al modelo los 6 campos de cada padre y escribe la tabla de conocimiento
│   ├── 3_vectorizar.py     Vectoriza las hijas y el catálogo de series y los guarda en Chroma
│   ├── vectores.py         Modelo de embeddings, texto que se vectoriza y búsqueda de padres
│   ├── comparar_hijas.py   Compara tamaños de hija con Recall@K para elegir uno
│   ├── palabras.py         Índice de la búsqueda por palabras (BM25), que completa a la de vectores
│   ├── comparar_busqueda.py Compara la búsqueda por significado con sumarle una por palabras (BM25)
│   ├── crisis.py           Qué crisis nombra una pregunta y cuánto cayó el PIB, cuándo se recuperó y cómo cambiaron paro y precios
│   ├── 4_consultar.py      Pregunta al sistema desde la terminal
│   ├── 5_servir.py         Servidor local de la aplicación web: sirve la página y responde sus preguntas
│   ├── 6_evaluar.py        Pasa las preguntas de control por el sistema, sin modelo de lenguaje o con cada uno, y lo mide
│   ├── auditoria.py        Página local para puntuar a mano y a ciegas las respuestas, y cuenta de las notas
│   ├── consulta.py         Decide el camino de cada pregunta, busca, redacta con citas y escribe las referencias
│   ├── registro.py         Registro de consultas (qué se recuperó, qué se envió al modelo, cuánto tardó) y su hoja de Excel
│   ├── series.py           Consulta exacta de un valor y cálculos (variación, acumulado, caída) sin modelo de lenguaje
│   ├── clio.py             Llamada al modelo (Ollama o API de Claude), comprobaciones e indicadores
│   ├── muestra_clio.py     Elige la muestra fija de 60 padres para comparar modelos
│   ├── comparar_modelos.py Pasa la muestra por varios modelos y resume calidad, tiempo y coste
│   ├── lectura_clio.py     Prepara una lectura a ciegas de las respuestas y cuenta sus marcas
│   ├── descargas.py        Peticiones con reintentos y registro de lo descargado
│   ├── troceado.py         Secciones, padres, hijas, ids y comprobaciones
│   ├── prompts.py          Personalidad, esquema de 6 campos, prompts y temperatura
│   └── validar_catalogo.py Comprueba que los CSV de datos están bien hechos
├── evaluation/
│   ├── preguntas_control.csv   Batería de 48 preguntas de control
│   ├── evaluacion_sin_modelo.csv  Camino, búsqueda y cifras de cada pregunta (src/6_evaluar.py, sin modelo)
│   ├── evaluacion_sin_modelo_segunda.csv  Lo mismo, después de corregir los fallos de la primera pasada
│   ├── evaluacion_primera.csv  Las mismas preguntas respondidas por los dos modelos: decisión, citas, espera y coste
│   ├── evaluacion_segunda.csv  Lo mismo, después de corregir los fallos de la primera pasada
│   ├── muestra_clio.csv        Los 60 padres con los que se compararon los modelos
│   ├── comparacion_clio.csv    Recuentos de la comparación, por modelo y origen
│   ├── lectura_clio.csv        Hoja de marcas de la lectura a ciegas
│   ├── comparacion_hijas.csv   Recall@K de cada tamaño de hija, por grupo de preguntas
│   ├── comparacion_busqueda.csv Aciertos de cada manera de buscar, con preguntas generadas y escritas a mano
│   ├── qa_generadas.jsonl      Pares de pregunta y respuesta que escribe el modelo (paso 2)
│   └── preguntas_repaso.csv    Preguntas con el camino o la abstención que se espera de cada una, y qué documentos la responden
├── web/                    Página del chat, escrita a mano en HTML, CSS y JavaScript
│   └── fuentes/            Tipografías de la página, con su licencia
├── tests/
│   ├── prueba_consulta.py      Pruebas de la consulta que no llaman a ningún modelo de lenguaje
│   ├── prueba_servidor.py      Pruebas del servidor local, sin modelo de lenguaje y sin navegador
│   ├── prueba_registro.py      Pruebas del registro de consultas y de su hoja de Excel
│   ├── prueba_evaluar.py       Pruebas de las medidas de la evaluación, con datos fabricados
│   ├── prueba_auditoria.py     Pruebas de la puntuación a mano, con respuestas fabricadas
│   └── prueba_documentos.py    Pruebas del lector de texto plano, con textos fabricados
├── logs/                   Registro de consultas (`consultas.jsonl`). Se genera, no va a git
└── mlruns/                 Métricas de MLflow (paso 6). Se genera, no va a git
```

## Flujo

| Paso | Qué hace | Entrada → Salida |
|---|---|---|
| 1. Extraer | Descarga artículos de Wikipedia (en español y en inglés), páginas web, informes institucionales (PDF), discursos en texto plano (TXT) y series oficiales; trocea cada texto en padres (hasta 400 palabras, para leer y citar) e hijas (30 palabras, para buscar) | APIs → `data/raw/` → `data/processed/` |
| 2. Organizar | Clío (un modelo de lenguaje) rellena los 6 campos de cada padre: título, entidades, dos resúmenes, ecuaciones y pares de pregunta y respuesta | padres → `02_respuestas_clio.jsonl` |
| 3. Tabla | Una fila por padre: id, documento, sección, URL y los 6 campos; el texto original va en `02_conocimiento.json` | → `data/processed/` (BBDD 1) |
| 4. Vectorizar | Un vector por hija (con el título del documento delante) y otro por serie del catálogo, con id estable; la similitud de un padre es la de su mejor hija | hijas y catálogo → `data/vectors/` (BBDD 2) |
| 5. Consultar | Reglas que separan tres caminos: una cifra sale de `observaciones.csv` y se calcula en Python (un periodo se enseña año a año, con su máximo, su mínimo y su variación; «los años setenta» o «la pandemia» se leen como periodo y la respuesta dice qué años ha entendido; de una región se dice qué países incluye y cómo la calcula la fuente) (si ninguna serie la tiene, se miran los documentos y la respuesta lo dice); una explicación (si nombra una crisis, lleva debajo lo que midieron las series: caída del PIB, recuperación, paro y precios) se redacta como un texto seguido, solo con los padres recuperados: los cinco más parecidos por significado que pasan el umbral, como mucho tres del mismo documento, y, si pasa alguno, el mejor por palabras (BM25), que encuentra nombres propios que los vectores no ven (si no pasa ninguno, valen los padres que hablan del nombre por el que se pregunta, como «corralito»); cada hecho lleva su cita, y una frase sin cita solo se queda si enlaza o presenta lo ya citado (el dato sin cita, o la cifra que no está en la evidencia que cita, se quita y la respuesta lo dice; las advertencias sobre las propias evidencias se quedan); una comparación hace las dos cosas. Si las evidencias no traen la respuesta, contesta solo con la frase de abstención | pregunta → respuesta con referencias |
| 6. Evaluar | Pasa las preguntas de control y registra métricas | `evaluation/` → `mlruns/` |

## Instalación (macOS, Apple Silicon)

```bash
conda create -n rag python=3.12 -y
conda activate rag
pip install -r requirements.txt
```

Ollama se instala aparte (app de macOS) y debe estar abierta para usar modelos locales.

## Uso

Copiar `.env.example` a `.env` y escribir en `CORREO_CONTACTO` un correo: Wikipedia y las
fuentes de datos piden que cada petición identifique a quien la hace. En `FRED_API_KEY`
va una clave gratuita de FRED, que se pide en
<https://fred.stlouisfed.org/docs/api/api_key.html>. `API_CLAUDE` solo hace falta para
usar un modelo de la API de Claude, que es de pago; con ella va `MODELO_API_CLAUDE`, el
identificador de ese modelo, que el código no nombra.

```bash
python src/validar_catalogo.py        # comprueba los CSV del catálogo
python src/1_extraer_wikipedia.py     # paso 1: descarga y trocea los artículos del corpus
python src/troceado.py 33437 padres   # mira los padres de un artículo ya descargado
python src/1_extraer_series.py        # paso 1: descarga las series y escribe observaciones.csv
python src/1_extraer_documentos.py    # paso 1: descarga y trocea las páginas web, los PDF y los textos planos del corpus
python src/clio.py dc7d02f6 gemma4:12b   # paso 2: lo que un modelo devuelve con un padre (principio del id y modelo)
python src/comparar_modelos.py --resumen # paso 2: tabla de la comparación de modelos sobre la muestra
python src/2_procesar_conocimiento.py    # pasos 2 y 3: recoge lo pedido, dice lo que falta y escribe la tabla
python src/2_procesar_conocimiento.py --enviar --esperar   # pide al modelo los padres que falten
python src/2_procesar_conocimiento.py --revisar            # 10 padres al azar con su respuesta, para leerlos
python src/comparar_hijas.py          # paso 4 (antes): mide con qué tamaño de hija se recupera mejor
python src/3_vectorizar.py            # paso 4: vectoriza lo que falte, lo guarda en Chroma y lo comprueba
python src/4_consultar.py "¿Por qué se produjo la Gran Depresión?"                # paso 5: una pregunta
python src/4_consultar.py "¿Cuál fue la inflación de España en 2022?" --depurar   # enseña cómo se ha respondido
python src/4_consultar.py             # sin pregunta: las va pidiendo
python src/5_servir.py                # aplicación web: después, abrir http://localhost:8000 en el navegador
python tests/prueba_consulta.py       # pruebas de la consulta, sin modelo de lenguaje (unos segundos)
python src/registro.py                # las últimas consultas del registro, una por línea
python src/registro.py --excel        # escribe logs/respuestas.xlsx con las cinco últimas respuestas
python src/6_evaluar.py               # paso 6: las preguntas de control, sin modelo de lenguaje
python src/6_evaluar.py --pasada prueba   # las mismas, respondidas por cada modelo (la API de Claude es de pago)
python src/auditoria.py               # paso 6: puntuar las respuestas en http://localhost:8001 (--resultado hace las cuentas)
python tests/prueba_servidor.py       # pruebas del servidor local, sin modelo de lenguaje (unos segundos)
python tests/prueba_registro.py       # pruebas del registro y de la hoja de Excel (unos segundos)
python tests/prueba_documentos.py     # pruebas del lector de texto plano (no necesitan datos)
```

La aplicación web es un chat: se escribe la pregunta y, mientras llega la respuesta, la página
va diciendo por qué etapa va el sistema (pregunta leída, evidencias encontradas, redacción,
citas comprobadas). El servidor escucha solo en el propio ordenador (`127.0.0.1`) y responde
con el mismo código que la terminal. El texto se enseña cuando está entero y comprobado, no
letra a letra: antes hay que quitar lo que no lleve cita. Cada cita [n] se puede pulsar: abre
el texto que recibió el modelo, con el fragmento por el que se encontró marcado. Las cifras
de una evolución van en una tabla, y «Cómo se ha respondido» lista los documentos
recuperados con su similitud y enseña, plegado, el texto exacto que se envió al modelo.

Cada pregunta respondida, desde la página o desde la terminal, deja una línea en
`logs/consultas.jsonl`: lo que se entendió de la pregunta, los documentos recuperados, el
prompt enviado, lo que devolvió el modelo, la respuesta final, los segundos y, si se usó la
API, los tokens y el coste. «Exportar a Excel» descarga las cinco últimas respuestas con sus
referencias, o con la indicación de evidencia insuficiente, y una segunda hoja con los
documentos recuperados para cada una. Las tipografías de `web/fuentes/`
(Libre Franklin y Old Standard TT) son libres, con la licencia SIL Open Font License 1.1 que va
en esa carpeta.

Las explicaciones las redacta `MODELO` (en `src/consulta.py`): el modelo de la API de Claude
que nombra `.env`, que es de pago y pide además la clave `API_CLAUDE`. La alternativa sin
conexión ni coste, y lo que redacta si `.env` no nombra ningún modelo, es un
modelo local de Ollama (`gemma4:12b`, descargado con `ollama pull`): en la terminal se elige con
`--modelo gemma4:12b` y en la aplicación web, con el desplegable que hay bajo la caja de la
pregunta. Medido: unos 4 s por explicación con la API y de 15 a 35 s con el modelo local,
según el estado del portátil. Las cifras no pasan por ningún modelo.

Los artículos, las páginas web, los PDF y los textos planos que se procesan son los de `data/catalog/corpus.csv` y
las series, las de `data/catalog/indicadores.csv` (22 series del Banco Mundial, Maddison
Project y FRED), para los ámbitos de `data/catalog/ambitos.csv`: 12 países, las 7 regiones
del Banco Mundial, la Unión Europea, la zona euro y el Mundo.
Lo que ya está descargado no se vuelve a pedir, salvo con `--actualizar` (hace falta al
añadir un ámbito a una serie del catálogo).

La primera vez que se vectoriza, se descarga el modelo de embeddings
(`paraphrase-multilingual-MiniLM-L12-v2`, unos 470 MB, a `~/.cache/huggingface`). El tamaño
de las hijas (`VENTANA` y `PASO`, en `src/troceado.py`) y lo que se les antepone (`PREFIJO`,
en `src/vectores.py`) salen de `evaluation/comparacion_hijas.csv`; si se cambian, hay que
repetir el paso 1 de los textos y `python src/3_vectorizar.py`.

El modelo que rellena los 6 campos es `MODELO`, en `src/clio.py`: el de la API de Claude que
`.env` nombra en `MODELO_API_CLAUDE`. Con él, `--enviar` cuesta dinero: los padres van en un lote (la mitad de precio que de uno
en uno) y las respuestas se recogen cuando el lote termina. Con un modelo de Ollama se
piden de uno en uno en el propio ordenador, sin coste. Sin `--enviar`, el script no pide
nada. Una respuesta guardada vale mientras no cambien el modelo, el prompt ni el texto del
padre.
