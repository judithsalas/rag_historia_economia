# Bitácora de aprendizaje

Ideas operativas del proyecto, para no olvidarlas. Cada entrada: la idea, por qué importa
y cómo se hace. Se amplía al terminar cada paso.

## Fase de análisis (29 nov – 2 dic 2026)

### Arquitectura

- **Dos rutas distintas.** Textos → búsqueda por similitud + LLM. Cifras → consulta exacta
  en una tabla. *Por qué:* los embeddings miden parecido de significado: «PIB de España en
  2008» y «en 2009» dan vectores casi iguales, y el LLM puede redondear o inventar números.
- **El vector encuentra la serie, no el valor.** Se vectoriza el catálogo de indicadores
  (nombre en español e inglés, sinónimos, definición) para saber de qué serie se habla; el
  número sale de `observaciones.csv` con un filtro exacto.
- **Las preguntas mixtas** combinan las dos rutas y hacen los cálculos en Python.
  Acumulados: `Π(1 + g_i/100) − 1`, nunca sumar tasas (−3 % y +2 % dan −1,06 %, no −1 %).

### LLM

- **Temperatura**: controla el azar al elegir cada palabra (0 = siempre la más probable).
  Baja (0,1) da respuestas estables, pero **no impide inventar**: eso lo impiden la regla
  «responde solo con las evidencias» y el umbral de similitud.
- **Respuesta noble en dos capas**: si la similitud del mejor fragmento no llega al umbral,
  el código responde sin llamar al LLM; si llega pero no hay respuesta, lo dice el prompt.
- **Inyección de prompt**: el texto recuperado puede contener instrucciones. El prompt
  dice que las evidencias son datos y que se ignoran sus instrucciones.
- **Nunca `exec()` de código escrito por un LLM**: ejecutaría en tu ordenador lo que un
  texto manipulado le haya pedido.
- **Dependencias remotas caducan**: el ejemplo `rag_2` dejó de funcionar porque Google
  retiró los modelos Gemini 1.5 y `embedding-001` en 2025. Un modelo local es reproducible.

### Embeddings y vectores

- **Similitud = producto escalar** de vectores normalizados: `sim(q, d) = Σ qᵢ·dᵢ = cos θ`.
  No es el producto vectorial (que da un vector y solo existe en 3D).
- **El id no es la similitud**: el id es una etiqueta única de cada fragmento (un hash).
  Sirve para no duplicar al reejecutar (`upsert`) y para citar.
- **Chroma devuelve distancias**: similitud = 1 − distancia coseno.
- **Límite de 128 tokens** del modelo MiniLM multilingüe: el texto que sobra se corta sin
  aviso. Por eso los fragmentos de 1500 caracteres de `rag_2` no sirven con este modelo.
- **Siglas y traducciones**: el modelo es multilingüe, pero «PIB» y «GDP» como siglas se
  parecen poco; por eso el catálogo lleva sinónimos explícitos.

### Datos

- **Qué es un buen CSV**: ver `data/catalog/README.md` (UTF-8, coma, punto decimal,
  formato largo, unidad en su columna, códigos estándar, sin filas para datos que faltan).
- **Validar con datos rotos**: un validador solo se fía si se prueba con una copia llena de
  errores típicos y se comprueba que los detecta todos.
- **`data/raw/` nunca se toca**: lo procesado se regenera desde lo bruto; así cada dato es
  demostrable.
- **Cobertura real**: el Banco Mundial empieza en 1960; para 1929 solo sirve Maddison.
  Antes de prometer una respuesta, mirar qué años existen.
- **Wikipedia**: guardar `revid` (la versión exacta leída), URL y fecha; licencia
  CC BY-SA 4.0; la API exige `User-Agent`.

### Entorno (Mac)

- Ollama nativo en macOS usa la GPU del chip; en una VM Linux iría solo por CPU.
- `python3` del sistema es 3.9: usar conda (Miniforge) con Python 3.12.
- Si `ollama` da «command not found», la app no está instalada, no se ha abierto o el
  comando no está en el PATH (`/Applications/Ollama.app/Contents/Resources`).
- En zsh, pegar comandos con comentarios `#` puede dar errores raros.
- `ANTHROPIC_API_KEY` como variable global hace que Claude Code cobre uso de API.
- El puerto 5000 lo usa AirPlay: `mlflow ui --port 5001`.

## Inventario de fuentes y validador (8 dic 2026)

- **«Catálogo correcto.» solo habla de lo que el validador abre.** Con el inventario ya
  copiado, el validador antiguo seguía diciendo que todo estaba bien: no conocía esos
  ficheros. Medido con 27 copias rotas: detectaba 1 error y se rompía con otro. Un
  resultado en verde hay que leerlo como «no he encontrado errores en lo que miro».
- **Probar antes y después.** Las mismas 27 copias rotas se pasaron al validador antiguo
  (línea base) y al ampliado (27 de 27 detectados). Sin la línea base no se sabe qué ha
  aportado el cambio.
- **Dos tablas pueden tener una columna con el mismo nombre.** `tipo` existe en
  `ambitos.csv` (`pais`, `agregado`) y en `documentos.csv` (`wikipedia`, `pdf`…). Los
  valores permitidos se guardan por fichero y columna, no solo por columna.
