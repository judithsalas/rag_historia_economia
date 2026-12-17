# Documentación técnica

Cómo está hecho *La memoria económica*, por qué se eligió cada pieza, cómo se ha medido y qué no sabe hacer. El detalle de cada decisión, con lo que se probó y lo que salió mal, está en la [bitácora](bitacora.md).

1. [Requisitos](#1-requisitos-del-enunciado)
2. [Arquitectura](#2-arquitectura)
3. [Decisiones](#3-decisiones-y-motivos)
4. [Fuentes e ingesta](#4-fuentes-e-ingesta)
5. [Recuperación](#5-recuperación)
6. [Cifras](#6-cifras)
7. [Generación y comprobación](#7-generación-y-comprobación)
8. [Pruebas y resultados](#8-pruebas-y-resultados)
9. [Limitaciones](#9-limitaciones)
10. [Mejoras posibles](#10-mejoras-posibles)

## 1. Requisitos del enunciado

| Requisito | Cómo se cumple | Dónde |
| --- | --- | --- |
| Un único modelo de lenguaje | El de la API de Claude que nombra `.env`. Al preguntar, redacta la explicación y nada más: no calcula, no busca y no navega. La aplicación no ofrece otro. Su uso anterior, al preparar el corpus, está en el apartado 2 | `src/consulta.py`, `.env.example` |
| Solo fuentes incorporadas | Las descargas son un paso previo. Al preguntar no se consulta ninguna API de datos ni la web | `src/1_extraer_*.py` |
| Cifras con consultas reproducibles | Se leen de un CSV con `Decimal` y los cálculos se hacen en Python | `src/series.py` |
| Indicador, país, periodo, unidad y año base | Salen del catálogo y van en cada cifra | `data/catalog/indicadores.csv` |
| Territorios y método de los agregados | De cada región se dice qué países incluye y cómo la calcula la fuente | `data/catalog/ambitos.csv` |
| Dos fuentes con cifras distintas | Se enseñan todas las series del indicador, cada una con su fuente | `src/consulta.py` |
| «No dispongo de evidencia suficiente para responder» | Dos capas, similitud mínima e instrucción al modelo, y una última comprobación en código | apartado 7 |
| Toda afirmación, verificable | Cada hecho lleva su cita; lo que no se puede comprobar se quita antes de enseñarlo | apartado 7 |
| PDF, TXT, descargas, Excel, CSV y base de datos | Todos tienen su lector | apartado 4 |

## 2. Arquitectura

```mermaid
flowchart TD
    subgraph ANTES["Antes de preguntar"]
        W[Wikipedia<br/>es y en] --> P
        H[Páginas web] --> P
        PDF[PDF] --> P
        T[TXT] --> P
        P["Padres<br/>hasta 400 palabras"] --> HI["Hijas<br/>30 palabras"]
        HI --> E["Embeddings<br/>MiniLM multilingüe"] --> C[(Chroma)]
        P --> B[(Índice BM25)]
        S["Banco Mundial, FRED<br/>y Maddison (Excel)"] --> O[(observaciones.csv)]
        K[Catálogo de series] --> E
    end
    subgraph AHORA["Al preguntar"]
        Q([Pregunta]) --> R{"Reglas:<br/>¿qué pide?"}
        R -- explicación --> BU["5 padres por significado<br/>y 1 por palabras"]
        R -- cifras --> CI["Valor exacto<br/>y cálculo en Python"]
        R -- las dos cosas --> BU & CI
        BU --> U{"¿Alguno llega<br/>a 0,55?"}
        U -- no --> A(["No dispongo de evidencia<br/>suficiente para responder"])
        U -- sí --> L["El modelo redacta<br/>con citas"]
        L --> V["El programa comprueba<br/>citas y cifras"]
        V -- no queda nada citado --> A
        V --> RE([Respuesta y referencias])
        CI --> RE
    end
    C --> BU
    B --> BU
    O --> CI
    RE --> LOG[(Registro)] --> X[Excel]
```

La terminal (`src/4_consultar.py`) y la web (`src/5_servir.py`) llaman a la misma función, `consulta.responder`: responden igual.

### Qué se envía al modelo

Una sola llamada por pregunta, y solo si hace falta una explicación. Lleva las instrucciones (`PROMPT_RESPONDER`, en `src/prompts.py`), el texto de hasta seis padres numerados y la pregunta. No recibe las cifras de las series, ni herramientas, ni el resto del corpus. El texto exacto queda en el registro y se puede ver en la página, en «Cómo se ha respondido».

El mismo modelo se usó una vez antes, para ordenar el corpus: de cada padre sacó título, entidades, resúmenes y preguntas (`src/2_procesar_conocimiento.py`). Esa tabla **no interviene en las respuestas**. Sirve para medir la búsqueda, porque da 11.621 preguntas de las que se sabe qué texto las contesta.

### Configuración del modelo

| | API de Claude, el de la aplicación | Modelo local, solo para comparar |
| --- | --- | --- |
| Modelo | El que nombra `MODELO_API_CLAUDE` en `.env` | `gemma4:12b`, en Ollama |
| Entrada | Un solo mensaje, sin herramientas ni conversación anterior | Igual |
| Temperatura | No se puede fijar en este modelo | 0,1, con semilla fija |
| Razonamiento | Esfuerzo bajo | Desactivado |
| Tope de la respuesta | 8.000 tokens, con el razonamiento | 1.536 tokens, en un contexto de 8.192 |
| Velocidad | Modo rápido; si llega a su límite, velocidad normal | La del ordenador |

Los valores están en `src/consulta.py`, `src/clio.py` y `src/prompts.py`. Si `.env` no nombra ningún modelo de la API, el local pasa a ser el único.

## 3. Decisiones y motivos

| Decisión | Elección | Por qué | Qué se descartó |
| --- | --- | --- | --- |
| Tamaño del texto | Se busca en hijas de 30 palabras y se lee el padre, de hasta 400 | Vectorizar el padre entero da un Recall@4 del 44,5 %; con hijas de 30 palabras, del 80,2 % | 15 configuraciones más ([tabla](../evaluation/comparacion_hijas.csv)) |
| Embeddings | `paraphrase-multilingual-MiniLM-L12-v2`, 384 dimensiones | Cruza de idioma: pregunta en español, texto en inglés. Cabe en un portátil. Solo lee 128 tokens, otra razón para usar hijas cortas | No se han comparado otros modelos |
| Búsqueda | Cinco padres por significado y uno por palabras (BM25) | Los vectores fallan con nombres propios, como «corralito». Con seis textos y el mismo tope, cambiar el último por el mejor por palabras sube el Recall del 83,6 % al 91,1 % ([tabla](../evaluation/comparacion_busqueda.csv)) | Fusionar las dos listas (RRF): BM25 no cruza de idioma y hunde los textos en inglés |
| Top-K | Seis: cinco y uno | Con cuatro y uno, el Recall es del 90,2 %; con cinco y uno, del 91,5 % sin tope y del 91,1 % con el tope de tres por documento. Cada texto más alarga el prompt | Cuatro y dos, con el mismo tope: 91,5 %, pero acierta algo menos con los textos en inglés (82,2 % frente a 83,2 %) |
| Tope por documento | Tres padres como mucho | Las preguntas amplias necesitan varias fuentes | Sin tope: 91,5 % de Recall en vez de 91,1 %, pero con menos documentos distintos |
| Base vectorial | Chroma | Guarda en disco los vectores con sus metadatos y un identificador estable, así que repetir el proceso no duplica nada | FAISS, la otra opción de la guía: es un índice, y los metadatos y el guardado quedan por hacer |
| Almacenamiento de las cifras | Un CSV con claves comprobadas por `validar_catalogo.py` | Son 20.539 filas: caben en memoria, se leen con cualquier programa y conservan las cifras de la fuente | Una base SQL: útil con más datos o con varias personas escribiendo a la vez |
| Actualizar el corpus | Se repiten los scripts de extracción y `3_vectorizar.py` | El identificador de un texto depende de su revisión. Si cambia algo, se rehacen los vectores y se borran los que sobran; si no, no se calcula nada | Actualizar al preguntar: el enunciado excluye las consultas externas |
| Elegir el camino | Reglas escritas | La misma pregunta toma siempre el mismo camino, y se puede probar | Que lo decida el modelo |
| Cifras | Consulta exacta, aparte del modelo | Un modelo puede inventar o calcular mal | Vectorizar las tablas como texto |
| Modelo que redacta | API de Claude | Unos 3 s por explicación, frente a unos 18 s de `gemma4:12b` en el portátil, y más fiel a los textos (apartado 8) | `gemma4:12b`, en local. Modelos más pequeños: más nombres y cifras que no estaban en el texto ([tabla](../evaluation/comparacion_clio.csv)) |
| Evaluación | Preguntas de control, pruebas automáticas y notas a ciegas, con todo en MLflow | Recuperación y respuesta se miden por separado, para saber cuál falla | Una sola nota global |
| Interfaz | HTML, CSS y JavaScript sin bibliotecas, con un servidor local en Starlette | Control de las citas y del progreso, y nada que compilar | |

## 4. Fuentes e ingesta

Cada documento y cada serie, con su dirección, licencia y fecha de descarga, está en el [inventario de fuentes](inventario_fuentes.md).

| Formato | Qué hay | Cómo se lee |
| --- | --- | --- |
| Descargas | 230 artículos de Wikipedia (173 en español y 57 en inglés) y 10 páginas web | `1_extraer_wikipedia.py` y `1_extraer_documentos.py` |
| PDF | Informe del Banco de España sobre la crisis de 2008-2014 | `1_extraer_documentos.py`: solo el cuerpo del texto, con la página de cada palabra |
| TXT | Discurso inaugural de Roosevelt (1933) y mensajes de Hoover al Congreso (1929-1932) | `1_extraer_documentos.py` |
| Excel | Maddison Project Database 2023 | `1_extraer_series.py` |
| CSV | `observaciones.csv`: las 22 series en un solo formato, y el catálogo | `1_extraer_series.py`, `series.py` |
| Base vectorial | 45.814 hijas y 22 series | `3_vectorizar.py` |

- **Lo descargado se guarda tal cual**, con su dirección, su fecha y su huella SHA-1. Si alguien lo toca, el programa para.
- **Un padre nunca mezcla dos secciones principales** y lleva un identificador estable: depende de la página, la revisión, la sección y su número.
- **Las series comparten un formato largo**: indicador, ámbito, periodo, valor y fecha. Un dato ausente no tiene fila, para no confundirlo con un cero.

```mermaid
erDiagram
    FUENTES ||--o{ INDICADORES : publica
    INDICADORES ||--o{ OBSERVACIONES : mide
    AMBITOS ||--o{ OBSERVACIONES : "se refiere a"
    INDICADORES {
        string indicador_id PK
        string concepto
        string unidad
        string precios
        string agregacion
        string fuente_id FK
    }
    AMBITOS {
        string codigo_ambito PK
        string nombre_es
        string composicion
    }
    OBSERVACIONES {
        string indicador_id FK
        string codigo_ambito FK
        string periodo
        decimal valor
        date fecha_extraccion
    }
```

## 5. Recuperación

La similitud de un padre P con una pregunta q es la de su mejor hija:

$$\text{sim}(q, P) = \max_{h \in P} \cos(\mathbf{q}, \mathbf{h})$$

Los vectores tienen norma 1, así que el coseno es el producto escalar.

1. Se piden 12 candidatos por significado. Si la pregunta nombra un año, pasan delante los que lo mencionan.
2. Entran los cinco primeros, con un máximo de tres del mismo documento. Los que no llegan a 0,55 se descartan.
3. Si alguno llega, se añade el mejor por palabras (BM25) que no estuviera ya.
4. Si no llega ninguno, se busca el nombre propio por el que se pregunta. Solo valen los padres que hablan de él y no los que lo mencionan de paso.

**De dónde sale el 0,55.** No pierde ninguna de las 58 preguntas escritas a mano que tienen respuesta, y de las 11.621 generadas pierde el 1,0 %. Con 0,60 perdería casi el triple. No basta por sí solo: separa lo que no es economía, no lo que falta en el corpus.

## 6. Cifras

El vector solo sirve para saber de qué serie habla la pregunta. El valor se lee del fichero y se calcula según lo que mide:

| La serie mide | Cambio entre dos años | Fórmula |
| --- | --- | --- |
| Un nivel o un índice | Variación en % | $100 \cdot (x_b / x_a - 1)$ |
| Una tasa de variación | Acumulado, componiendo factores | $100 \cdot \left(\prod_{t=a+1}^{b} (1 + r_t/100) - 1\right)$ |
| Una proporción, como el paro | Diferencia en puntos | $x_b - x_a$ |

Una pregunta sobre un periodo da la tabla año a año, con máximo, mínimo y variación. Si una explicación nombra una crisis, debajo van la caída del PIB, los años hasta recuperarlo y el cambio del paro y de los precios. No se calcula la variación de un tipo de cambio si la moneda cambió en medio, como la peseta y el euro en 1999.

## 7. Generación y comprobación

El modelo redacta solo con las evidencias y cita cada hecho. Después, el programa comprueba frase a frase:

- La cita tiene que ser de una evidencia que existe.
- Cada cifra tiene que estar en la evidencia citada, contando la escala: «13.3 billion» son 13.300 millones.
- Una frase sin cita solo se queda si enlaza lo ya citado o advierte de un límite de las evidencias. Si añade algo, se quita, y la respuesta lo dice.

**La abstención tiene dos capas y una última comprobación.** Si ningún texto se parece bastante, no se llama al modelo. Si los textos no contestan, el modelo tiene orden de dar la frase exacta. Y si aun así responde con rodeos o sin ninguna cita válida, el programa pone la frase.

Cada consulta queda en `logs/consultas.jsonl`: lo recuperado, el prompt enviado, la respuesta en bruto, la final, los segundos, los tokens y el coste.

## 8. Pruebas y resultados

**La batería** ([`preguntas_control.csv`](../evaluation/preguntas_control.csv)) tiene 48 preguntas: las 8 del enunciado, 25 escritas para cubrir temas y tipos, y 15 que generó un modelo sin ver el corpus, sacadas por sorteo y sin retocar. Incluye preguntas sin respuesta y con una premisa falsa.

Se pasó dos veces. La **primera** es la medida limpia. Con sus fallos a la vista se corrigió el sistema y se repitió: la **segunda** dice cómo está ahora, pero es optimista, porque esas preguntas ya se habían visto.

| | API de Claude | | `gemma4:12b` | |
| --- | :---: | :---: | :---: | :---: |
| | primera | segunda | primera | segunda |
| Responde cuando la base tiene la respuesta | 36/37 | 34/37 | 34/37 | 36/37 |
| Se abstiene cuando no la tiene | 3/8 | **7/8** | 6/8 | 7/8 |
| Cita algún documento esperado | 19/22 | 19/22 | 18/22 | 21/22 |
| Segundos por explicación, mediana | 3,2 | 3,1 | 19,5 | 17,9 |
| Coste de las 48 | 2,02 $ | 2,15 $ | 0 $ | 0 $ |

La recuperación, aparte, en las 22 preguntas con documentos esperados:

| | Primera pasada | Segunda |
| --- | :---: | :---: |
| Recall@K: documentos esperados que se encuentran | 0,68 | **0,81** |
| Precision@K: evidencias que son de un documento esperado | **0,61** | 0,58 |

La precisión es una cota baja: cuenta como fallo cualquier documento que no se apuntó de antemano, aunque sirva. Elegir el camino, buscar y leer las cifras tarda 0,05 s de mediana; el resto de la espera es la redacción.

Sin modelo, en la segunda pasada: al menos un documento esperado llega al modelo en 22 de 22 preguntas, y las 200 cifras leídas coinciden con su fichero.

**Estas tablas no dicen si lo que cuenta cada respuesta es verdad.** Miden si se responde, si se cita y si las cifras están en su fuente. Para eso se puntuaron de 0 a 2 las explicaciones de 12 preguntas: cuatro de cada grupo, al azar entre las que contestan los dos modelos.

| Media de 0 a 2 | Exactitud | Fidelidad | Relevancia | Completitud |
| --- | :---: | :---: | :---: | :---: |
| API de Claude | 1,58 | 2,00 | 2,00 | 1,67 |
| `gemma4:12b` | 1,50 | 1,50 | 1,83 | 1,17 |

La API suma más en 8 de las 12 preguntas y empatan en 4. Cómo leer estas notas:

- **Las puso un modelo de lenguaje, no una persona.** Leyó cada respuesta con sus textos citados, sin saber de qué modelo era, y explicó cada nota por debajo de 2. Después se comprobó que las frases que señala están en las respuestas y en los textos.
- **Son pocas y pueden tener sesgo.** Son 12 preguntas, y un modelo puede preferir las respuestas parecidas a las suyas. Las notas y sus motivos están en la [tabla](../evaluation/auditoria_segunda_por_modelo_resultado.csv).
- **La API pierde exactitud por sus fuentes.** En sus cinco respuestas con un error, el error ya estaba en el artículo citado. Por ejemplo, Wikipedia da las exportaciones de México en «millones» de dólares cuando son miles de millones, y la respuesta lo copia con su cita.
- **`gemma4:12b` añade errores propios.** El peor: atribuye la crisis griega a una burbuja inmobiliaria, cuando el texto lo dice de otros países sin nombrarlos.

`src/auditoria.py` abre la misma hoja para que la puntúe una persona, con las notas en un fichero aparte.

Todo lo medido se puede comparar en MLflow: 16 tamaños de hija, 18 maneras de buscar y las dos pasadas.

**Las pruebas automáticas** (`tests/`) no llaman a ningún modelo. Cubren el camino de cada pregunta, los cálculos, la comprobación de citas, el servidor, el registro y la propia evaluación.

## 9. Limitaciones

- **Wikipedia pesa mucho.** Son 230 de los 243 documentos, y es una fuente secundaria. Solo hay un informe en PDF.
- **Una cita no garantiza que el dato sea cierto.** Si el documento se equivoca, la respuesta repite el error, con su fuente. Contrastar varias fuentes sobre lo mismo sería la mejora principal.
- **Antes de 1960 hay pocas cifras.** PIB per cápita y población de 12 países (Maddison), y varias series de Estados Unidos (FRED). De la inflación alemana de 1923, por ejemplo, solo hablan los textos.
- **La comprobación no entiende lo que lee.** Detecta una cita que no existe o una cifra ajena, pero no una frase sin cifras que interprete mal su fuente. Al leer respuestas del modelo local se vio un error así, sobre quién impuso el embargo de 1973.
- **A veces calla de más.** Si el modelo empieza por lo que falta, se da la frase de abstención aunque tuviera parte de la respuesta. Se prefiere a responder a medias.
- **Encontrar el documento no es encontrar el pasaje.** El mensaje de Hoover de 1929 se recupera, pero no el párrafo sobre el arancel.
- **Las preguntas generadas favorecen a la búsqueda por palabras**, porque repiten las del texto. Sirven para comparar opciones, no como nota del sistema.
- **Cada pregunta se interpreta sola.** No entiende «¿y en Francia?» después de otra.
- **Con la API, los textos recuperados salen del ordenador** y hace falta conexión. Un modelo local evitaría las dos cosas, a cambio de esperar más.
- **La temperatura no se puede fijar en el modelo de la API**, así que la misma pregunta puede dar frases distintas.

## 10. Mejoras posibles

1. **Más informes institucionales y artículos académicos en PDF**, para depender menos de Wikipedia. El lector ya existe: cada PDF nuevo necesita su ficha con las páginas útiles.
2. **Contrastar fuentes sobre un mismo hecho** y avisar cuando no coinciden, como ya se hace con las series.
3. **Una segunda lectura de cada frase** contra su evidencia, para detectar las que cambian el sentido sin llevar cifras. Alargaría la espera.
4. **Series históricas de más países** antes de 1960.
5. **Comparar otros modelos de embeddings**, con las mismas preguntas.
6. **Una batería nueva**, escrita por otra persona y sin usar al desarrollar.
7. **Recordar la pregunta anterior** en la conversación.
