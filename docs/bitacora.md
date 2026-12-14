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

## Paso 1a: extracción y troceado de Wikipedia (cerrado el 14 dic 2026)

Resultado: los 7 artículos que nombra la guía dan 128 padres (de 108 a 398 palabras,
mediana 296) y 632 hijas, con 760 ids distintos. `python src/1_extraer_wikipedia.py` lee
`data/catalog/corpus.csv`, descarga lo que falta, trocea con `src/troceado.py`, comprueba
y escribe `01_padres.json`, `01_hijas.json` y `01_informe.json` en `data/processed/`.

- **Una sola petición trae todo lo necesario para citar.** Con
  `prop=extracts|revisions|info` la API devuelve el texto plano, la revisión (`revid`),
  su fecha y la URL; `curtimestamp` da la fecha de extracción. Se pide por `pageid`, que
  no cambia aunque renombren el artículo.
- **Identificarse y respetar la pausa.** Cada petición lleva un `User-Agent` con un
  contacto guardado en `.env`; sin él, el script no llama. Wikipedia respondió 429 en 3
  de 31 peticiones seguidas: el servidor dice en `Retry-After` cuánto esperar y hay que
  esperar eso, no reintentar enseguida.
- **El bruto se guarda tal cual y se trabaja desde él.** Un artículo ya descargado no
  se vuelve a pedir: el corpus queda fijado en una fecha y repetir la ejecución da
  ficheros idénticos. Actualizar es una decisión (`--actualizar`), no un efecto lateral.
- **El texto plano tiene cosas que no se ven y le faltan cosas que sí.** En 31 artículos
  había 2.042 espacios de ancho cero (U+200B): para el ordenador «1929.» con ese carácter
  y sin él son textos distintos. Se limpian solo esos caracteres. Y no llegan las tablas,
  las listas ni los textos prestados de otros artículos (plantilla `{{Extracto}}`): por
  eso «Recesión por la pandemia de COVID-19» se queda en 637 palabras.
- **Recorrer el texto con un estado.** Para partir en secciones basta llevar la ruta de
  títulos: ante un título de profundidad d, ruta ← ruta[:d−1] + [título].
- **Identificar por posición, no por nombre.** Tres artículos tienen una sección real
  llamada «Introducción», igual que la entradilla. Los nombres se repiten; el orden, no.
- **Medir la regla antes de escribirla.** Con el empaquetado simple, 98 de 614 padres
  tenían menos de 100 palabras. Parecía un problema de colas, pero 77 eran subsecciones
  enteras: pasar un párrafo del padre anterior solo arreglaba 20. Dejando que el padre
  junte subsecciones de la misma sección quedan 20 de 506.
- **Padre e hija.** El padre es lo que se lee y se cita: párrafos enteros hasta 400
  palabras, sin cortar frases y sin salir de su sección principal; el título de cada
  subsección va delante de su primer párrafo. La hija es lo que se busca: ventanas de 75
  palabras con paso de 60. Un padre de n > 75 palabras da 1 + ⌈(n − 75)/60⌉ hijas y la
  última se alinea con el final para que todas midan 75.
- **El límite de 128 tokens se mide con el tokenizador del modelo.** La estimación
  anterior (1,6 tokens por palabra) era con otro tokenizador; con el del modelo de
  embeddings salen 1,37. Con 75 palabras, 12 de 2.498 hijas pasan de 128 (0,5 %), y
  gracias al solape solo 26 palabras de 143.117 no entran en ninguna. Anteponer el
  título del artículo subiría las que se pasan al 2,5 %: se comparará en el Paso 3.
- **Ids estables y cortos.** `sha1("pageid:revid:n_seccion:n_padre")`, del que se
  guardan 16 caracteres (64 bits). Con N ids la probabilidad de colisión es
  p ≈ N²/2⁶⁵: con 3.000, unos 2,4·10⁻¹³. Si Wikipedia edita el artículo cambia la
  revisión y con ella todos sus ids, a propósito: un id señala un texto exacto.
- **Comprobar con una cuenta independiente.** Palabras del texto = palabras de las
  secciones + palabras de los títulos; al unir los padres en orden sale el texto útil
  entero. Y probar la propia comprobación: con datos dañados a mano (id repetido, padre
  de 401 palabras, hija sin padre) detecta 11 de 11.
- **Errores que paran y avisos que se cuentan.** Un id repetido o un padre sin URL
  detienen el script antes de escribir nada. Una sección con título y sin texto no es un
  error, pero se lista en el informe para mirarla.
- **El corpus es un dato, no código.** Qué artículos se procesan está en `corpus.csv`,
  con clave ajena al inventario y comprobado por el validador. Ampliar el corpus es
  añadir filas.
