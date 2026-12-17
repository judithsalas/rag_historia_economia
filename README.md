<div align="center">

# La memoria económica

### Pregunta por la economía de 1900 a hoy.<br>Cada dato lleva su fuente y, si no hay evidencia, lo dice.

![Python](https://img.shields.io/badge/Python-3.12-15233b)
![Modelo](https://img.shields.io/badge/LLM-API%20de%20Claude-1d5a46)
![Embeddings](https://img.shields.io/badge/Embeddings-MiniLM%20multiling%C3%BCe-1d5a46)
![Vectores](https://img.shields.io/badge/Vectores-Chroma-1d5a46)
![Métricas](https://img.shields.io/badge/M%C3%A9tricas-MLflow-1d5a46)

**Caso práctico de Aprendizaje Automático · 4.º de Ingeniería Matemática · UAX · 2026–2027**

<img src="docs/img/aplicacion.png" alt="La aplicación: una respuesta sobre el Plan Marshall con sus citas y, al lado, el texto original de la evidencia 6 con el fragmento marcado" width="900">

</div>

---

## Qué hace

Le preguntas, por ejemplo, *«¿Qué relación existió entre las crisis del petróleo y la inflación de los años setenta?»* y:

1. **Busca en su propio corpus**, nunca en internet: 243 documentos en español y en inglés.
2. **Redacta la explicación con citas.** Al pulsar un [n] se abre el texto original, con el fragmento que respondió a la búsqueda marcado.
3. **Lee las cifras de series oficiales y las calcula en Python.** El modelo de lenguaje no las toca.
4. **Quita lo que no puede comprobar** y, si no queda nada que lo respalde, contesta:
   > No dispongo de evidencia suficiente para responder.

<table>
<tr>
<td align="center"><b>243</b><br><sub>documentos</sub></td>
<td align="center"><b>1,08 millones</b><br><sub>de palabras</sub></td>
<td align="center"><b>45.814</b><br><sub>fragmentos indexados</sub></td>
<td align="center"><b>22</b><br><sub>series estadísticas</sub></td>
<td align="center"><b>20.539</b><br><sub>datos</sub></td>
<td align="center"><b>22</b><br><sub>países y regiones</sub></td>
</tr>
</table>

## Cómo responde

```mermaid
flowchart LR
    P([Pregunta]) --> R{"Reglas:<br/>¿qué pide?"}
    R -- explicación --> B["Búsqueda<br/><sub>5 por significado<br/>y 1 por palabras</sub>"]
    R -- cifras --> S["Series<br/><sub>valor exacto<br/>y cálculo en Python</sub>"]
    B --> U{"¿Hay<br/>evidencia?"}
    U -- no --> A(["No dispongo de evidencia<br/>suficiente para responder"])
    U -- sí --> L["El modelo redacta<br/><sub>con citas [n]</sub>"]
    L --> V["El programa comprueba<br/><sub>citas y cifras</sub>"]
    V --> F([Respuesta y referencias])
    S --> F

    classDef modelo fill:#f3e3c2,stroke:#a8741a,color:#15233b
    classDef codigo fill:#dfe9e3,stroke:#1d5a46,color:#15233b
    class L modelo
    class B,S,V codigo
```

El modelo de lenguaje interviene **una vez**: para redactar con los textos que se le dan. Elegir el camino, buscar, calcular y comprobar lo hace el programa.

<details>
<summary><b>La búsqueda, por dentro</b></summary>
<br>

<img src="docs/img/arquitectura.png" alt="Diapositiva de la arquitectura. A la izquierda, el indexado de los textos y las series. A la derecha, la respuesta: un enrutador por reglas separa los textos, que se buscan por significado y por palabras, de las cifras, que se consultan y se calculan en Python" width="900">

- **Padres e hijas.** Se busca en fragmentos de 30 palabras (hijas), pero el modelo lee el trozo entero del que salen (el padre, de hasta 400). Con hijas, el texto correcto está entre los cuatro primeros el 80 % de las veces; vectorizando el padre, el 45 %.
- **Embeddings** `paraphrase-multilingual-MiniLM-L12-v2`, de 384 dimensiones: una pregunta en español encuentra textos en inglés.
- **Cinco padres por significado y uno por palabras** (BM25), que acierta con nombres propios que los vectores no ven, como «corralito». Como mucho, tres del mismo documento.
- **Similitud mínima de 0,55.** Si nada llega, no se llama al modelo.

</details>

## Reglas del caso y cómo se cumplen

| Regla | Cómo se cumple |
| --- | --- |
| **Un único modelo de lenguaje** | El de la API de Claude que nombra `.env`. La aplicación no ofrece otro |
| **Solo fuentes incorporadas** | Las descargas son un paso previo. Al preguntar no se consulta ninguna web |
| **Todo verificable** | El programa comprueba que cada cita exista y que cada cifra esté en el texto citado |
| **Cifras reproducibles** | Salen de [`src/series.py`](src/series.py), con su unidad, periodo, año base y fuente |
| **Agregados explicados** | De cada región se dice qué países incluye y cómo la calcula la fuente |
| **Formatos** | PDF, TXT, descargas con su dirección y fecha, Excel, CSV y base vectorial (Chroma) |

## Resultados

48 preguntas de control: las 8 del enunciado, 25 escritas para cubrir temas y 15 generadas sin ver el corpus. La aplicación usa la API de Claude; el modelo local se midió solo para comparar.

| | API de Claude | `gemma4:12b`, en local |
| --- | :---: | :---: |
| Responde cuando la base tiene la respuesta | 34/37 | **36/37** |
| Se abstiene cuando no la tiene | **7/8** | **7/8** |
| Cita algún documento esperado | 19/22 | **21/22** |
| Segundos por explicación (mediana) | **3,1** | 17,9 |

Las 200 cifras leídas coinciden con su fichero. Es la segunda pasada, hecha después de corregir los fallos de la primera con estas mismas preguntas, así que es optimista: en la primera, la API se abstenía en 3 de 8. Las dos pasadas están en la [documentación](docs/arquitectura.md#8-pruebas-y-resultados).

Las explicaciones de 12 preguntas se puntuaron además de 0 a 2, a ciegas:

| | Exactitud | Fidelidad | Relevancia | Completitud |
| --- | :---: | :---: | :---: | :---: |
| API de Claude | 1,58 | **2,00** | **2,00** | **1,67** |
| `gemma4:12b`, en local | 1,50 | 1,50 | 1,83 | 1,17 |

Las notas las puso **un modelo de lenguaje, no una persona**, con los textos citados delante y sin saber de quién era cada respuesta. Son orientativas.

## Puesta en marcha

**Requisitos:** macOS o Windows, [Git](https://git-scm.com), conda ([Miniconda](https://www.anaconda.com/docs/getting-started/miniconda/main) o similar) y, solo para repetir la comparación con un modelo local, [Ollama](https://ollama.com).

**En macOS**, en la Terminal:

```bash
git clone https://github.com/judithsalas/rag_historia_economia.git
cd rag_historia_economia
conda create -n rag python=3.12 -y
conda activate rag
pip install -r requirements.txt
cp .env.example .env
open -e .env
```

**En Windows**, en **Anaconda PowerShell Prompt** (se instala con Miniconda):

```powershell
git clone https://github.com/judithsalas/rag_historia_economia.git
cd rag_historia_economia
conda create -n rag python=3.12 -y
conda activate rag
conda env config vars set PYTHONUTF8=1   # para que las tildes se lean y se escriban bien
conda activate rag                       # otra vez, para que lo anterior tenga efecto
pip install -r requirements.txt
copy .env.example .env
notepad .env
```

A partir de aquí, las órdenes `python …` son las mismas en los dos sistemas. El proyecto se ha desarrollado y probado en macOS; el código no depende de nada propio de ese sistema, pero en Windows no se ha probado.

En `.env` van un correo de contacto (lo piden Wikipedia y las fuentes de datos), una [clave gratuita de FRED](https://fred.stlouisfed.org/docs/api/api_key.html) y la clave de la API de Claude, que es de pago, con el identificador del modelo. Si no se nombra ninguno, el único modelo pasa a ser uno local de Ollama: `ollama pull gemma4:12b`.

**1. Construir el corpus** (una vez; los datos no están en el repositorio)

```bash
python src/1_extraer_wikipedia.py     # artículos
python src/1_extraer_documentos.py    # páginas web, PDF y TXT
python src/1_extraer_series.py        # series estadísticas
python src/3_vectorizar.py            # base vectorial; la primera vez descarga el modelo de embeddings (470 MB)
```

Lo ya descargado no se vuelve a pedir, salvo con `--actualizar` en las series. Wikipedia cambia: una descarga nueva puede traer revisiones distintas de las del [inventario](docs/inventario_fuentes.md).

**2. Usar la aplicación**

Lo más sencillo: doble clic en `abrir.command` (macOS) o en `abrir.bat` (Windows). Se abre sola en el navegador, en `http://localhost:8000`, y solo se ve desde ese ordenador. Para cerrarla, se cierra la ventana de la terminal. El fichero `web/index.html` no funciona abierto directamente: es solo la página, sin el sistema detrás.

Desde la terminal:

```bash
python src/5_servir.py                                              # web: abrir http://localhost:8000
python src/4_consultar.py "¿Por qué se produjo la Gran Depresión?"  # terminal
python src/registro.py --excel                                      # las cinco últimas respuestas, en Excel
```

La web enseña por qué etapa va la respuesta. «Cómo se ha respondido» lista los documentos recuperados con su similitud y el texto exacto que se envió al modelo. «Exportar a Excel» descarga las cinco últimas respuestas con sus referencias.

**3. Evaluar**

```bash
python src/6_evaluar.py --salida evaluation/prueba.csv   # las 48 preguntas, sin modelo de lenguaje
python src/6_evaluar.py --pasada prueba     # respondidas por cada modelo (unos 2 $ de API)
python src/auditoria.py                     # puntuar respuestas a ciegas: http://localhost:8001
python src/metricas.py                      # lleva las tablas a MLflow
```

Las pruebas automáticas, que no gastan:

```bash
for f in tests/prueba_*.py; do python "$f"; done                          # macOS
```

```powershell
Get-ChildItem tests\prueba_*.py | ForEach-Object { python $_.FullName }   # Windows
```

<details>
<summary><b>Pasos opcionales: los experimentos que decidieron la configuración</b></summary>

```bash
python src/validar_catalogo.py                            # comprueba los CSV escritos a mano
python src/2_procesar_conocimiento.py                     # tabla de conocimiento: dice qué falta
python src/2_procesar_conocimiento.py --enviar --esperar  # pide lo que falte (API de pago)
python src/comparar_hijas.py                              # tamaño de los fragmentos
python src/comparar_busqueda.py                           # maneras de buscar
python src/inventario.py                                  # rehace docs/inventario_fuentes.md
python src/preparar_muestra.py                            # rehace la muestra web
```

La tabla de conocimiento no hace falta para responder: da las preguntas con las que se mide la búsqueda.

</details>

<details>
<summary><b>Publicar la muestra web</b></summary>
<br>

El sistema completo se ejecuta en un ordenador: necesita la base vectorial y los embeddings. La carpeta `web/` se puede publicar sola, por ejemplo en Vercel, con `web` como directorio raíz y sin compilación. Al no encontrar el servidor, la página ofrece 14 preguntas con las respuestas que el sistema ya dio (`web/muestra.json`). De los documentos con derechos reservados solo se enlaza el original.

</details>

## Estructura del repositorio

```text
rag_historia_economia/
├── src/                          Código
│   ├── 1_extraer_*.py              Descarga y trocea documentos y series (los únicos que usan las fuentes)
│   ├── 2_procesar_conocimiento.py  Tabla de conocimiento de cada texto
│   ├── 3_vectorizar.py             Base vectorial
│   ├── 4_consultar.py              Preguntar desde la terminal
│   ├── 5_servir.py                 Servidor local de la web
│   ├── 6_evaluar.py                Preguntas de control
│   ├── consulta.py                 Camino, búsqueda, redacción y comprobación
│   ├── series.py · crisis.py       Cifras exactas y cálculos
│   ├── palabras.py · vectores.py   Las dos búsquedas
│   ├── prompts.py                  Instrucciones al modelo y similitud mínima
│   ├── registro.py                 Registro de consultas y Excel
│   ├── auditoria.py · metricas.py  Notas de las respuestas y MLflow
│   └── comparar_*.py               Experimentos
├── abrir.command · abrir.bat    Abren la aplicación con doble clic
├── web/                          La página, en HTML, CSS y JavaScript
├── data/catalog/                 Qué documentos y series se usan, y sus metadatos
├── evaluation/                   Preguntas y resultados
├── tests/                        Pruebas automáticas
├── docs/                         Documentación técnica, inventario y bitácora
├── presentation/                 Diapositiva de la arquitectura
└── requirements.txt
```

`data/raw/`, `data/processed/`, `data/vectors/`, `logs/` y `mlruns/` se generan al ejecutar y no están en el repositorio.

## Documentación

| Documento | Contenido |
| --- | --- |
| [`docs/arquitectura.md`](docs/arquitectura.md) | Arquitectura, decisiones, ingesta, recuperación, generación, pruebas y limitaciones |
| [`docs/inventario_fuentes.md`](docs/inventario_fuentes.md) | Cada documento y cada serie, con su dirección, licencia y fecha de descarga |
| [`docs/bitacora.md`](docs/bitacora.md) | Lo aprendido en cada paso, incluidos los errores |
| [`data/catalog/README.md`](data/catalog/README.md) | Diccionario de datos del catálogo |

## Limitaciones

- 230 de los 243 documentos son de Wikipedia, una fuente secundaria.
- Antes de 1960 solo hay cifras de PIB per cápita y población de 12 países, y varias series de Estados Unidos.
- Si un documento se equivoca, la respuesta repite su error, con su cita.
- El programa detecta una cita inexistente o una cifra ajena, pero no una frase sin cifras que interprete mal su fuente.
- Cada pregunta se responde por separado: no recuerda la anterior.

La lista completa está en la [documentación](docs/arquitectura.md#9-limitaciones).

---

<div align="center">
<sub>Fuentes: Wikipedia (español e inglés), Office of the Historian, The American Presidency Project, G7 Information Centre, Proyecto Gutenberg, Banco de España, Banco Mundial, FRED y Maddison Project. Tipografías Libre Franklin y Old Standard TT, con licencia SIL Open Font 1.1.</sub>
</div>