- **Clave ajena con varios valores.** `temas` lleva varias claves separadas por `|`: se
  parte la celda y se comprueba cada una. También en sentido contrario: un tema que
  ningún documento usa es un error.
- **Campo obligatorio según otro campo.** `pageid` y `revid_verificado` son obligatorios
  si `tipo = wikipedia` y deben ir vacíos en el resto. No basta con «opcional».
- **Un validador no puede romperse con datos rotos.** A una fila con menos campos,
  `csv.DictReader` le pone `None` en los que faltan, y una expresión regular sobre `None`
  lanza `TypeError`. La fila se denuncia y se aparta antes de seguir comprobando.
- **Catálogo no es corpus.** El inventario dice qué fuentes existen y con qué licencia;
  cuáles se descargan depende del tiempo de proceso. Estimación sin medir: unas 107
  palabras por KB de wikitexto, es decir, 1,4–1,6 millones de palabras en los 233 artículos.
- **Wikipedia limita las peticiones.** Tras unas 16 seguidas devolvió el error 429. El
  script de extracción necesita pausas, reintentos y un `User-Agent` identificativo.
- **Comprobar lo que afirma otro asistente antes de aplicarlo.** La instrucción decía
  «sustituye» tres ficheros que no existían en el repo y «pasa el validador», que no los
  miraba.

## Paso 0: entorno (cerrado el 14 dic 2026)

Resultado: Mac con 24 GB de RAM; Ollama 0.40.22 con `llama3.2:3b` al 100 % en GPU (unos
58 tokens por segundo en una respuesta corta); Miniforge con el entorno `rag` (Python
3.12.16); dependencias instaladas (`chromadb` 1.5.9, `torch` 2.15.0 con MPS); validador
correcto.

- **Un entorno fija su versión de Python al crearlo.** El `venv` antiguo era de Python
  3.15 y `import chromadb` fallaba: `onnxruntime` no tiene paquete para 3.15, así que `pip`
  instaló un `chromadb` antiguo (0.3.23) incompatible con el `pydantic` actual. No se
  arregla cambiando paquetes: hace falta otro entorno con 3.12.
- **Los entornos de conda son globales.** `rag` vive en `~/miniforge3/envs/rag` y sirve
  desde cualquier carpeta. `base` es el entorno del propio conda (Python 3.14): ahí no se
  instala nada.
- **Mirar el principio de la línea antes de ejecutar.** Debe poner `(rag)`. Cada terminal
  nueva empieza en `(base)`: `conda activate rag`. Para comprobarlo: `python --version`.
- **`command not found: conda` tiene dos causas distintas.** Que Miniforge no esté
  instalado, o que falte el bloque de arranque en `~/.zshrc` (la última pregunta del
  instalador vale `no` por defecto). Lo segundo se arregla con
  `~/miniforge3/bin/conda init zsh`.
- **`~/.zshrc` solo se lee al abrir una terminal.** Tras cambiarlo: terminal nueva o
  `source ~/.zshrc`.
- **El editor y la terminal son cosas distintas.** VS Code busca los Python al arrancar
  (no ve lo instalado después hasta reiniciarlo) y activa él solo el intérprete que tenga
  seleccionado. Su aviso de «entorno global» habla de ese intérprete, no de dónde se
  instalaron los paquetes. Se cambia con «Python: Select Interpreter».
- **En la terminal se pegan comandos, no la salida de la terminal.** Si se pega el texto
  con el `(base) usuario@…`, zsh da `parse error` y no ejecuta nada.
- **Columnas de `ollama ps`.** `PROCESSOR` debe decir `100% GPU`. `CONTEXT` (4096 por
  defecto) son los tokens que el modelo lee de una vez: lo que pase se recorta sin aviso;
  se cambia con `num_ctx` en `options`, junto a la temperatura. `UNTIL`: el modelo se
  descarga de la memoria a los 5 minutos sin uso.
- **Una respuesta fluida no es una respuesta correcta.** Sin evidencias, `llama3.2:3b`
  dijo que Bretton Woods «estableció el sistema monetario internacional actual». Por eso
  el proyecto obliga a responder solo con fragmentos citados.

## Mediciones antes del Paso 1 (14 dic 2026)

- **Medir antes de decidir.** La estimación de 10 s por fragmento era una suposición. Con
  `llama3.2:3b` y el prompt real de Clío sobre «Gran Depresión»: 6,8 s con 75 palabras,
  8,4 s con 200 y 9,8 s con 400 (3 muestras por tamaño).
- **El tiempo lo marca lo que el modelo escribe, no lo que lee.** Leer 5,3 veces más texto
  solo cuesta 1,44 veces más tiempo, porque la salida (los 6 campos) mide casi lo mismo:
  entre 360 y 500 tokens. Por eso pocos fragmentos grandes salen mucho más baratos que
  muchos pequeños: ese artículo son 139 llamadas con ventanas de 75 palabras o 27 con
  trozos de hasta 400.
- **Tokens por palabra.** En español, el modelo gastó unos 1,6 tokens por palabra. Con el
  límite de 128 tokens del modelo de embeddings caben unas 80 palabras: de ahí las
  ventanas de 75. Es una aproximación con otro tokenizador; se comprueba en el Paso 3.
- **Las secciones de Wikipedia son largas.** Las 11 de «Gran Depresión» pasan de 400
  palabras (mediana 697): no basta con «un fragmento por sección», hay que partirlas.
