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
│   │                       (bilingües) e inventario de fuentes de texto (temas y
│   │                       documentos). Reglas y diccionario de datos en sus README
│   ├── raw/                Se descarga con los scripts del paso 1, no va a git
│   │   ├── wikipedia/      Respuestas tal cual de la API de Wikipedia (paso 1)
│   │   └── series/         Respuestas tal cual de Banco Mundial, FRED, Eurostat...
│   ├── processed/          BBDD 1: tabla de fragmentos y observaciones.csv (paso 3).
│   │                       Se genera, no va a git
│   └── vectors/            BBDD 2: Chroma persistente (paso 4). Se genera, no va a git
├── src/                    Código del sistema
│   ├── prompts.py          Personalidad, esquema de 6 campos, prompts y temperatura
│   └── validar_catalogo.py Comprueba que los CSV de datos están bien hechos
├── evaluation/
│   └── preguntas_control.csv   Batería de preguntas de control
└── mlruns/                 Métricas de MLflow (paso 6). Se genera, no va a git
```

## Flujo

| Paso | Qué hace | Entrada → Salida |
|---|---|---|
| 1. Extraer | Descarga artículos de Wikipedia y series oficiales | APIs → `data/raw/` |
| 2. Organizar | Clío rellena los 6 campos de cada fragmento (temperatura 0,1) | fragmentos → JSON |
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
