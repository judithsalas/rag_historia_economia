# RAG de Historia de la Economía (siglos XX y XXI)

Caso práctico de Aprendizaje Automático (4.º Ingeniería Matemática, UAX).
Asistente que responde preguntas de historia económica citando la fuente de cada
afirmación y de cada cifra. Si no tiene evidencias, responde:
"No dispongo de datos vectoriales sobre este suceso."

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
│   │   ├── documentos/     Páginas web y PDF tal cual y su registro de descargas (paso 1)
│   │   └── series/         Respuestas tal cual del Banco Mundial, Maddison y FRED, y el
│   │                       registro de descargas con la huella de cada una (paso 1)
│   ├── processed/          Padres e hijas de cada texto y observaciones.csv con las
│   │                       series (paso 1); BBDD 1: tabla de fragmentos (paso 3). Se
│   │                       genera, no va a git
│   └── vectors/            BBDD 2: Chroma persistente (paso 4). Se genera, no va a git
├── src/                    Código del sistema
│   ├── 1_extraer_wikipedia.py  Descarga los artículos del corpus y escribe padres e hijas
│   ├── 1_extraer_series.py Descarga las series del catálogo y escribe observaciones.csv
│   ├── 1_extraer_documentos.py  Descarga las páginas web y los PDF del corpus y escribe sus padres e hijas
│   ├── descargas.py        Peticiones con reintentos y registro de lo descargado
│   ├── troceado.py         Secciones, padres, hijas, ids y comprobaciones
│   ├── prompts.py          Personalidad, esquema de 6 campos, prompts y temperatura
│   └── validar_catalogo.py Comprueba que los CSV de datos están bien hechos
├── evaluation/
│   └── preguntas_control.csv   Batería de preguntas de control
└── mlruns/                 Métricas de MLflow (paso 6). Se genera, no va a git
```

## Flujo

| Paso | Qué hace | Entrada → Salida |
|---|---|---|
| 1. Extraer | Descarga artículos de Wikipedia (en español y en inglés), páginas web e informes institucionales (PDF) y series oficiales; trocea cada texto en padres (hasta 400 palabras, para leer y citar) e hijas (75 palabras, para buscar) | APIs → `data/raw/` → `data/processed/` |
| 2. Organizar | Clío rellena los 6 campos de cada padre (temperatura 0,1) | padres → JSON |
| 3. Tabla | Una fila por fragmento: id, URL, revisión, texto original y los 6 campos | → `data/processed/` (BBDD 1) |
| 4. Vectorizar | Embeddings + id de cada fragmento | BBDD 1 → `data/vectors/` (BBDD 2) |
| 5. Consultar | Recupera, aplica el umbral de similitud y responde citando | pregunta → respuesta con referencias |
| 6. Evaluar | Pasa las preguntas de control y registra métricas | `evaluation/` → `mlruns/` |

## Instalación (macOS, Apple Silicon)

```bash
conda create -n rag python=3.12 -y
conda activate rag
pip install -r requirements.txt
```

Ollama se instala aparte (app de macOS) y debe estar abierta.

## Uso

Copiar `.env.example` a `.env` y escribir en `CORREO_CONTACTO` un correo: Wikipedia y las
fuentes de datos piden que cada petición identifique a quien la hace. En `FRED_API_KEY`
va una clave gratuita de FRED, que se pide en
<https://fred.stlouisfed.org/docs/api/api_key.html>.

```bash
python src/validar_catalogo.py        # comprueba los CSV del catálogo
python src/1_extraer_wikipedia.py     # paso 1: descarga y trocea los artículos del corpus
python src/troceado.py 33437 padres   # mira los padres de un artículo ya descargado
python src/1_extraer_series.py        # paso 1: descarga las series y escribe observaciones.csv
python src/1_extraer_documentos.py    # paso 1: descarga y trocea las páginas web y los PDF del corpus
```

Los artículos, las páginas web y los PDF que se procesan son los de `data/catalog/corpus.csv` y
las series, las de `data/catalog/indicadores.csv` (22 series del Banco Mundial, Maddison
Project y FRED).
Lo que ya está descargado no se vuelve a pedir, salvo con `--actualizar`.
