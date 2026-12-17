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
- `ANTHROPIC_API_KEY` como variable global hace que cualquier herramienta que la lea gaste
  de esa clave sin avisar: la del proyecto va en `.env` y con otro nombre (`API_CLAUDE`).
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

## Paso 1b: series numéricas (cerrado el 15 dic 2026)

Resultado: 22 series de tres fuentes dan 16.839 observaciones (7.440 del Banco Mundial,
2.865 de Maddison y 6.534 de FRED). `python src/1_extraer_series.py` lee
`data/catalog/indicadores.csv`, descarga lo que falta, guarda cada respuesta tal cual en
`data/raw/series/`, comprueba y escribe `observaciones.csv` y `01_informe_series.json` en
`data/processed/`.

- **El catálogo manda y el código obedece.** Qué series se descargan y para qué ámbitos
  está en `indicadores.csv`. Pasar de 6 a 14 ámbitos, o añadir ocho series de FRED, fue
  escribir filas, sin tocar código. Una fuente nueva sí es código: una función que
  descarga y otra que lee, apuntadas en un diccionario.
- **Un error puede llegar con HTTP 200.** El Banco Mundial responde 200 a un código de
  serie mal escrito y mete el mensaje dentro. No basta mirar el estado: antes de guardar
  se comprueba la forma de la respuesta (una sola página, la serie y los ámbitos pedidos,
  tantas observaciones como anuncia).
- **Un float no puede guardar 0,1.** Es una fracción binaria. El JSON se lee con
  `parse_float=Decimal` para conservar las cifras de la fuente: el tipo de cambio de
  Brasil en 1960 es 0.0000000000000809970533496994, y con float saldría recortado y en
  notación científica. En un Excel los números ya son float: `repr` da la escritura más
  corta que identifica ese float (53443.075, no 53443.074999999997).
- **Dato ausente no es cero.** `null` en el Banco Mundial, celda vacía en Maddison y «.»
  en FRED significan lo mismo, y en los tres casos no se escribe fila. De las 8.844
  observaciones del Banco Mundial, 1.404 venían vacías. El informe cuenta los huecos:
  37 años de China en Maddison, o el paro y el IPC de EE. UU. de octubre de 2025.
- **El bruto se guarda byte a byte y con huella.** De cada respuesta se apunta la URL,
  la fecha, el tamaño y el SHA-1. Si la huella de un bruto deja de coincidir, el script
  se para. La del Excel de Maddison es la misma que publica su repositorio.
- **Una serie puede cambiar de unidad por dentro.** El tipo de cambio de España pasa de
  149,395 pesetas por dólar en 1998 a 0,938 euros en 1999. Se guarda como lo da la
  fuente y se avisa en `notas`: ningún cálculo puede cruzar 1999.
- **La cobertura se mide, no se supone.** El Banco Mundial empieza en 1960: para 1929 no
  tiene nada. Por eso entran Maddison (PIB per cápita y población de 12 países desde
  1900) y las series históricas de EE. UU. en FRED (IPC desde 1913, bolsa desde 1914,
  producción industrial desde 1919, paro de 1929 a 1942, PIB real desde 1929).
- **Dos fuentes, dos cifras.** La deuda de EE. UU. en 2009 es el 76,03 % del PIB según el
  Banco Mundial (gobierno central) y el 82,03 % según FRED (deuda federal bruta). Son
  dos filas con el mismo `concepto`: no se elige una en silencio y cada cifra se cita
  con su fuente. El paro de 1929–1942 y el actual tampoco se empalman: son otra fuente
  y otro método.
- **Leer las condiciones de cada fuente.** Maddison solo admite la cita general si se
  usan al menos 12 países y no se dibujan gráficos con sus datos: por eso el catálogo
  pide 12. FRED exige una clave gratuita y remite al aviso de derechos de cada serie.
- **Una clave no se escribe en ningún sitio.** La de FRED viaja dentro de la URL. Se
  quita antes de apuntar la URL en el registro, y los errores HTTP se enseñan sin la URL
  completa (el mensaje de `raise_for_status()` la incluye). Se probó con una clave
  inventada contra un servidor local que imita la API, buscándola después en la
  pantalla y en todos los ficheros generados.
- **Comprobar la frecuencia con una cuenta.** FRED devuelve todos los periodos entre el
  primero y el último, tengan dato o no. Una serie mensual de (a₀, m₀) a (a₁, m₁) debe
  traer 12·(a₁ − a₀) + (m₁ − m₀) + 1 fechas; si no, la frecuencia del catálogo está mal.
- **Contrastar por un camino independiente.** La página pública del Banco Mundial da 2,8
  para el crecimiento del PIB de España en 2025, y el fichero, 2,82495400578509. Los
  6.534 valores de FRED coinciden con la descarga CSV de su web, y su tabla pública del
  paro da 14,8 en abril de 2020. Our World in Data, que republica Maddison, da las
  mismas cifras para los 12 países en 1929 y 1933, hasta la séptima cifra.
- **Probar las comprobaciones rompiendo cosas.** En una copia aparte: código de serie mal
  escrito, ámbito que no existe, bruto retocado, página de error en lugar del Excel,
  frecuencia equivocada en el catálogo. Todos paran el script antes de escribir
  `observaciones.csv`.
- **Cifras para comprobar más adelante.** PIB per cápita de EE. UU. (Maddison): 11.954 en
  1929 y 8.048 en 1933, un −32,7 %. Dow Jones: 362,35 en septiembre de 1929 y 46,85 en
  junio de 1932, un −87,1 %. Crecimiento del PIB de España en 2009: −3,77 %.

## Corpus ampliado a 31 artículos (15 dic 2026)

Resultado: con las 24 filas de la tanda 2 en `data/catalog/corpus.csv`, los 31 artículos
dan 506 padres (de 9 a 400 palabras, mediana 307,5; 143.117 palabras) y 2.498 hijas, con
3.004 ids distintos. No ha cambiado ninguna línea de código.

- **El tamaño del corpus se paga al preparar, no al preguntar.** Descargar, trocear,
  organizar con el modelo y vectorizar se hace una vez. Cada pregunta solo vectoriza la
  pregunta, busca entre unos miles de vectores y hace una llamada al modelo con los
  mismos 4 fragmentos, haya 7 artículos o 85.
- **Medir antes de decidir cuánto ampliar.** El inventario tiene 85 artículos de
  Wikipedia en español de prioridad 1. Su tamaño (`prop=info`, campo `length`) es de
  3,6 MB, frente a los 1,6 MB de los 31: con la misma razón de padres por megabyte
  serían unos 1.130 padres. Es una estimación; los 506 de los 31 estaban medidos.
- **Elegir con un criterio escrito.** Las 24 filas salen de filtrar el inventario
  (español, prioridad 1, seis temas), no de una lista hecha a mano. Como un artículo
  puede llevar varios temas, los 31 tocan 13 de los 25: entran, por ejemplo, tres de
  economía española a través de la crisis de 2008 y de la pandemia.
- **Ampliar no toca lo que había.** Los 128 padres y las 632 hijas de la primera tanda
  siguen siendo los primeros y son idénticos campo a campo: el id depende de la página,
  la revisión y la posición, no de qué más hay en el corpus. Los pasos siguientes
  pueden procesar solo lo nuevo.
- **Los casos raros aparecen al crecer.** Con 7 artículos ningún padre bajaba de 100
  palabras; con 31 hay 20, y 7 no llegan a 50. El más corto tiene 9: «Fueron
  presidentes de la Alta Autoridad de la CECA:», el arranque de una lista que no llega
  en el texto plano. Se quedan, por la regla ya decidida, y sirven para ver si el
  modelo deja campos vacíos o inventa.
- **Wikipedia se mueve.** En una semana, 3 de los 24 artículos nuevos tenían una
  revisión posterior a la comprobada en el inventario. No es un error: el bruto
  guardado fija la revisión que se cita, y el informe avisa de la diferencia.
- **Probar en una copia y comparar.** La ampliación se ejecutó antes en una copia del
  proyecto. El resultado real coincide con el de la copia en todo salvo en la fecha de
  extracción, y repetir sin red da los mismos ficheros byte a byte.

## Corpus ampliado a 85 artículos (15 dic 2026)

Resultado: con las 54 filas de la tanda 3, el corpus es toda la prioridad 1 de Wikipedia
en español: 85 artículos, 1.168 padres (de 9 a 400 palabras, mediana 304; 325.859
palabras) y 5.719 hijas, con 6.887 ids distintos. Hay texto de 24 de los 25 temas.

- **Preparar no es entrenar.** Entrenar es cambiar los pesos de un modelo. Aquí ningún
  modelo cambia: el de lenguaje lee cada padre una vez y el de embeddings convierte
  texto en vectores. Lo que crece con el corpus es el tiempo de esa lectura: a unos 9 s
  por padre con el modelo de prueba, cerca de 3 horas para 1.168.
- **La estimación sirve para decidir; la cifra buena es la medida.** Por el tamaño en
  bytes se estimaron 1.130 padres para los 85 artículos. Antes de descartar nada
  salieron 1.173, un 3,8 % más.
- **Cada tanda trae títulos de sección nuevos.** Los 54 artículos tienen 199 títulos de
  nivel 2 distintos. Cuatro son listas de títulos o de enlaces («Publicaciones»,
  «Obra», «Bibliografía adicional» y «Enlaces externos y fuentes») y se descartan con
  el criterio ya decidido: salen 5 padres y 618 palabras. Las listas de países
  miembros o de instituciones se quedan, porque son contenido.
- **Descartar una sección no mueve las demás.** El número de sección cuenta todas las
  secciones principales, también las descartadas: al quitar esos 5 padres no cambió
  ningún otro id, y los 506 padres anteriores siguen idénticos.
- **Un fallo de red no puede costar lo ya descargado.** En la prueba, tras 52 descargas
  el equipo no resolvió el nombre del servidor y el script acabó con un error de
  conexión: solo reintenta cuando el servidor responde 429 o 503. No se perdió nada,
  porque cada artículo se guarda al llegar; al relanzar bajó los 2 que faltaban.
  Pendiente: reintentar también ante fallos de conexión.
- **La prioridad 1 no es solo Wikipedia en español.** Quedan 35 artículos de Wikipedia
  en inglés y 33 documentos institucionales (Banco Mundial, Banco de España, FMI, OMC,
  BIS…). La guía pide informes institucionales y extraer el texto por página, y hoy
  todo el texto del corpus viene de Wikipedia: hace falta un lector nuevo.

## Corpus en dos idiomas: 120 artículos (15 dic 2026)

Resultado: entran los 35 artículos de prioridad 1 de Wikipedia en inglés (tanda 4). El
corpus tiene 120 artículos, 1.687 padres (474.699 palabras) y 8.333 hijas, con 10.020 ids
distintos; en inglés, 519 padres y 2.614 hijas. Hay texto de los 25 temas.

- **El inglés entra porque llena huecos, no por volumen.** Varios temas no tienen
  artículo en español: la inflación de 2021–2023, la terapia de choque, el Pánico de
  1907 o los planes quinquenales soviéticos. El tema de la inflación reciente pasa de 0
  a 42 padres.
- **Medir antes de decidir, también con el idioma.** Con el tokenizador real, el inglés
  ocupa 1,42 tokens por palabra (el español, 1,37) y el 1,4 % de las ventanas de 75
  palabras pasa de 128 tokens (0,5 % en español). No hace falta cambiar el tamaño de las
  hijas.
- **El dato sale de la fuente.** El idioma de cada padre no se copia del inventario: lo
  da la propia respuesta de Wikipedia (`pagelanguage`). Sirve además de contraste: si el
  bruto y el inventario no coinciden, el script para.
- **Un identificador solo es único dentro de su sistema.** El `pageid` es de cada
  Wikipedia: un artículo en inglés y otro en español pueden compartir número. Hoy no
  pasa con ninguno, pero el bruto se llama `<pageid>.json`, así que el script comprueba
  que no se repita antes de descargar.
- **Generalizar fue cambiar poco.** El troceado no dependía del idioma: trabaja con
  secciones por posición, párrafos y palabras. Bastó con elegir el servidor según el
  idioma, añadir la lista de secciones descartadas en inglés (11 títulos, con el mismo
  criterio) y el campo `idioma`. Los 1.168 padres anteriores conservan sus ids.
- **Las guardas se prueban rompiendo a propósito.** En una copia se estropeó el catálogo
  de cinco maneras (número repetido, idioma cambiado, documento que no es de Wikipedia,
  tanda inexistente y padre sin idioma) y las cinco se detectan.
- **Lo que falta por medir.** Si una pregunta en español recupera bien un texto en
  inglés y cómo resume el modelo en español un texto en inglés. La respuesta saldrá en
  español, pero la evidencia citada estará en su idioma original. Lo primero se mide al
  vectorizar, con preguntas cuya respuesta solo esté en inglés; lo segundo, al comparar
  modelos.
- **Wikipedia en inglés se mueve más.** 9 de los 35 artículos tenían ya una revisión
  posterior a la del inventario. El bruto guardado fija la revisión que se cita.

## Paso 1c: páginas web institucionales (15 dic 2026)

Resultado: entran 9 páginas web de dominio público (tanda 5): 8 ensayos del Office of the
Historian del Departamento de Estado y el discurso de Nixon del 15 de agosto de 1971. Dan
33 padres (9.027 palabras; de 57 a 396, mediana 282) y 156 hijas, con 189 ids distintos.
Van en ficheros propios (`01_padres_documentos.json` y `01_hijas_documentos.json`), aparte
de los de Wikipedia. El texto del corpus deja de venir de una sola fuente.

- **Una página web es sobre todo lo que no es el texto.** El bloque principal de una
  página del Office of the Historian tiene 1.225 palabras y solo 1.053 son el ensayo: el
  resto son la ruta de navegación, un aviso, los pies de foto y un índice lateral. El
  lector se queda con los párrafos (`<p>`) de un bloque, y qué bloque es se decide
  mirando el HTML de cada sitio: dos selectores por sitio, en `SITIOS`.
- **Cada lector entrega el mismo formato.** `leer_html` devuelve lo que devuelve
  Wikipedia: un párrafo por línea y los títulos como `== Título ==`. Así el troceado, las
  comprobaciones y los ids son los mismos para todas las fuentes. En `troceado.py` solo
  cambió una cosa: qué datos forman el id pasa a ser un argumento. Los 1.687 padres de
  Wikipedia salen idénticos byte a byte.
- **Sin número de revisión, la huella.** Una página web no tiene `revid`. Su versión es
  el SHA-1 del fichero descargado: id = `sha1("documento_id:huella:n_seccion:n_padre")[:16]`.
  Si el fichero cambia, cambian los ids, como con una revisión nueva. Tiene un coste: la
  página del discurso lleva un identificador interno que cambió en una de tres descargas
  sin que cambiara el texto, y eso también cambia la huella.
- **El HTML real no es el del manual.** Tres páginas marcan sus títulos de sección como
  un párrafo en negrita (11 títulos): el lector los convierte en secciones, que se
  pueden citar. El discurso separa dos frases con un salto de línea (`<br>`) y sin
  espacio: salía «future.Thank», y ahora el salto cuenta como espacio. Y una página abre
  61 párrafos y cierra 1: al leerla, cada párrafo queda dentro del anterior y el texto
  saldría repetido. En este paso el lector se paraba al verlo; cómo se lee esa página
  está en la sección siguiente.
- **El instrumento de medida también se equivoca.** El primer recuento dio 1.920
  palabras para el discurso y son 2.474: el script de medida cerraba el bloque antes de
  tiempo al encontrar una etiqueta de cierre suelta. Salió al medir por un segundo
  camino, contando las etiquetas `<div>`. Una medida sin contraste es una sola opinión.
- **Se puede probar casi todo sin la dependencia.** Antes de instalar `beautifulsoup4`
  se ejecutó el script entero con un lector provisional hecho con expresiones regulares:
  descarga, registro, troceado, comprobaciones e informe. Con la biblioteca instalada, el
  lector real dio el mismo texto byte a byte. Después, con 10 páginas fabricadas y con
  la página real que no cierra sus párrafos, se comprobó que cada guarda salta (bloque
  ausente, sitio desconocido, codificación, párrafos sin cerrar, texto demasiado corto).
- **La licencia se lee en la página, no solo en el inventario.** La página del comunicado
  del Plaza de 1985 dice que el texto se reproduce con permiso de un libro con copyright,
  y el sitio se reserva todos los derechos. En este paso se quedó fuera; entró después
  (sección siguiente), porque el trabajo es académico y el texto descargado no se
  publica: se queda en el ordenador, fuera del repositorio.
- **Limpieza mínima, también aquí.** La llamada a nota del discurso se queda como la da
  la página («days.1»). Quitarla sería decidir por la fuente qué es texto y qué no.
- **Una fuente oficial también caduca.** Las 8 páginas del Office of the Historian
  avisan de que su serie está retirada y ya no se mantiene. Siguen siendo texto oficial,
  pero la cita necesita la fecha de consulta, y el fichero guardado con su huella es lo
  que demuestra qué decía ese día.

## Paso 1c: el comunicado del Plaza y el primer PDF (15 dic 2026)

Resultado: el paso 1c lee ya 11 documentos (tandas 5 y 6): las 9 páginas de antes, el
comunicado del Plaza (8 padres, 41 hijas) y el «Informe sobre la crisis financiera y
bancaria en España, 2008-2014» del Banco de España (187 padres, 1.090 hijas; 62.577
palabras; de 102 a 400, mediana 345). En total, 228 padres y 1.287 hijas, con 1.515 ids
distintos. Cada padre del informe lleva la página del fichero en que empieza y en que
acaba (`pagina_inicial` y `pagina_final`; vacías en las páginas web).

- **Una página que no cierra sus párrafos también se lee.** En la del Plaza cada párrafo
  queda dentro del anterior, hasta 44 niveles. El lector toma el texto propio de cada
  uno: hace una copia, le quita los párrafos que lleva dentro y lee lo que queda. Y lo
  contrasta: las letras que salen tienen que ser las de la página, las mismas y en su
  orden, o el script se para.
- **Un contraste mal hecho da falsas alarmas.** La primera versión comparaba palabras y
  paraba en páginas correctas: si dos párrafos van seguidos sin espacio, el texto de la
  página dice «unodos» y los párrafos dicen «uno» y «dos». Ahora compara las letras sin
  espacios. Salió al probarlo con páginas fabricadas antes de usarlo.
- **Un PDF no guarda párrafos: guarda trozos de texto con su posición.** La lectura
  directa del informe da 112.014 palabras en líneas de 10 palabras de mediana, sin
  líneas en blanco, con encabezados, números de página, notas y cifras de gráficos
  mezclados con el texto. `pypdf` puede dar, de cada trozo, el tamaño de letra y dos
  matrices afines `[a b c d e f]`, la del texto (`tm`) y la de la página (`cm`). La
  posición sale de llevar el origen del texto a la página:
  x = tm[4]·cm[0] + tm[5]·cm[2] + cm[4]; y = tm[4]·cm[1] + tm[5]·cm[3] + cm[5].
- **El tamaño de letra separa el cuerpo de lo demás.** El cuerpo es el tamaño con más
  palabras (12,5). Con otro tamaño van las notas al pie (unas 11.800 palabras), los
  recuadros (7.900), los gráficos y cuadros (15.400) y los encabezados (2.100). Las 251
  llamadas a nota también tienen su tamaño, así que desaparecen solas: aquí no hay
  «days.1».
- **Los párrafos se reconstruyen con geometría.** El interlineado ℓ = 15 y el margen
  m = 53,9 son los valores más repetidos del propio documento. Dentro de una página hay
  párrafo nuevo si el salto entre dos líneas pasa de 1,5·ℓ. Al cambiar de página no hay
  salto que medir: abre párrafo la línea sangrada (x > m + 5) cuya anterior acaba una
  frase. Salen 671 párrafos, ninguno empieza en minúscula ni queda sin signo de cierre.
  De 182 cambios de página, en 98 el párrafo sigue y en 84 empieza otro.
- **El guion de final de línea no es siempre el mismo guion.** En 877 líneas el PDF lo
  guarda como un trozo aparte en el margen derecho: es una palabra partida y se une sin
  guion. En 4 está escrito en el texto: tras una letra se quita («coe-» + «ficiente») y
  tras una cifra se queda («2010-2013»). La cuenta cuadra: 63.359 palabras en las líneas
  menos 881 uniones son las 62.478 de los párrafos.
- **El índice del PDF da los títulos, no su sitio.** Trae 26 marcadores en el tramo (6
  capítulos y 20 secciones) con su página, pero la altura que guardan no sirve: repite
  un mismo valor. Cada título se busca por su texto entre las líneas que no son cuerpo:
  26 de 26, sin ambigüedad. Los 122 subtítulos menores no entran: su jerarquía es
  irregular y algunos llegan con las mayúsculas cambiadas.
- **Para citar la página hay que llevar la página de cada palabra.** El lector la
  devuelve junto al texto y, tras el troceado, cada padre recibe la de su primera y la
  de su última palabra. Es la página del fichero, la que abre un visor de PDF; la
  impresa va 6, 7 u 8 por delante según el tramo. De los 187 padres, 152 abarcan 1 o 2
  páginas y uno abarca 6, porque en medio hay recuadros y gráficos.
- **Contraste por un camino independiente.** Leyendo cada página sin tamaños ni
  posiciones, el principio de los 187 padres está en su página inicial y en ningún caso
  en la anterior. El final está en su página final en los 187; en 20, esa lectura trae
  una llamada a nota pegada en medio de la frase.
- **Lo que se queda fuera, se dice.** No entran notas al pie, recuadros, gráficos,
  cuadros ni anejos: unas 35.000 palabras del tramo. Un dato que solo esté en un cuadro
  del informe no está en el corpus, y ante una pregunta sobre él lo correcto es
  abstenerse.
- **Cada PDF se mira antes de leerlo.** Qué páginas entran se decide a mano (de la 17 a
  la 241: fuera portada, índices, siglas y anejos) y se apunta en una ficha. Si las
  líneas no vienen de arriba abajo (dos columnas), si no hay marcadores o si un título
  no aparece en su página, el script se para: mejor no leer que entregar texto
  desordenado.

## Cobertura medida y corpus de 2.950 padres (15 dic 2026)

Resultado: el corpus de texto pasa de 1.915 a 2.950 padres (1.921 en español y 1.029 en
inglés), con 14.810 hijas y 843.798 palabras. Entran 62 artículos de Wikipedia (tanda 7):
30 que ya estaban en el inventario y 32 nuevos. De una lista de 143 sucesos principales,
los que tienen documento propio pasan de 85 a 122, y los que no lo tenían y aparecían en
menos de 10 padres, de 37 a 1.

- **Una preocupación se convierte en un número con una lista de control.** «Que no haya
  huecos» no se puede comprobar; «cuántos de estos 143 sucesos tienen texto» sí. La
  lista está en el README del inventario, para poder discutirla y repetir la cuenta.
- **Tener un documento en el inventario no es tener su texto.** La auditoría del 7 de
  diciembre daba 42 de 42 hitos con documento. Midiendo sobre el texto descargado había
  6 sucesos sin una sola mención (Revolución verde, ampliación de la UE de 2004, Brexit,
  rescate bancario de EE. UU. de 2008, ERTE y microcréditos) y 10 con una o dos.
- **Más texto no es más cobertura.** Los 113 artículos del inventario sin descargar eran
  unos 2.190 padres, pero solo 30 tocaban un suceso flojo o un tema flojo. Los otros 83
  son casi todos la versión en otro idioma de algo ya cubierto. Se eligió por huecos, no
  por volumen: 62 artículos y 1.035 padres.
- **Los dos temas más flojos estaban a la vista.** La pandemia tenía 13 padres y la
  economía de la Segunda Guerra Mundial, 22. Ahora tienen 169 y 192. El más flojo pasa a
  ser la inflación de 2021-2023: 42 padres, todos en inglés.
- **«No existe» pide más de una búsqueda.** El inventario daba por inexistentes en
  español tres artículos que sí están, con otro título: «Ley Hawley-Smoot», «Crisis de
  la deuda soberana en Grecia» e «Impacto socioeconómico de la pandemia de COVID-19».
- **El tamaño predice el conjunto, no cada artículo.** Lo ya descargado da 324 padres
  por MB de wikitexto en español y 220 en inglés. Con esa razón se estimaron 1.120
  padres y salieron 1.035 (un 8 % menos). Pero «Zona económica especial», con 27 kB, da
  un solo padre: casi todo son listas y tablas que el texto plano no trae.
- **Un patrón acierta de más y de menos.** «troika» encontraba «Perestroika», «New
  Economic Policy» encontraba un discurso de Nixon y «crisis rusa» no reconocía el
  título «Crisis financiera en Rusia de 1998». Cada resultado se leyó antes de darlo
  por bueno.
- **Cada artículo nuevo se comprueba antes de entrar.** De los 32 se pidió a la API que
  existieran, que no fueran desambiguaciones, su `pageid`, su revisión y su tamaño, y
  que el `pageid` no coincidiera con ninguno del corpus (el bruto se llama por él).
- **Lo que sigue sin cubrir se sabe y se dice.** Siempre habrá preguntas sin texto: por
  eso el sistema se abstiene y las preguntas de control tienen que incluir algunas que
  deban acabar así. Y las cifras anteriores a 1960 siguen siendo pocas.

## Paso 2: procesar conocimiento (cerrado el 16 dic 2026)

Resultado: los 2.950 padres tienen sus seis campos (título del tema, entidades, resumen
técnico, resumen didáctico, ecuaciones y pares de pregunta y respuesta). Los escribió
el modelo mayor de la API de Claude, en un lote: 2.950 respuestas válidas de 2.950,
41.482 de 41.569 entidades copiadas tal cual del fragmento (99,8 %), ningún resumen en
otro idioma y 11.621 pares. La pasada costó 53,24 $ y, con las pruebas, 57,42 $.
Salidas: `02_conocimiento.json`, `tabla_conocimiento.csv` (una fila por padre) y
`evaluation/qa_generadas.jsonl`.

- **El modelo se elige con una muestra fija y con la regla escrita antes de mirar.** 60
  padres: 52 al azar por origen (24 de Wikipedia en español, 16 en inglés, 8 del PDF y 4
  de páginas web) y 8 casos difíciles elegidos por regla (los más cortos, los de más
  cifras, listas y varios apartados). Siempre los mismos, para que dos modelos se midan
  con lo mismo. La regla: el modelo más barato sin respuestas no válidas, con el 99 % de
  entidades literales, sin cifras señaladas, con todo en español, sin inventar en los
  fragmentos vacíos y sin errores de hecho al leer 12 padres.
- **Una muestra que no es proporcional se pondera.** Del PDF son 8 de los 52 padres al
  azar (un 15 %), y en el corpus pesa un 6 %. La media para el corpus es $\hat\mu=\sum_h \frac{N_h}{N}\,\bar y_h$,
  con $N_h$ = 1.734, 988, 187 y 41 padres por origen y $\bar y_h$ la media de cada
  origen en la muestra. Lo mismo para el coste: $\hat C=\sum_h N_h\,(\bar e_h\,p_e+\bar
  s_h\,p_s)/10^6$, con los tokens medios de entrada y de salida y sus precios por millón.
- **Siete modelos, la misma muestra y el mismo prompt:**

  | Modelo | Válidas | Entidades literales | Padres con cifra señalada | s por padre | Corpus entero |
  |---|---|---|---|---|---|
  | `llama3.2:3b` | 59 de 60 | 444 de 479 (92,7 %) | 16 | 11,3 | 9,3 h |
  | `qwen3.5:4b` | 60 | 797 de 814 (97,9 %) | 5 | 20,4 | 16,7 h |
  | `qwen3.5:9b` | 60 | 1.274 de 1.302 (97,9 %) | 3 | 30,8 | 25,2 h |
  | `gemma4:12b` | 60 | 1.062 de 1.064 (99,8 %) | 1 | 28,0 | 22,9 h |
  | API de Claude, modelo menor | 60 | 1.187 de 1.218 (97,5 %) | 3 | 6,4 | 3 $ |
  | API de Claude, modelo intermedio | 60 | 1.148 de 1.152 (99,7 %) | 1 | 8,1 | 43 $ |
  | API de Claude, modelo mayor | 60 | 952 de 953 (99,9 %) | 0 | 10,7 | 100 $ |

  Los cuatro primeros corren en el portátil con Ollama; los otros tres son los tres
  tamaños de modelo de la API de Claude (el precio es pidiendo de uno en uno; en un lote,
  la mitad). Recuentos en `evaluation/comparacion_clio.csv`.
- **Qué modelo de la API se usa es configuración, no código.** El identificador de cada
  uno está en `.env`, junto a la clave (`MODELO_API_CLAUDE` y, para repetir esta
  comparación, `MODELO_API_CLAUDE_INTERMEDIO` y `MODELO_API_CLAUDE_MENOR`); el código y
  las tablas los distinguen por su tamaño. Cambiar de modelo no toca el código; a cambio,
  quien clone el repositorio tiene que escribir el suyo en `.env`.
- **Local o remoto, con números.** El mejor modelo local (`gemma4:12b`) casi iguala a
  los de pago en estos indicadores, pero tarda 23 horas con el portátil al máximo; el
  más rápido de los locales escribe cifras que no están en el fragmento en uno de cada
  tres padres. Con la API, los
  2.950 padres volvieron en 4 minutos. A cambio se paga, se depende de un servicio y se
  pierde control: los modelos de la API de Claude no dejan fijar la temperatura (la regla de
  0,1 solo puede cumplirse en Ollama) ni una semilla.
- **Entre los dos mejores decidió la regla, no el precio.** El modelo intermedio se quedó
  muy cerca y habría costado unos 21 $ en un lote. No pasó por una cifra señalada (un
  cambio de notación: «artículo 203.2» por «apartado 2 del artículo 203») y, al leer,
  por una inferencia que el fragmento no hace y por resúmenes menos completos. Con la
  regla escrita antes, la decisión no se puede acomodar al resultado; el coste de esa
  rigidez fueron unos 30 $.
- **Leer encuentra lo que los indicadores no ven.** Todos los resúmenes contaban como
  «en español», pero con fragmentos en inglés decían «en January 1991», «el GDP» o «70
  per cent». La causa era el prompt: «conserva cifras, unidades y periodos exactamente
  como aparecen» se obedecía al pie de la letra. La versión 3 pide traducir meses,
  países, instituciones y siglas, avisa de que «billion» es «mil millones» y deja las
  entidades sin traducir. En los 24 padres en inglés de la muestra, las palabras
  inglesas dentro de frases en español bajaron de 168 a 6.
- **Una instrucción más también cuesta.** Con el párrafo nuevo, cada respuesta gastaba
  un 22 % más de tokens de salida (el modelo razona más), también en los padres en
  español, a los que no les hacía falta. El párrafo se añade solo si el padre está en
  inglés (`aviso_ingles` en `src/prompts.py`): 1.029 padres en vez de 2.950.
- **Un indicador es una alarma, no una nota.** De los 2.950 padres, 49 (1,7 %) tienen
  una cifra que no está en su fragmento. Mirados: casi todos son un cambio de forma
  («años 80» por «1980s», «9,9» por «9.9», «34 veces» por «trigesimocuarta vez»);
  algunos, un redondeo en el resumen didáctico («casi el 90 %» por 89,79 %); y unos 6,
  un año en el título que el fragmento no escribe. De las 87 entidades que no están
  letra a letra, casi todas son el título del artículo (el fragmento dice «Keynes» y la
  entidad «John Maynard Keynes»). Las listas están en `02_informe.json`.
- **«Ya procesado» se reconoce por una huella, no por el id.** El id del padre no
  cambia si cambian el prompt o el modelo. Cada respuesta guarda la huella de lo que se
  pidió (prompt montado, esquema y opciones) y solo vale si coincide con la de hoy: al
  pasar a la versión 3 del prompt, ninguna respuesta vieja se coló.
- **Un lote cuesta la mitad y obliga a guardar el recibo.** Las 2.945 peticiones van
  juntas, la API las procesa cuando puede (casi siempre en menos de una hora) y los
  resultados se piden con el identificador del lote. Por eso se apunta nada más
  crearlo: si el script se para, el lote sigue allí y repetir el comando lo recoge sin
  pagar otra vez. Y el script no gasta nada si no se le dice `--enviar`.
- **El coste se mide, no se calcula a ojo.** La primera cuenta suponía de 1.100 a 1.500
  tokens de entrada por padre y fueron unos 2.300: el esquema de la respuesta también
  se cobra y cada modelo cuenta los tokens a su manera. Las 60 respuestas de la muestra
  daban 0,034 $ por padre y 49,9 $ en un lote; salieron 53,24 $ por el párrafo añadido
  a los padres en inglés.
- **Antes del lote grande, uno de 5.** El código se había probado con una imitación del
  paquete de la API (envío, recogida cortada a mitad, peticiones con error, respuestas
  cortadas, cortes de red), pero una imitación solo comprueba lo que uno cree que hace
  el servicio. Cinco padres reales costaron 8 céntimos y confirmaron el camino entero.
- **Los seis campos no son evidencia.** Sirven para la tabla de conocimiento, para
  evaluar y quizá para buscar; lo que se cita y se pasa al modelo al responder sigue
  siendo el texto original, que va tal cual en `02_conocimiento.json`.
- **Los pares sirven para evaluar, con dos avisos.** Salen del mismo texto que habrá que
  recuperar, así que darán resultados optimistas: hay que combinarlos con preguntas
  escritas a mano. Y 15 preguntas se repiten en padres distintos: una pregunta puede
  tener más de un fragmento válido.
- **Lo que queda por hacer.** La revisión a mano de 10 filas al azar
  (`python src/2_procesar_conocimiento.py --revisar`). La lectura a ciegas de 60
  respuestas está preparada y sin hacer (`evaluation/lectura_clio.csv`): la elección se
  apoyó en los indicadores y en una lectura de 12 padres que no fue a ciegas. Y las
  respuestas (`02_respuestas_clio.jsonl`) no van a git: conviene una copia.

## Paso 3: vectorizar (cerrado el 16 dic 2026)

Resultado: la base vectorial está en `data/vectors/` (Chroma, unos 200 MB). La colección
`conocimiento` tiene 35.865 vectores, uno por hija de 30 palabras con el título del
documento delante, y la colección `indicadores`, 22, uno por serie del catálogo. Con las
11.621 preguntas generadas en el paso 2, el padre del que salió cada pregunta queda entre
los 4 primeros en el 80,1 % de los casos (con las hijas de 75 palabras, en el 73,4 %).

- **Un vector es el resumen de 128 tokens, no del texto entero.** Vectorizando el padre
  entero, el modelo corta el 96 % de los padres y solo lee el principio: el padre correcto
  queda entre los 4 primeros en el 44,5 % de las preguntas. Por eso se buscan hijas
  pequeñas y se cita el padre.
- **Con vectores de norma 1, el coseno es un producto escalar.** $\cos(q,h)=q\cdot h$ si
  $\lVert q\rVert=\lVert h\rVert=1$. Chroma devuelve la distancia $d=1-q\cdot h$:
  la similitud es $1-d$. Comprobado con los vectores guardados: normas entre 0,9999999 y
  1,0000001, y la distancia de Chroma se separa de $1-q\cdot h$ menos de $10^{-6}$.
- **La similitud de un padre es la de su mejor hija.** $s(q,p)=\max_{h\in p}\,q\cdot h$.
  El puesto del padre esperado $p^*$ es $1+\#\{p: s(q,p)>s(q,p^*)\}$;
  $\text{Recall@}K$ es la proporción de preguntas con puesto $\le K$ y
  $\text{MRR}$, la media de $1/\text{puesto}$. Decide Recall@4, porque al responder se
  pasan 4 padres.
- **El tamaño de la hija se mide, no se copia de la guía.** Mismo modelo, mismas
  preguntas, 16 configuraciones (`evaluation/comparacion_hijas.csv`):

  | Ventana / paso | Delante | Hijas | Recall@1 | Recall@4 | Recall@10 | R@4, padres en inglés |
  |---|---|---|---|---|---|---|
  | padre entero | nada | 2.950 | 28,8 | 44,5 | 54,6 | 40,3 |
  | 75 / 60 (la de la guía) | nada | 14.810 | 51,5 | 73,4 | 83,6 | 71,7 |
  | 75 / 60 | título | 14.810 | 51,6 | 73,7 | 84,3 | 69,8 |
  | 50 / 40 | título | 21.808 | 56,1 | 78,2 | 87,6 | 73,1 |
  | 40 / 32 | título | 27.094 | 57,5 | 79,1 | 88,4 | 75,4 |
  | 30 / 24 | nada | 35.865 | 53,4 | 74,1 | 84,1 | 76,2 |
  | **30 / 24** | **título** | 35.865 | **57,6** | **80,2** | 88,6 | 78,2 |
  | 25 / 20 | título | 42.885 | 57,2 | 79,1 | 88,6 | 78,9 |
  | 20 / 16 | título | 53.402 | 55,6 | 77,7 | 87,3 | 78,7 |

- **Un máximo hay que verlo bajar por los dos lados.** La primera rejilla acababa en 50
  palabras y la mejor estaba justo ahí. Se amplió a 40 y 30, y otra vez la mejor era la
  última. Solo al probar 25 y 20 el resultado bajó: el máximo está en 30. Si el mejor
  valor queda en el borde de lo que se ha probado, no se sabe si es el mejor.
- **Una hija corta necesita que le digan de qué habla.** Treinta palabras sacadas de la
  mitad de un artículo casi nunca nombran el tema. Sin nada delante, bajar de 50 a 30
  palabras empeora (76,0 → 74,1); con el título delante, mejora (78,2 → 80,2). El título
  solo se usa para calcular el vector: lo que se guarda es el texto de la hija.
- **Más contexto no siempre ayuda.** Añadir también la sección baja el resultado en
  todos los tamaños (con 50 palabras, de 78,2 a 75,2; en inglés, de 73,1 a 67,3). Los
  títulos de sección («Historia», «Causas», «Background») se repiten entre artículos y
  acercan entre sí hijas que no tienen que ver.
- **Diferencia pequeña, contraste pareado.** Las dos configuraciones responden a las
  mismas preguntas, así que se cuentan las que acierta una y falla la otra: $b$ y $c$.
  Si fueran igual de buenas, $z=(b-c)/\sqrt{b+c}$ sería una normal estándar (prueba de
  McNemar). 30/24 frente a 40/32, las dos con título: 837 y 707, $z=3{,}3$. 30/24 con
  título frente a 75/60: 1.705 y 909, $z=15{,}6$.
- **El modelo multilingüe cruza idiomas.** Las preguntas están en español y un tercio de
  los padres, en inglés: su Recall@4 es del 78,2 %, tres puntos menos que el de los
  padres en español (81,3 %).
- **Lo que esta medida no dice.** Las preguntas las escribió un modelo leyendo el padre,
  preguntan por un dato concreto y un 17 % contiene el título del documento: se parecen
  al texto más que las de una persona y favorecen las ventanas pequeñas. Sirven para
  comparar configuraciones; la nota del buscador hay que ponerla con preguntas escritas a
  mano. En las preguntas sin el título, la configuración elegida también es la mejor
  (79,2 %).
- **Cambiar las hijas no toca los padres.** Al rehacer el paso 1 con 30 y 24, los
  ficheros de padres salieron idénticos byte a byte: los 6 campos del paso 2 siguen
  valiendo y no hubo que pagar nada otra vez.
- **Chroma busca de forma aproximada.** No compara la pregunta con los 35.865 vectores:
  recorre un grafo de vecinos (HNSW) y puede dejarse alguno. Con los valores por
  defecto coincidía con la cuenta exacta en el 98,2 % de los 10 primeros resultados; con
  32 vecinos por vector y 400 candidatos al construir y al buscar, en el 99,9 %, a 3 ms
  por búsqueda. El número de candidatos al buscar hay que darlo al crear la colección:
  cambiado después, no tuvo efecto en la prueba.
- **Repetir no duplica.** Cada vector entra con el id de su hija y con `upsert`. La
  colección apunta el modelo, la forma de montar el texto y una huella de su contenido:
  si nada cambia, la segunda ejecución no vectoriza (12 s); si cambia el modelo o la
  forma, se rehace entera, porque vectores de dos modelos no se pueden comparar; lo que
  ya no está en el corpus se borra.
- **El catálogo de series también se vectoriza, pero solo para saber qué serie se
  pregunta.** Un vector por serie con sus nombres, sinónimos y definición (de 50 a 130
  tokens). «GDP» devuelve PIB real (0,757), PIB per cápita real y PIB nominal. El valor
  saldrá siempre de `observaciones.csv`.
- **El umbral provisional de 0,35 ya no vale.** Con esta configuración, la similitud del
  mejor padre tiene mediana 0,78 con las preguntas generadas (el 5 % queda por debajo
  de 0,62), y una pregunta sin nada que ver («receta de tortilla de patatas») da 0,45.
  Hay que calibrarlo en el paso de evaluación con preguntas con y sin respuesta.
- **Un tropiezo con Chroma.** Pedir de una vez los metadatos de los 35.865 vectores
  falla («too many SQL variables»); pedir solo los vectores o solo los ids, no.

## Paso 4: consulta (cerrado el 16 dic 2026)

Resultado: `python src/4_consultar.py "pregunta"` responde los tres tipos de pregunta de la
guía. `src/consulta.py` decide el camino, busca y redacta; `src/series.py` lee los valores y
hace las cuentas. 62 comprobaciones sin modelo de lenguaje pasan (tipos de 45 preguntas,
ámbitos, rangos, valores iguales a los del CSV, abstenciones, citas y referencias).

- **Tres caminos, decididos con reglas y no con un modelo.** Cuantitativa: hay un año, la
  pregunta se parece a una serie del catálogo y no pide explicación. Mixta: compara años, o
  pide a la vez una cifra («cuánto») y una explicación («por qué»). Cualitativa: lo demás.
  Las reglas son expresiones regulares sobre palabras («cuánto», «por qué», «compara»), los
  años y los sinónimos de `ambitos.csv`. Sobre 45 preguntas escritas para probarlas fallaban
  3, las tres por «¿cuál fue…?», que puede pedir una cifra («¿cuál fue la inflación?») o una
  causa («¿cuál fue la causa?»): ahora, si hay una palabra de explicación al lado, manda la
  explicación. Límite: las reglas se han ajustado con esas mismas 45 preguntas; el acierto
  real se medirá con las preguntas de control.
- **Qué serie se pregunta lo dice un vector; el valor, nunca.** A la pregunta se le quitan
  países y fechas y lo que queda se compara con el vector de cada serie. Con la pregunta
  entera acertaba el concepto en 18 de 21 preguntas de prueba; sin países ni fechas, en 21
  de 21 (el nombre del país pesaba más que el del indicador). El valor sale de
  `observaciones.csv` por clave exacta (serie, ámbito, periodo) y se guarda como `Decimal`.
- **Las cuentas, con fórmula y en Python.** Variación entre niveles
  $g = 100\,(X_b/X_a - 1)$; acumulado de tasas $G = 100\,(\prod_t (1 + g_t/100) - 1)$;
  diferencia de ratios en puntos. Comprobado que componer las tasas de crecimiento del
  Banco Mundial da lo mismo que dividir sus niveles (España 2000–2010: 22,715 % por los dos
  caminos; China 1990–2020: 1.333,002 %). Sumar las tasas no da eso. De una serie mensual,
  el valor de un año es la media de sus meses, y se dice cuántos tenía.
- **Profundidad de una caída.** Para comparar crisis no basta el año siguiente: en 1929 el
  mínimo llega cuatro años después. $m = \min_{k=1..5} 100\,(X_{a+k}/X_a - 1)$. PIB per
  cápita de Estados Unidos (Maddison): −32,67 % tras 1929 (mínimo en 1933) y −3,63 % tras
  2008 (mínimo en 2009); España: −11,58 % (1933) y −7,66 % (2013). El horizonte de 5 años
  es una elección: está en `series.HORIZONTE`.
- **Si dos fuentes dan la misma magnitud, se enseñan las dos.** El paro de Estados Unidos en
  2010 es 9,63 según el Banco Mundial y 9,61 según la media de los 12 meses de FRED: salen
  ambas, cada una con su referencia y con la nota del catálogo (qué mide, desde cuándo).
  Las notas resuelven una de las validaciones de la guía: la inflación del Banco Mundial es
  la media anual, no la tasa interanual de diciembre.
- **Lo que no se calcula.** El tipo de cambio de España, Alemania, Francia e Italia pasa en
  1999 de la moneda nacional al euro dentro de la misma serie: una variación que cruce ese
  año no se calcula y la respuesta dice por qué.
- **Sin país en la pregunta, se avisa.** Se dan Mundo y Estados Unidos y se dice que es una
  elección por defecto, con la lista de ámbitos disponibles. Si la pregunta nombra un lugar
  que no está en el catálogo («Portugal»), no se da ninguna cifra: sería contestar con los
  datos de otro sitio. Se reconoce por una regla sencilla (palabra con mayúscula que no
  abre la frase, no es una sigla y no aparece en el catálogo), que puede equivocarse.
- **Abstención en dos capas, y las dos hacen falta.** Primera, en código: si el padre más
  parecido no llega al umbral, no se llama al modelo. Segunda, en el prompt: si las
  evidencias no tratan de lo que se pregunta, el modelo contesta la frase exacta. Ningún
  umbral separa bien: «¿Qué política económica aplicó Napoleón?» da 0,70 y «¿Qué cambió con
  Bretton Woods?» 0,63, porque el corpus tiene texto de economía parecido al de la primera.
  Con 0,55 (provisional) la primera capa rechaza 17 de 20 preguntas ajenas a la economía y
  el 1,3 % de las generadas en el paso 2; las de historia económica anterior a 1900 pasan
  la primera capa y las detiene la segunda (4 de 4 en la prueba). Además, una respuesta sin ninguna cita
  o cortada se descarta en código.
- **Las referencias las escribe el código.** El modelo solo pone los números [n]; la lista
  «Referencias:» sale de los metadatos de cada padre citado (título, sección, páginas si es
  un PDF, URL, revisión y fecha de extracción). Un modelo copia mal una dirección web y así
  no puede inventarla. El código avisa además de citas a evidencias que no existen, de
  párrafos sin cita y de cifras que no están en las evidencias (comparadas por sus dígitos:
  «12 400» y «12.400» son la misma). Desde el repaso ya no avisa: lo quita (ver «Lo que no
  se puede comprobar no se entrega», más abajo).
- **En una pregunta mixta el modelo no ve ninguna cifra de las series.** El contexto lo
  redacta el modelo con los documentos y el bloque «Cifras» lo escribe el código, con su
  fórmula y sus referencias. Si los documentos no bastan, la parte de contexto se abstiene y
  la de cifras responde.
- **Un año suelto no le dice nada al buscador.** «Compara 1929 y 2008» recupera solo textos
  de 1929 (similitud 0,64) y nada útil de 2008 (0,50); «Compara la crisis de 1929 y la de
  2008» recupera los dos sucesos (0,85 y 0,83). Dos mejoras medidas: al comparar dos años
  se busca por separado con cada uno y se toma la mitad de cada búsqueda; y si la pregunta
  nombra un año, pasan delante los padres que lo mencionan (en las 4.177 preguntas
  generadas con año, el padre esperado queda entre los 4 primeros en el 84,2 % en vez de
  en el 79,4 %; es optimista, porque esas preguntas salen del propio padre).
- **Modelo que redacta: local, elegido con una regla escrita antes de mirar.** La regla: el
  más rápido que responda con citas las preguntas con respuesta, se abstenga en las de
  fuera del corpus y no cite evidencias inexistentes; a igualdad, menos cifras cambiadas.
  Primera pasada, 12 casos y 4 modelos: `llama3.2:3b` respondió sobre el Imperio romano y
  dejó dos respuestas sin citas; `qwen3.5:4b` se abstuvo en tres preguntas con respuesta.
  La prueba tenía tres defectos, corregidos antes de decidir: el tope de 1.024 tokens cortó
  una respuesta en tres modelos (se añadió al prompt una regla de brevedad), la comprobación
  de cifras contaba como ajena «12 400» escrita «12.400», y un caso «de fuera» (la economía
  azteca) sí tiene texto en el corpus. Segunda pasada, 14 casos: `qwen3.5:9b` y `gemma4:12b`
  cumplen igual (9 de 9 con respuesta, 4 de 4 abstenciones, ninguna cita inventada) y fallan
  el mismo caso («Compara 1929 y 2008» sin texto). Desempate: `gemma4:12b` no cambia la forma
  de ninguna cifra y `qwen3.5:9b` una («17 000 millones» → «17 mil millones»). Queda
  `gemma4:12b` (16 s de media por respuesta; `qwen3.5:9b`, 12 s). Leída una respuesta suya
  frente a sus evidencias, frase a frase: fiel.
- **El modelo de pago responde mejor cuando falta una parte, y no es el que se usa por
  defecto.** Con evidencias que no daban la causa pedida, el local más estricto se abstuvo,
  el otro local presentó como causa algo que no lo era y el de la API dijo qué faltaba y
  contestó el resto. Se deja como opción (`--modelo`): la guía pide generación local y sin
  clave el sistema funciona igual. En esos modelos la temperatura no se puede fijar; la
  regla de 0,1 se cumple en todas las llamadas a Ollama.
- **Límites conocidos.** Una pregunta de cifra sin año («¿cuál es el paro de España?») va
  por el camino cualitativo. El contexto de Ollama pasa a 8.192 tokens en esta llamada:
  cuatro padres de 400 palabras no caben en los 4.096 por defecto. (El límite de las
  monedas, «en yenes», se quitó en el repaso: ver la sección siguiente.)

## Repaso del Paso 4: cinco respuestas malas y sus arreglos (16 dic 2026)

Al repasar el paso con 14 preguntas nuevas, que no se habían usado para ajustar las reglas,
el camino elegido era el correcto en 13, pero 5 respuestas eran malas. **Acertar el camino no
es acertar la respuesta**: hay que leer lo que sale, no solo contar etiquetas.

- **La serie se reconoce primero por su nombre, y después por el vector.** «Paro en Estados
  Unidos en abril de 2020» se abstenía teniendo el dato (14,80): sin palabra de pregunta
  («cuánto», «cuál fue») el camino dependía de un parecido de 0,60 entre la pregunta y la
  serie, y al quitar país y fecha quedaba «Paro en en», que se parece 0,15 a todo. Un vector
  de tres palabras no dice nada; el catálogo, en cambio, ya tenía «paro» como sinónimo.
  Ahora se buscan en la pregunta los nombres y sinónimos del catálogo tal cual, y el vector
  solo elige entre las series nombradas (sigue haciendo falta: «PIB» nombra cinco). Si
  además de la serie, el lugar y la fecha no queda nada («Población de la India en 1950»,
  «Crisis del petróleo de 1973»), no se sabe si se quiere la cifra o el suceso: se dan las
  dos cosas, y si los documentos no dicen nada salen solo las cifras.
- **Dos guardas, añadidas al ver fallar la primera versión.** Los sinónimos que son nombres
  propios («Bretton Woods», «Gran Depresión», «Wall Street») nombran un suceso o un lugar,
  no una magnitud: sirven para el vector de la serie, pero no cuentan como nombre. Y
  «¿cuánto duró…?» lleva «cuánto» sin pedir un valor de ninguna serie.
- **Medido antes de elegir.** Dos variantes: que el nombre literal cuente en todas las
  reglas, o solo en la regla nueva. Con las 45 preguntas del paso las dos aciertan todas;
  con 35 nuevas, la primera fallaba 1 y la segunda 0; pero con 13 preguntas más que llevan
  palabra de pregunta y nombran la serie con un sinónimo («¿cuánto valía el barril en
  1980?»), la segunda dejaba 5 sin cifra. Quedó la primera con las dos guardas: 45 de 45 y
  47 de 48. La que no coincide con su etiqueta, «¿Cuánto cayó Wall Street en 1929?», va por
  los documentos y responde con las caídas de cada jornada, citadas; es mejor respuesta
  que la media anual del índice. Límite: las preguntas y las reglas las ha escrito la misma
  mano, y las guardas salen de mirar los fallos. No es una medida independiente.
- **Si la serie no tiene el dato, antes de abstenerse se miran los documentos.** «¿Cuál fue
  la inflación de Alemania en 1923?» se abstenía porque la serie empieza en 1960, con la
  hiperinflación de Weimar en el corpus. Ahora, cuando el camino de cifras no encuentra
  ninguna, se sigue el de documentos, y la respuesta lleva una nota escrita por el código:
  lo anterior sale de los documentos citados y no de las series, y qué cubre cada serie. Si
  tampoco hay texto, la abstención es la frase exacta, con los dos motivos. No rompe la
  regla de las cifras: lo que el modelo escribe sale de un documento, con su cita, y la
  nota impide confundirlo con un valor de serie. Coste: esas preguntas pasan de
  contestarse al instante a esperar al modelo (de 5 a 9 s).
- **Un valor por defecto puede no tener sentido.** Sin país en la pregunta se daban Mundo y
  Estados Unidos. En el tipo de cambio, que va en moneda nacional por dólar, el de Estados
  Unidos es siempre 1: «¿cómo evolucionó el yen entre 1971 y 1985?» contestaba «1,00 →
  1,00». En ese concepto ya no hay ámbito por defecto: sin país ni moneda no se da cifra y
  se dice por qué. Y la moneda dice el país: «yen» es Japón (350,68 → 238,54 yenes por
  dólar, −31,98 %; menos yenes por dólar es un yen más caro: el signo se lee con la unidad).
- **Las monedas, en dos listas.** Yen, peseta, lira, rublo, yuan, rupia o libra esterlina
  solo pueden ser monedas: bastan para saber que se pregunta por un tipo de cambio. Libra,
  marco, franco y euro son también palabras corrientes o un apellido («en el marco del
  Plan Marshall», «Franco»): solo dicen el país cuando la pregunta ya es de tipo de cambio.
  «Real» no entra: «tipo de cambio real» no es el de Brasil.
- **«¿Cuánto subió…?» pide un cambio, no un nivel.** Con un solo año la respuesta daba el
  valor de ese año (paro de España en 2008: 11,25). Ahora añade el cambio respecto al año
  anterior, con su fórmula: en un ratio, la diferencia en puntos (2007 → 2008: +3,02); en
  un nivel o un índice, la variación en % (PIB per cápita de Estados Unidos, 1929 → 1930:
  −10,53 %). En una tasa de variación no se añade nada: el valor del año ya es ese cambio.
- **Límites que quedan, vistos en el repaso.** «Tras 1985» se lee igual que «en 1985»: para
  lo que pasó después hay que dar el rango («entre 1985 y 1987»: −39,36 %). Con mes no se
  calcula el cambio respecto al mes anterior. «¿Cuántos bancos quebraron en Estados Unidos
  en 1931?» no nombra ninguna serie, pero se parece 0,35 a la del paro, justo el mínimo, y
  responde con el paro: ese mínimo está sin calibrar y hay que hacerlo con las preguntas de
  control. «IPC de Estados Unidos en 1980» da la inflación y no el índice: el nombre vale
  para dos conceptos y decide el vector.
- Las comprobaciones sin modelo pasan de 62 a 96 (los cinco casos y sus contrarios: lo que
  no debe cambiar).
- **El umbral, vuelto a medir: solo separa lo que no es economía.** Mejor similitud entre
  las 4 evidencias, que es lo que mira la primera capa. Preguntas con respuesta: las 11.621
  generadas en el paso 2 (mediana 0,775; percentil 5, 0,623; mínimo 0,367) y 24 escritas a
  mano (de 0,632 a 0,864). Preguntas sin respuesta en el corpus, 24 en tres grupos de 8:
  nada que ver con la economía, economía anterior a 1900 y economía sin texto en el corpus.
  Con 0,55 se pierde el 1,1 % de las generadas (126) y ninguna de las escritas a mano, y se
  paran 7 de 8, 2 de 8 y 1 de 8. Con 0,65 se pierde el 8,6 % y sigue pasando la mitad de
  las anteriores a 1900. «¿Qué es una opción financiera europea?» (0,756, sin respuesta)
  se parece más al corpus que «¿Qué cambió con Bretton Woods?» (0,632, con respuesta):
  ningún número las separa, porque el vector mide de qué se habla, no si el texto contesta.
- **La segunda capa hace el trabajo; la primera ahorra la llamada.** Pasadas las 48 por el
  sistema entero con el modelo local: de las de fuera, el umbral paró 10 y el modelo se
  abstuvo en 13 de las 14 restantes; las 24 con respuesta se respondieron todas (mediana
  14 s; una abstención del modelo tarda de 1 a 7 s y una del umbral, nada). La que el
  modelo respondió, sobre el mercantilismo del siglo XVII, estaba mal etiquetada: el corpus
  tiene ese párrafo (antecedentes de la industrialización por sustitución de
  importaciones) y la respuesta lo cita. Es la segunda vez que una pregunta «de fuera»
  resulta estar dentro: antes de dar una pregunta por ajena hay que buscarla en el corpus.
- **Una medida que no se puede repetir no vale.** En el paso 4 se apuntó que 0,55 rechazaba
  el 1,3 % de las generadas y 17 de 20 preguntas ajenas; las 20 preguntas no se guardaron
  y el 1,3 % no sale al repetirlo (sale 1,1 %). Las listas de hoy y el guion que las mide
  quedan guardados para poder repetirlo cuando cambie el corpus o el umbral.
- **El aviso de «párrafos sin cita» da falsas alarmas.** Saltó en 6 de las 24 respuestas y
  en ninguna había una afirmación sin cita: cinco eran la frase en la que el modelo dice
  qué no aparece en las evidencias (lo pide el prompt) y una, el encabezado de una lista.

## Repaso del Paso 4: lo que no se puede comprobar no se entrega (16 dic 2026)

Al repasar la redacción salió el hueco: una respuesta sin ninguna cita se descartaba, pero una
respuesta con citas y además una frase suelta sin cita salía entera, con un aviso que solo se
veía al depurar. La cifra se contrastaba con las cuatro evidencias juntas, no con la que citaba
la frase. Requisito: una frase sin cita o con un dato que no está en su fuente no se entrega.

- **Tres salidas posibles y la elegida.** Descartar la respuesta entera (lo más estricto: una
  frase tira todo lo demás), volver a pedirla al modelo (recupera frases, dobla el tiempo y
  añade un segundo prompt) o quitar solo lo que no se puede comprobar y decirlo. Se eligió la
  tercera: no tarda más y nunca es peor que abstenerse.
- **La unidad es la frase citada, no la frase.** Partir un texto en frases falla con «EE. UU.»
  o «George C. Marshall». `comprobar` (`src/consulta.py`) corta cada línea en tramos que
  acaban en cita y junta los tramos hasta el que cierra la frase: «A [3], y B [4].» son dos
  tramos y una frase. Una cita vale para todo lo escrito desde la cita anterior de su párrafo.
- **Qué se queda y qué se va.** Se queda la frase que cita evidencias que existen y cuyas
  cifras y fechas están en esas evidencias o en la pregunta. Se va la que cita una evidencia
  que no existe o trae una cifra que no está en la evidencia citada. Lo que queda detrás de la
  última cita de un párrafo se va; y si era el final de una frase, se va la frase entera,
  porque sin su final no se entiende. Dos excepciones: el encabezado de una lista («…los
  siguientes:»), que se queda si debajo queda algo citado y no lleva cifras, y la frase que
  dice qué falta en las evidencias («Las evidencias no mencionan…»), que no puede traer cifras
  nuevas y se corta donde empieza a explicar («…, ya que…»), para que no lleve pegada una
  afirmación. Si no queda ninguna frase citada, la respuesta es la abstención.
- **Lo que se quita, se dice.** La respuesta lleva debajo «Nota: el sistema ha quitado de esta
  respuesta una frase que no se podía comprobar…», y al depurar se ve cada trozo y su motivo.
  Los tres avisos antiguos desaparecen: ya no hay nada que avise y no actúe.
- **Medido con 48 preguntas y dos modelos locales.** `gemma4:12b`: 25 respuestas, 153 frases
  citadas, ninguna quitada. `qwen3.5:9b`: 26 respuestas, 3 con una frase quitada. Ninguna de
  las tres era un dato inventado: una dejaba la conclusión detrás de la última cita y dos
  traían una fecha que estaba en otra de las cuatro evidencias y no en la citada («16 de
  junio de 1933» citando [4] cuando está en [1]). Ese es el precio de la regla: se pierde
  una frase cierta si está mal citada. Quien va a la fuente citada tiene que encontrar el dato.
- **Retocar el prompt salió peor que no tocarlo.** Para reconocer la frase de «qué falta» se
  le pidió al modelo una forma fija. Primera redacción («acaba con una frase que empiece
  por…»): `gemma4:12b` pasó a escribirla en 10 de 14 respuestas (antes, 11 de 25), a veces sin
  sentido («Las evidencias no mencionan otros factores») y una vez con una afirmación sin cita
  pegada. Segunda redacción, con la condición explícita («si las evidencias responden a todo,
  no la escribas»): `gemma4:12b`, 0 de 25; `qwen3.5:9b`, 25 de 25, tres de ellas la frase
  sola, sin nada detrás. Una frase entre comillas en el prompt funciona como un disparador en
  un modelo pequeño, y cada modelo reacciona distinto. El prompt se quedó como estaba: el
  código reconoce las cuatro formas que los modelos ya usaban, y la garantía está en el
  código, no en lo que se le pide al modelo.
- **Las pruebas con respuestas inventadas no bastan.** Las 22 comprobaciones nuevas pasaban y
  la primera pasada real quitó un encabezado bueno: iba al final de un párrafo («… [1]. El
  programa incluía:»), no solo en su línea, y ningún caso inventado lo tenía. Hay que pasar
  siempre respuestas reales del modelo por lo que se escribe para comprobarlas.
- **Lo que el código no puede garantizar.** Citas y cifras, sí. Que una frase sin cifras diga
  lo mismo que su evidencia, no. Leídas frase a frase contra sus evidencias las respuestas de
  cuatro preguntas (dos con evidencias en inglés): `gemma4:12b`, unas 24 frases y ningún error
  de hecho; copia o traduce casi literal. `qwen3.5:9b`, unas 27 frases y 4 que cambian lo que
  dice la fuente: da por hecho algo que la fuente deja en duda («sin poder venderlos», cuando
  el texto dice que no está claro), atribuye a Deng Xiaoping la primera zona económica
  especial que la evidencia sitúa bajo Hua Guofeng, y dos resúmenes que alteran el sentido.
  Redacta más y se equivoca más. Es una muestra pequeña y una sola lectura: la medida de
  verdad es la del paso 6.
- **Tiempos de esa pasada.** `gemma4:12b`: mediana de 12,3 s por respuesta (máximo 21,4), 170
  palabras; las 23 preguntas sin respuesta en el corpus, paradas. `qwen3.5:9b`: 18,1 s
  (máximo 28,5), 216 palabras; 22 de 23 paradas (la otra, una frase que dice que no tiene el
  dato, con cita). El prompt más largo midió 2.524 tokens de los 8.192 del contexto y
  ninguna respuesta se cortó.
- **Límites.** Los números de una sola cifra no se comprueban (se confundirían con la
  numeración de las listas). Una cita puesta al final de un párrafo cubre todas sus frases.
  Una frase mal citada sin cifras no se detecta. Las comprobaciones sin modelo pasan de 96 a
  121.

## Repaso del Paso 4: decisiones y pruebas que se quedan (16 dic 2026)

Último bloque del repaso: qué valores se quedan, con qué dato, y qué parte de lo medido pasa al
repositorio para poder repetirlo.

- **Modelo que redacta: `gemma4:12b`.** Frente a `qwen3.5:9b` es más rápido (12,3 s contra
  18,1 s de mediana), no perdió ninguna frase por mal citada (el otro, 3 de 26 respuestas) y,
  en lo leído frase a frase, no cambió lo que decía ninguna fuente (el otro, 4 de unas 27).
- **El mínimo para ir a por cifras sube de 0,35 a 0,55.** «¿Cuántos bancos quebraron en Estados
  Unidos en 1931?» se parece 0,35 a la serie de paro y respondía con ella: una cifra que no es
  la pedida, dicha con seguridad, es peor que una abstención. Con 74 preguntas etiquetadas por
  camino (8 de ellas de ese tipo: «cuántos…» con año y sin serie), van por el camino
  equivocado 3 con 0,35, 1 con 0,45 y 0 con 0,55. Subirlo no rompe ninguna pregunta de cifras:
  desde que se reconoce el nombre literal de la serie, solo 2 de las 30 dependen del parecido,
  y dan 0,63 y 0,64. Margen estrecho y lista corta: hay que confirmarlo con las preguntas de
  control.
- **Cuatro evidencias, de momento.** El padre esperado está entre las K evidencias en el
  72,8 % de las preguntas generadas con K = 2, 78,4 % con 3, 81,8 % con 4, 84,1 % con 5,
  85,5 % con 6 y 87,5 % con 8. Cada evidencia más son unas 290 palabras de prompt y cada vez
  aporta menos. Es un experimento para registrar en el paso 6 (acierto, tiempo y fidelidad
  según K), no para decidirlo a ojo. Adelantar los padres que mencionan el año de la pregunta
  suma 1,7 puntos con K = 4 y nada con K = 12, como debe ser: solo reordena los candidatos.
- **Sin segunda llamada para verificar cada frase.** Taparía lo que el código no ve (una frase
  sin cifras que cambia lo que dice su fuente) y doblaría el tiempo. Se decide con la medida
  de fidelidad del paso 6.
- **Lo medido tiene que poder repetirse.** Las cifras de la primera noche no se pudieron
  reproducir porque sus preguntas no se guardaron. Las del repaso van a
  `evaluation/preguntas_repaso.csv`: 74 con el camino esperado y 48 con si deben responderse o
  acabar en abstención. No son las preguntas de control: se escribieron para ajustar las
  reglas y no sirven para medir el sistema con independencia.
- **Pruebas sin modelo, en `tests/`.** `python tests/prueba_consulta.py` pasa en unos segundos
  49 pruebas (las 121 comprobaciones del repaso, agrupadas): los caminos, que cada cifra es la
  del CSV y cada cálculo el que se hace aparte, lo que el código hace con cada respuesta
  posible del modelo y la comprobación de citas. Donde el sistema llamaría al modelo se pone
  una función que devuelve un texto fijo: así se prueba el código que rodea al modelo sin
  depender de lo que el modelo conteste ese día. Comprobado que detectan un cambio: con el
  mínimo antiguo de 0,35 fallan 3.
- **Límites que se dejan apuntados.** «Tras 1985» se lee como «en 1985»; con un mes no se
  calcula el cambio respecto al mes anterior; «IPC» da la inflación y no el índice; el signo
  del tipo de cambio no se explica (menos yenes por dólar es un yen más caro).

## El enunciado oficial: frase de abstención, «por habitante» y evolución año a año (16 dic 2026)

Hasta hoy el proyecto se había construido con la guía docente y los ejemplos del profesor. Al
leer el enunciado oficial en PDF aparecen requisitos que el sistema no cumple. Aprendizaje
general: el enunciado se lee entero antes de la primera línea de código, y una regla que viene
de un ejemplo (la frase de abstención) no es un requisito hasta que se contrasta con él.

- **La frase de abstención es literal.** El enunciado la fija, como requisito prioritario: «No
  dispongo de evidencia suficiente para responder». La que usaba el sistema venía de uno de los
  ejemplos. Es una constante (`MENSAJE_SIN_DATOS`, en `src/prompts.py`) y cambiarla es una línea;
  lo que no es una línea es comprobar qué hace el modelo con ella.
- **Con la frase nueva, el modelo la usa también para decir qué parte no sabe.** En 4 de 25
  respuestas acaba con «No dispongo de evidencia suficiente para responder sobre el impacto
  económico o social específico del euro en 1999». Es justo lo que pide el enunciado («si solo
  puede justificar una parte, debe distinguirla de lo que desconoce»), pero el código daba por
  abstención cualquier respuesta que *contuviera* la frase: esas 4 respuestas, bien citadas, se
  habrían tirado enteras. Regla nueva (`se_abstiene`): es una abstención si el texto *empieza*
  por la frase y, además, no cita nada o no dice nada más. Si detrás viene una parte citada, es
  una respuesta parcial y sigue hacia la comprobación de citas.
- **Medido antes y después con las 48 preguntas del repaso y `gemma4:12b`:** 25 de 25 con
  respuesta, respondidas; 23 de 23 sin respuesta, paradas (10 por el umbral y 13 por el modelo,
  las 13 con la frase exacta). Mediana de 13,8 s. No cambia nada, pero había que medirlo: una
  frase entre comillas en el prompt es un disparador, y cambiarla puede cambiar cuándo se dispara.
- **«PIB real por habitante» elegía el PIB total.** Es una de las ocho preguntas de ejemplo del
  enunciado. Causa: el catálogo conocía «PIB por habitante» y «PIB per cápita», pero en la
  pregunta las palabras no van seguidas; el nombre literal que sí aparecía era «PIB real», y
  ganaba. El arreglo es de datos y no de código: cuatro sinónimos más en las dos series de PIB
  per cápita de `indicadores.csv`. Como el nombre más largo se busca primero, «PIB real por
  habitante» se reconoce antes que «PIB real». Comprobado con 22 formas de nombrar los ocho
  indicadores del anexo 2: solo fallaban esa y «PIB real per cápita».
- **Tocar el catálogo cambia los vectores.** El texto que se vectoriza de cada serie incluye sus
  sinónimos: hay que volver a ejecutar `src/3_vectorizar.py` (rehace solo las 22 series, en
  segundos) y vigilar los 128 tokens del modelo de embeddings: las dos series pasan de 65 y 86
  tokens a 89 y 110.
- **Una evolución no son dos extremos.** A «¿Cómo evolucionó el desempleo en España entre 2008 y
  2015?» el sistema daba 11,25, 22,06 y la diferencia. El dato que cuenta la historia, el máximo
  de 26,09 en 2013, no salía. Ahora un periodo se enseña en una tabla año a año, con una columna
  por país, y debajo el máximo, el mínimo y la variación con su fórmula. Si dos fuentes miden lo
  mismo, hay dos tablas, cada una con su referencia.
- **Reglas de la tabla.** Hasta 30 años, todos; con más, uno de cada 5 o de cada 10, y siempre
  el primero y el último con dato. El máximo y el mínimo se buscan en todos los años del periodo,
  no solo en los que se enseñan. De una serie mensual, cada año es la media de sus meses, y se
  avisa de los años que no tienen los 12. Si la serie cambia de moneda dentro del periodo (la
  peseta, en 1999) se enseñan los valores, pero no se calcula ni extremo ni variación: comparar
  149 pesetas con 0,94 euros no significa nada.
- **Huecos que siguen abiertos frente al enunciado.** «Europa y Asia» no son ámbitos del
  catálogo y la respuesta da solo el Mundo sin avisar de lo que falta; «los años setenta» y
  «durante la pandemia» no se leen como un periodo, así que esas preguntas salen sin cifras.
- Las pruebas sin modelo pasan de 49 a 56.

## Texto enlazado: los hechos llevan cita, las frases de enlace no (16 dic 2026)

Las respuestas eran correctas pero se leían como una lista de datos: 10 de 24 usaban una lista
con puntos y casi ninguna frase enlazaba con la anterior. El requisito se afina: se pueden
añadir frases conectoras para que la respuesta sea un texto con sus citas; lo que no puede ir
sin referencia son los hechos.

- **Relajar la comprobación no bastaba.** Medido con 76 respuestas reales: los modelos solo
  habían escrito 2 frases sin cita, porque el prompt les exigía cita en toda frase y les dejaba
  contestar con listas. El texto enlazado no sale de dejar pasar más cosas, sino de pedirlo.
- **Dos redacciones del prompt, probadas antes de tocar el proyecto** con las mismas 24
  preguntas con respuesta. La elegida cambia dos reglas: la 2 distingue el hecho («un dato, una
  fecha, una cifra, un nombre, una causa o una consecuencia»), que lleva cita, de la frase que
  solo presenta o enlaza lo ya citado, que no la lleva y no puede añadir ningún hecho; la 7
  pide un texto seguido de dos o tres párrafos, sin listas. Resultado frente al prompt
  anterior: ninguna respuesta con lista (antes 10), 168 hechos citados (antes 154), las frases
  que empiezan por un conector pasan de 24 de 171 a 54 de 173 (recuento aproximado, con una
  lista de conectores), ninguna abstención de más y el mismo tiempo (mediana de 14,7 s frente a
  14,0). La otra redacción, que dejaba la regla 2 como estaba y añadía una regla aparte, daba
  también texto seguido, con menos hechos citados (144).
- **El modelo mete los conectores dentro de frases citadas** («Además, … [3]», «No obstante,
  … [4]»): en 48 respuestas no escribió ni una frase de enlace suelta. Aun así el código tiene
  que saber qué hacer con ellas, porque otro modelo sí las escribe.
- **Qué es una frase de enlace para un programa que no entiende el texto.** No puede saber si
  una frase afirma algo; sí puede mirar si trae algo que no esté ya dicho con cita. La regla
  (`es_de_enlace`): la frase sin cita se queda si no tiene cifras (salvo las de la pregunta),
  ni nombres propios nuevos, y si todas sus palabras con contenido están ya en la pregunta o
  en las frases citadas de la misma respuesta, sin contar una lista corta de palabras que solo
  organizan («causas», «principales», «siguiente», «además»…). Las palabras se comparan por
  su principio, para que «económica» y «económico» sean la misma.
- **Cómo se eligió la regla: quitando la cita a hechos de verdad.** A cada frase citada de
  las respuestas reales se le quita la cita y se pregunta a la regla si la daría por frase de
  enlace. Una regla que solo mirase cifras y nombres propios dejaba pasar 70 de 154 hechos
  (45 %). La elegida, ninguno de 154 con el prompt anterior ni de 168 con el nuevo. Es la
  misma idea que probar el validador con copias rotas: una comprobación se mide con lo que
  tiene que rechazar.
- **La cola se mira frase a frase.** Antes, lo que iba detrás de la última cita de un párrafo
  se juzgaba entero: si empezaba por «Las evidencias no mencionan…», todo lo que siguiera se
  quedaba. Ahora cada frase se clasifica por separado: la que dice qué falta, el encabezado
  de una lista, la de enlace, o un dato sin fuente, que se quita.
- **Límites.** Una frase que combina palabras ya citadas para afirmar una relación nueva pasa
  por frase de enlace. La lista de palabras que organizan está hecha a mano. Y como el modelo
  local no escribe frases de enlace sueltas, la regla está probada con casos fabricados y con
  el control de los hechos sin cita, no con frases de enlace reales.
- Las cifras de las series siguen saliendo en su bloque, escritas por el programa: una tabla
  o una línea por dato, cada una con su referencia.
- **El sistema entero después del cambio**, con las 48 preguntas del repaso y `gemma4:12b`:
  25 de 25 con respuesta, respondidas; 23 de 23 sin respuesta, paradas (10 por el umbral y 13
  por el modelo); ninguna respuesta con lista, ninguna frase quitada, ninguna cortada; mediana
  de 15,3 s (máximo 30,6) y 214 palabras (antes 13,8 s y 189 palabras).
- **Con el otro modelo local (`qwen3.5:9b`) y el mismo prompt:** 25 de 25 y 22 de 23, también
  en texto seguido y sin listas, con mediana de 17,4 s. En 5 respuestas se quita una frase
  porque trae una cifra que no está en la evidencia que cita (antes del cambio eran 3
  respuestas con una frase quitada): con un texto más largo este modelo se equivoca más de
  evidencia. Es un motivo más para dejar `gemma4:12b` por defecto. Una de sus frases de «qué
  falta» empezaba por «No aparecen en las evidencias…», que es como lo dice el propio prompt,
  y el código no la reconocía: añadida.
- Las pruebas sin modelo pasan de 56 a 68.

## Regiones y periodos con nombre (16 dic 2026)

El enunciado dice que se puede preguntar por «países, continentes, regiones, áreas económicas
o el conjunto del mundo» y que, en un resultado agregado, hay que identificar «los
territorios incluidos y el método de agregación». El catálogo solo tenía 12 países, la zona
euro y el Mundo, y de las 8 preguntas de ejemplo del enunciado cuatro salían cortas o sin
cifras: «los años setenta» y «la pandemia» no se leían como periodo y «Europa y Asia» no
existían.

- **Lo que publica la fuente, comprobado en su API antes de decidir nada.** El Banco Mundial
  no tiene «Europa» ni «Asia». Tiene 7 regiones que no se solapan y suman sus 217 economías
  (Europa y Asia central, 58; Asia oriental y el Pacífico, 37; Asia meridional, 6; América
  Latina y el Caribe, 42; Oriente Medio, Norte de África, Afganistán y Pakistán, 23; África al
  sur del Sahara, 48; América del Norte, 3) y, aparte, la Unión Europea (27) y la zona euro
  (21). Las regiones tienen dato desde 1960 o 1961 en el PIB y desde 1991 en el paro; en
  inflación, desde años distintos (Europa y Asia central, solo desde 1992).
- **El método de agregación cambia con la serie, y eso cambia cómo se lee la cifra.** Lo dan
  los metadatos de cada serie: media ponderada (crecimiento, PIB per cápita, paro, comercio,
  inversión), total con los huecos estimados (PIB real y nominal) y **mediana** (inflación).
  La inflación de América Latina en 1990 es la del país «del medio» (21,5 %), no una media en
  la que pese la de Brasil, que ese año fue del 2.947,7 %. Si la respuesta no lo dijera, la
  cifra se leería mal.
- **Decisiones**, las tres con sus alternativas:
  1. «Europa» y «Asia» llevan a los agregados más cercanos que sí publica la fuente (Europa →
     Europa y Asia central y Unión Europea; Asia → Asia oriental y el Pacífico y Asia
     meridional) y la respuesta dice que son aproximaciones. Se descartó elegir uno por
     continente (deja fuera a Rusia, al Reino Unido o a la India sin que se vea) y calcular
     el continente sumando países (no sería la cifra de ninguna fuente).
  2. Entran las 7 regiones y la Unión Europea, y no solo las cuatro que pide la pregunta de
     ejemplo: así el Mundo queda descrito como la suma de sus regiones y se cubren América
     Latina, África o Norteamérica.
  3. Como periodo se leen las décadas («los años setenta» = 1970–1979, que no admite
     discusión) y la pandemia (2019–2023: el año anterior como referencia y hasta que la OMS
     dio por terminada la emergencia, fechas que están en el corpus). Las demás crisis se
     quedan fuera: sus fechas son discutibles y habría que justificarlas una a una.
- **Catálogo.** `ambitos.csv` pasa de 14 a 22 filas y gana dos columnas: `composicion` (los
  territorios de cada agregado, en códigos ISO; el Mundo, sus 7 regiones) y `aproxima` (los
  nombres que la fuente no publica y para los que ese agregado es el más cercano).
  `indicadores.csv` gana `agregacion`. Las regiones se añaden a 8 series; la deuda pública y
  el tipo de cambio no las llevan, porque la fuente casi no tiene dato. El validador comprueba
  que solo los agregados llevan composición, que un nombre aproximado no es a la vez sinónimo
  de otro ámbito y que toda serie con agregados dice su método: probado con 12 copias rotas a
  propósito, 12 detectadas.
- **Descarga:** 20.539 observaciones (antes 16.839). Son 3.699 de las regiones (entre 420 y
  481 por región) y una más de la producción industrial de Estados Unidos: FRED publicó
  noviembre de 2026 entre una descarga y otra y revisó los cinco meses anteriores. Todo lo
  demás queda con los mismos valores. Al cambiar los ámbitos de una serie el bruto guardado
  ya no coincide con el catálogo y el script se para: hay que volver a descargar con
  `--actualizar`.
- **La API del Banco Mundial se cuelga a ratos, y esperar más en la misma petición no
  ayuda.** El primer intento se paró en la deuda pública tras cuatro peticiones sin
  respuesta (unos dos minutos y medio). El script no había escrito nada: solo escribe
  `observaciones.csv` cuando todas las series han pasado las comprobaciones, así que un
  corte a medias no deja datos mezclados. Medido después: una petición estuvo 150 s sin
  devolver el primer byte y la misma, repetida 14 s más tarde, contestó en 0,6 s. Minutos
  después las diez direcciones contestaban en menos de un segundo y el segundo intento
  acabó sin incidencias. Ante un corte así, lo que funciona es repetir.
- **La base vectorial también guarda los ámbitos.** Cada serie lleva sus ámbitos como
  metadato en Chroma, así que tras cambiar el catálogo hay que pasar `3_vectorizar.py`: no
  vuelve a calcular ningún texto que no haya cambiado, pero actualiza las 22 series.
- **Leer la pregunta.** Un nombre de `aproxima` lleva a varios agregados y queda apuntado
  para la nota. Si detrás viene una parte («Europa del Este», «África occidental»), el
  agregado no se da: sería responder a otra pregunta. Una década o la pandemia solo cuentan
  si la pregunta no trae ningún año («durante la pandemia, en 2020» es 2020). La respuesta
  dice siempre qué años ha entendido.
- **Dos reglas de camino nuevas.** (1) Con una serie nombrada y un periodo, a la explicación
  la acompaña la evolución de esa serie («…y la inflación de los años setenta» da el texto y
  la tabla), salvo que la pregunta pida una definición («¿Qué fue la crisis de deuda…?»
  nombra «deuda», pero no pide cifras). (2) Comparar la evolución de una serie entre
  territorios es una pregunta de cifras y no llama al modelo; antes iba como comparación de
  crisis y encabezaba la respuesta con una abstención. Medido con las 122 preguntas ya
  etiquetadas: ninguna cambia de camino. Se añaden 18 preguntas con región o periodo; las
  dos excepciones salieron de ellas, así que no son una medida independiente.
- **En la respuesta**, bajo las cifras: qué se ha entendido («La pregunta dice «Europa», que
  la fuente no publica como agregado…»), cómo calcula la fuente cada agregado y qué
  territorios incluye (cuántos, los que están en el catálogo por su nombre y la lista
  completa en códigos ISO).
- **Las 8 preguntas de ejemplo del enunciado, por el sistema entero** (en la copia, con
  `gemma4:12b`): responden las 8. Tres son explicaciones (de 19 a 21 s); cuatro son cifras
  y no llaman al modelo (menos de 2 s): paro de España 2008–2015, PIB real de España
  2019–2023, crecimiento del Mundo frente a Europa y Asia, y PIB por habitante de España
  frente a la zona euro; la de las crisis del petróleo y la inflación lleva texto y tabla
  (18,5 s).
- Las pruebas sin modelo pasan de 68 a 77, y detectan cinco roturas hechas a propósito.
  Tres de las nuevas necesitan los datos de las regiones: fallan hasta que se descargan.
- **Límites.** «América» no se lee (unas veces es el continente y otras Estados Unidos).
  «Los ochenta», sin «años», tampoco. Con dos décadas en la misma pregunta solo se lee la
  primera. Una respuesta enseña un solo concepto: la de las crisis del petróleo da la
  inflación, no el precio del crudo. La composición es la clasificación de hoy, la que da
  la API: no se ha comprobado qué economías entraban en cada agregado en cada año (la fuente
  dice que sus reglas buscan un conjunto coherente de un año a otro). Y la magnitud tiene que estar nombrada: «¿Cuánto creció Asia
  oriental?», sin decir «el PIB», no va a las series.

## Paso 5: la aplicación web, primera parte (16 dic 2026)

El enunciado pide una «aplicación conversacional funcional» que se ejecuta en directo con
preguntas desconocidas, y en la demostración se observan la recuperación de evidencias, la
latencia y la abstención. Hasta aquí el sistema solo se podía usar desde la terminal.

- **Qué va en cada sitio.** El sistema completo no cabe en un servicio de páginas estáticas:
  el modelo que redacta necesita la tarjeta gráfica y la base vectorial ocupa 200 MB. Así
  que hay dos piezas: un servidor pequeño en el propio ordenador, que es el que responde de
  verdad, y una página hecha solo con HTML, CSS y JavaScript, que es lo único que podría
  publicarse fuera (con respuestas guardadas; queda para más adelante).
- **La página es un chat y cada pregunta se responde por separado.** Se ve el hilo de
  preguntas y respuestas, pero una pregunta no hereda nada de la anterior. Motivo: las reglas
  que leen la pregunta trabajan con una sola, y un «¿y en Alemania?» mal entendido daría una
  respuesta equivocada sin avisar. En la demostración las cinco preguntas no tienen relación.
- **No se escribe letra a letra.** Es lo que hacen los chats, pero aquí el texto del modelo se
  comprueba entero antes de enseñarlo: una frase sin cita, o con una cifra que no está en la
  evidencia que cita, se quita. Enseñar el texto mientras se genera sería enseñar frases que
  luego desaparecen. En su lugar, la página dice por qué etapa va: pregunta leída y qué pide,
  cuántas evidencias superan el mínimo y con qué similitud, redacción, citas comprobadas,
  cifras leídas. La espera enseña la arquitectura.
- **Cómo llegan las etapas.** `consulta.responder` acepta una función `avisar` y la llama en
  cada etapa; sin ella se comporta igual que antes (hay una prueba que lo comprueba). El
  servidor responde en un hilo aparte, mete cada aviso en una cola y los va enviando a la
  página como líneas de texto, un objeto JSON en cada una, por la misma respuesta HTTP. La
  página lee esa respuesta a medida que llega. Es más sencillo que abrir un segundo canal y
  no hace falta ninguna biblioteca.
- **Una pregunta cada vez.** El modelo de embeddings, la base vectorial y el modelo que
  redacta son uno: un cerrojo hace que dos preguntas simultáneas esperen su turno. Si algo
  falla (Ollama apagado, por ejemplo), a la página le llega un aviso de error con lo que hay
  que hacer, y el turno queda libre.
- **Cargar el modelo al arrancar, con el mismo contexto.** El servidor carga al empezar todo
  lo que tarda y deja el modelo en memoria con una petición vacía. Tiene que pedir el mismo
  tamaño de contexto que usarán las preguntas (8.192): si no coincide, Ollama vuelve a
  cargar el modelo en la primera pregunta. Medido: cargarlo de nuevo cuesta 2,7 s; una
  explicación, 18,9 s; una pregunta de cifras, 0,1 a 0,2 s.
- **Lo que llega es texto, nunca HTML.** La respuesta trae texto de documentos y de un
  modelo: la página lo escribe siempre como texto y solo convierte en enlace una dirección
  que empiece por `http`. El servidor escucha solo en el propio ordenador y solo acepta la
  pregunta como JSON, para que otra página abierta en el navegador no pueda enviarle
  preguntas con un formulario.
- **El aspecto sale del tema.** Papel frío, tinta azul, verde de libro mayor para lo que se
  puede pulsar y rojo reservado a las cifras negativas; una doble raya cierra cada
  respuesta, como se cierra una cuenta, y debajo van las fuentes. El título va en Old
  Standard TT, que imita la imprenta científica de principios del siglo XX, y el texto en
  Libre Franklin, la familia de los gráficos de prensa de ese siglo. Las dos son libres y
  van dentro del proyecto: la página se ve igual sin conexión. Comprobado al leer los
  ficheros: Libre Franklin no tiene cifras de ancho fijo y Old Standard TT sí, así que las
  tablas de cifras tendrán que ir en la segunda para que las columnas cuadren.
- **Pruebas.** Cuatro nuevas para las etapas en las pruebas de la consulta (81 en total) y
  ocho para el servidor, que hablan con la aplicación en memoria, sin abrir ningún puerto ni
  llamar al modelo: etapas y respuesta de una cifra, frase exacta de abstención, fallo de
  Ollama, peticiones mal hechas, y que no se sirve ningún fichero de fuera de la carpeta de
  la página. Detectan cuatro roturas hechas a propósito. Además se probó en el navegador:
  una pregunta de cifras, una explicación, una abstención y la vista de móvil.
- **Falta:** las citas todavía no se pueden pulsar y las cifras salen como texto alineado, no
  como tabla; no hay registro de consultas ni exportación a Excel; no hay versión publicada.

## Paso 5: la espera y el modelo que redacta (16 dic 2026)

Al probar la página, una explicación tardó 33,5 s. Antes de cambiar nada se midió en qué se
iban.

- **Casi todo el tiempo es escribir.** Con el modelo local, leer la pregunta y buscar las
  evidencias cuesta menos de medio segundo, leer el prompt (unos 2.400 tokens) 0,1 s, y la
  primera palabra sale al segundo. Lo demás es generar la respuesta: de 275 a 370 tokens a 10
  u 11 tokens por segundo, es decir, de 28 a 36 s. Comprobar las citas, 9 milésimas.
- **El portátil estaba en modo de bajo consumo**, con la batería al 6 % (`pmset -g` lo dice:
  `lowpowermode 1`). La pregunta sobre Bretton Woods, que horas antes había tardado 18,9 s,
  tardó 38,0 s. Es la explicación más probable de la diferencia, pero no se ha medido
  desactivando ese modo. Para una demostración con el modelo local: enchufado y comprobarlo.
- **La alternativa es un modelo por API, que el enunciado permite** («un único modelo de
  lenguaje […] ya sea local o accedido mediante API»). Medido con las mismas evidencias y el
  mismo prompt, cuatro preguntas por la API y tres con el modelo local (segundos de la
  llamada al modelo):

  | Modelo y ajuste | Segundos | Palabras | Frases quitadas |
  |---|---|---|---|
  | `gemma4:12b`, local, en bajo consumo | 28 a 36 | 208 a 244 | 0 |
  | API de Claude, modelo mayor, razonamiento medio | 12,9 a 15,0 | 333 a 474 | 0 |
  | API de Claude, modelo mayor, razonamiento bajo | 7,1 a 9,9 | 296 a 457 | 0 |
  | API de Claude, modelo mayor, razonamiento bajo y modo rápido | 3,3 a 4,4 | 375 a 429 | 0 |
  | API de Claude, modelo menor, razonamiento medio | 5,9 a 9,3 | 245 a 335 | 1 en una respuesta |
  | API de Claude, modelo menor, razonamiento bajo | 5,5 a 8,7 | 276 a 381 | 1 en una respuesta |

  El modelo pequeño no es el más rápido: razona más antes de escribir (de unos 500 a 1.500
  tokens, frente a 0 a 300). El modo rápido sirve el mismo modelo más deprisa, al doble de
  precio: de 0,06 a 0,08 $ por explicación, frente a 0,03 a 0,04 $.
- **Decisión: redacta el modelo mayor de la API de Claude, con razonamiento bajo y modo
  rápido** (`consulta.MODELO`, `ESFUERZO` y `VELOCIDAD`). Es el mismo modelo que rellenó los seis
  campos del paso 2, así que, con el modelo por defecto, el flujo entero usa un único modelo
  de lenguaje. Si el modo
  rápido llega a su límite de peticiones, la misma petición se repite a velocidad normal. La
  temperatura no se puede fijar en este modelo: la regla de 0,1 solo se cumple con Ollama.
- **El modelo se elige en la página.** Bajo la caja de la pregunta hay un desplegable con los
  modelos de `consulta.MODELOS`: el de la API y el local, que no pide conexión ni cuesta
  nada. El servidor solo acepta un modelo de esa lista (el nombre llega de la página y no se
  usa tal cual), y la página recuerda la elección. Cada respuesta dice quién la ha escrito y
  en cuánto tiempo, o que no ha intervenido ningún modelo si era de cifras.
- **Qué modelos se pueden usar se mira sin gastar.** Del modelo de la API se comprueba que
  están el paquete y la clave; del local, que Ollama responde y lo tiene descargado. El que
  no se puede usar sale desactivado, con el motivo arriba. El modelo local ya no se carga al
  arrancar (son unos 10 GB de memoria): si se elige, la primera pregunta tarda unos 3 s más.
- **Pruebas.** Cinco nuevas en las de la consulta (86): lo que se le pide al modelo de la API,
  con un cliente de mentira, y el paso a velocidad normal. Cuatro más en las del servidor
  (12): redacta el modelo elegido, uno que no está en la lista no se usa, el fallo de la API
  llega con su motivo y la comprobación de disponibilidad no pide nada a ningún modelo. En
  el navegador: la pregunta que había tardado 33,5 s con el modelo local, en 4,1 s con la API;
  y, cambiando el desplegable, otra en 32,4 s con el modelo local.
- **Lo que hay que tener presente.** Con la API, el texto de las cuatro evidencias de cada
  pregunta sale del ordenador hacia el servicio; con el modelo local, no. Y la demostración
  depende entonces de la conexión: por eso el modelo local se queda a un clic.

## Paso 5: citas que abren su evidencia y tabla de cifras (16 dic 2026)

En la demostración se pregunta «de dónde salen las evidencias». Hasta aquí la respuesta
llevaba [n] y, al final, una lista de referencias: había que fiarse. Ahora cada [n] se puede
pulsar.

- **La cita abre el texto que recibió el modelo.** Al pulsar un [n] de la respuesta se abre un
  panel lateral con esa evidencia: título, sección (y páginas, si es un PDF), de dónde sale y
  cuándo se extrajo, su similitud con la pregunta junto al mínimo exigido, el enlace al
  original y el texto entero del padre. Con Escape o «Cerrar» se cierra y el foco vuelve a la
  cita. En pantallas anchas la conversación se aparta para no quedar tapada.
- **Se marca el fragmento por el que se encontró.** El sistema busca con trozos pequeños
  (hijas de 30 palabras) y entrega al modelo el padre entero (hasta 400). La búsqueda ya
  sabía qué hija era la mejor de cada padre, pero tiraba el dato; ahora `recuperar` lo
  guarda (`n_hija`) y `troceado.tramo_de_hija` dice dónde empieza y acaba esa hija dentro del
  texto del padre. La posición se calcula con las mismas ventanas con las que se trocea:
  comprobado con las 35.865 hijas guardadas, en todas el tramo es su texto. Verlo marcado
  enseña la idea de padre e hija mejor que explicarla.
- **Un [n] no siempre es un documento.** En una respuesta con cifras, los números que siguen
  a los de las evidencias son series estadísticas. La página lo distingue con lo que envía
  el servidor: si [n] es una evidencia que se pasó al modelo, abre su ficha; si no, lleva a
  su línea en la lista de fuentes y la resalta un momento.
- **De una evidencia que no se pasó al modelo no se enseña el texto.** Las que quedan por
  debajo del mínimo de similitud aparecen en «Cómo se ha respondido» con su título y su
  similitud, pero sin texto ni ficha: no son evidencia de nada.
- **La tabla de cifras es una tabla.** `evolucion` ya construía la tabla por celdas antes de
  alinearla como texto; ahora, si se le pide, la entrega también así (`tablas`). El texto de
  la respuesta no cambia (es lo que se ve en la terminal y lo que se copiará en la
  plantilla); la página dibuja con las celdas una tabla de verdad: cifras en Old Standard TT,
  que tiene todos los números del mismo ancho, alineadas a la derecha, con filete fino entre
  filas y rojo para las negativas. Si no cabe a lo ancho, se desplaza dentro de su marco.
- **«Cómo se ha respondido» enseña la recuperación.** Además de las etapas, lista los
  documentos que devolvió la búsqueda, del más al menos parecido, con su similitud y lo que
  se hizo con cada uno: citado, pasado al modelo sin que lo cite, o descartado por no llegar
  al mínimo. En una abstención se ve por qué: los cuatro quedan por debajo.
- **Pruebas.** Cuatro nuevas en las del servidor (16): la tabla llega por celdas y su título
  es una línea del texto; una cifra suelta no trae tabla; las tres partes de cada evidencia
  suman el padre entero y el fragmento marcado es, de sus hijas, la más parecida a la
  pregunta según la base vectorial; una evidencia por debajo del mínimo llega sin texto.
  Detectan cinco roturas hechas a propósito (la primera versión de la prueba dejaba pasar
  una: marcar una hija que no era la mejor). En el navegador: tabla del paro, respuesta con
  16 citas, ficha con su fragmento de 30 palabras a la vista, respuesta con citas de los dos
  tipos, abstención con sus cuatro documentos descartados y vista de móvil.
- **Falta:** registro de consultas con lo que se envía al modelo, exportación a Excel de las
  cinco últimas respuestas y versión publicada.

## Paso 5: registro de consultas y exportación a Excel (16 dic 2026)

El enunciado dice que en la demostración se preguntará «de dónde salen las evidencias, qué se
envía al LLM» y que se observarán la recuperación, la latencia y la abstención; y pide
registrar las cinco respuestas con sus referencias, o con la indicación de evidencia
insuficiente, en una plantilla de Excel. Hasta aquí todo eso existía mientras se respondía y
después se perdía.

- **Qué se perdía.** `pedir` devolvía solo el texto del modelo y `redactar` montaba el prompt
  dentro: ni el prompt ni los tokens salían de ahí. Ahora las dos funciones rellenan una
  «traza» (un diccionario que reciben) y `responder` la devuelve en `llamada`: el prompt
  exacto, el texto crudo del modelo (antes de quitarle nada), los segundos de la llamada, los
  tokens de entrada y de salida y si se sirvió en modo rápido. Si no se llama a ningún modelo
  (una cifra, o una abstención porque ningún documento llega al mínimo), `llamada` es `None`.
  De una respuesta que no vale queda el prompt, sin texto crudo.
- **El registro** (`src/registro.py`): `logs/consultas.jsonl`, una línea JSON por pregunta
  respondida, al que solo se añade. Cada línea lleva la fecha, la pregunta, el camino, el
  modelo, la respuesta completa, si es abstención y por qué, los segundos, lo que las reglas
  entendieron, los documentos recuperados (con su similitud, si se pasaron al modelo y si se
  citaron) y la llamada al modelo con su coste. El texto de las evidencias no se repite: va
  entero dentro del prompt. Apuntan la aplicación web y la terminal. Una línea ocupa unos
  14 KB cuando hay llamada al modelo.
- **Por qué un fichero de líneas** y no una base de datos: se escribe con una sola operación
  (dos procesos no se mezclan), se lee con cualquier editor y no hay nada que mantener. Es el
  mismo formato de las respuestas del paso 2. No va a git: lleva texto de los documentos y lo
  que se ha preguntado.
- **El coste** se calcula al apuntar: tokens de entrada y de salida por su precio, y por dos
  si la llamada se sirvió en modo rápido. Si el modo rápido llega a su límite y la llamada se
  repite a velocidad normal, se apunta como normal. De un modelo local no hay coste.
- **Si el registro falla** (disco lleno, carpeta protegida), la respuesta se entrega igual y
  la página lo dice debajo: sin apunte, esa respuesta no saldrá en la hoja de cálculo.
- **La hoja de cálculo** sale del registro, no de la pantalla: si la página se recarga en mitad
  de la demostración no se pierde nada. «Exportar a Excel» (en la cabecera, cuando hay alguna
  respuesta) descarga las cinco últimas; desde la terminal, `python src/registro.py --excel`.
  Tiene dos hojas: «Respuestas» (una fila por pregunta: respuesta, referencias en su columna,
  «Evidencia insuficiente» sí o no, motivo, tipo, modelo y segundos) y «Evidencias» (una fila
  por documento recuperado: similitud, si se pasó al modelo y si se citó). La plantilla
  oficial todavía no está: de esta hoja se copia a ella.
- **Un texto no se escribe nunca como fórmula.** La biblioteca convierte en fórmula cualquier
  texto que empiece por «=», y la pregunta la escribe quien usa la aplicación. Cada celda de
  texto se marca como texto y se le quitan los caracteres de control, que la hoja no admite.
- **Lo que se envió al modelo se ve en la página.** Dentro de «Cómo se ha respondido» hay un
  apartado plegado con el prompt tal como salió (instrucciones, evidencias y pregunta) y los
  tokens que ocupó. Cuando no se llamó a ningún modelo, lo dice.
- **Pruebas.** 12 nuevas del registro y de la hoja (`tests/prueba_registro.py`), 5 más en las
  del servidor (21) y 5 más en las de la consulta (91). Escriben en una carpeta temporal: el
  registro de verdad no se toca. Detectan diez roturas hechas a propósito (reescribir el
  registro en vez de añadir, exportar las cinco primeras, escribir una fórmula, no apuntar,
  guardar el texto ya comprobado en lugar del crudo, olvidar el recargo del modo rápido…).
  En el navegador: una cifra (sin modelo, lo dice), una explicación con el modelo local en
  15,8 s con su prompt de 1.829 tokens a la vista, la descarga (7.826 bytes, tipo de hoja de
  cálculo) y la cabecera en móvil.
- **Límites.** Una tabla de cifras va en su celda como texto alineado con espacios, que en
  Excel no queda en columnas. Las peticiones que no llegan a responderse (pregunta vacía,
  fallo del servicio) no se apuntan. El registro crece sin límite: para empezar de cero se
  borra o se renombra el fichero.

## Paso 1c: discursos en texto plano (16 dic 2026)

El enunciado pide integrar, además de PDF y de hojas de datos, textos en TXT: «discursos,
transcripciones y documentos de política económica». Hasta hoy el corpus no tenía ninguno.

- **Qué entra.** Dos libros de Project Gutenberg, que publica cada obra como texto plano
  UTF-8: el discurso inaugural de Roosevelt del 4 de marzo de 1933 (1.907 palabras) y los
  cuatro mensajes anuales de Hoover al Congreso, de 1929 a 1932 (22.030). Son la Gran
  Depresión contada por los dos presidentes que la gobernaron, y son dominio público: obra
  de un presidente en el ejercicio del cargo.
- **Leer la política de acceso antes de pedir nada.** La web principal de Project Gutenberg
  es para personas: bloquea a quien la recorre con programas y remite a sus espejos. Se
  leyó después de haberle hecho una quincena de peticiones pequeñas (fichas y cabeceras).
  El script descarga del espejo principal, `gutenberg.pglaf.org`, y esa es la URL del
  inventario. Orden correcto: primero las condiciones del sitio, después la primera petición.
- **Cómo viene un texto plano.** La licencia del editor delante y detrás, y el texto entre
  dos líneas de marca. Los párrafos van separados por líneas en blanco y partidos en
  renglones de unas 70 letras. En una recopilación, una línea `***` separa las piezas.
- **El lector** (`leer_txt`, en `src/1_extraer_documentos.py`) hace cuatro cosas: se queda
  con lo que va entre las marcas; junta los renglones de cada bloque en un párrafo; toma
  cada pieza como una sección, con su primer bloque como título («State of the Union
  Address, Herbert Hoover, December 2, 1930»), y descarta el índice que precede a la
  primera; y toma como título de apartado un bloque de una sola línea, toda en mayúsculas y
  sin punto final («THE TARIFF»). Lo demás es lo de siempre: mismos padres de hasta 400
  palabras, mismas hijas, mismos ids. Un texto plano no tiene páginas: se cita por sección.
- **Guardas.** El script para si el fichero no es UTF-8, si no trae exactamente una marca
  de principio y una de final, si una pieza no tiene texto o si lo que debería ser un
  título mide más de 25 palabras (entonces el fichero tiene otra forma y hay que mirarlo).
- **Resultado.** 72 padres y 1.020 hijas nuevos: 6 y 82 de Roosevelt, 66 y 938 de Hoover
  (33, 13, 17 y 3 padres por mensaje; 75 títulos de apartado). Los documentos que no son de
  Wikipedia pasan a 300 padres y 4.156 hijas, y los 228 padres y las 3.136 hijas de antes
  quedan idénticos y los primeros. Contraste por otro camino: las palabras que hay entre
  las marcas de cada fichero son, una a una y en su orden, las de los títulos de discurso
  más las de los padres (1.920 de 1.920 y 22.245 de 22.245).
- **Lo que tiene la fuente.** El cuarto mensaje de Hoover (6 de diciembre de 1932) está
  incompleto en esta edición: 971 palabras frente a las 4.516 a 10.928 de los otros tres,
  sin firma y con el final en mitad de una tabla. Entra como está y queda anotado en el
  inventario. Las tablas son pocas y salen una fila por línea («1930 - 11.4 - 62.0»).
- **La copia con marcas se regenera.** El espejo tiene también copias que no cambian, pero
  la del discurso de Roosevelt no trae la licencia ni las marcas, así que se usa la otra.
  Si Project Gutenberg la regenera, con `--actualizar` cambiarán la huella y los ids de ese
  documento aunque el discurso sea el mismo, como ya pasa con una de las páginas web.
- **Un fallo que no era del lector.** A «¿Qué dijo Roosevelt en su discurso inaugural de
  1933 sobre los bancos?» el sistema se abstenía, y sin el año lo encontraba el primero.
  Cuando la pregunta nombra un año, la búsqueda adelanta los fragmentos que lo mencionan,
  pero solo miraba el texto, y un discurso no dice su fecha en ningún párrafo: la lleva el
  título de su sección. Ahora cuenta también el título de la sección. Medido con las 4.177
  preguntas generadas que llevan año: el fragmento esperado queda entre las 4 evidencias en
  el 84,1 % (antes 84,2 %: una pregunta menos) y los discursos se encuentran al nombrar su
  año. Probar cada fuente nueva con preguntas de verdad, y no solo con las comprobaciones
  del paso que la lee, es lo que lo sacó a la luz.
- **Lo que no se arregla con eso.** «¿Qué pidió Roosevelt en su toma de posesión de 1933?»
  sigue sin traer el discurso: «toma de posesión» y «Inaugural Address» no se parecen lo
  bastante para el modelo de búsqueda, y el discurso no llega a estar entre los candidatos.
- **Pruebas.** `tests/prueba_documentos.py` (6, con textos fabricados; no necesitan datos
  ni red) detecta ocho roturas hechas a propósito en el lector. Dos más en las de la
  consulta (96), con una base de mentira de seis fragmentos, para la regla del año.
- **Pendiente.** Los 72 padres nuevos no tienen los seis campos del paso 2: la consulta no
  los necesita (busca en las hijas y cita el texto original). En los recuentos por origen,
  un texto plano cuenta en el grupo de las páginas web.

## Un banco de 42 preguntas y lo que enseñó (17 dic 2026)

Antes de pasar la batería de control se escribieron 42 preguntas de historia económica sin mirar
si el corpus las cubría (la crisis de los misiles, el corralito, los Pactos de la Moncloa, la
inflación de Turquía…) y se pasaron enteras por el sistema con el modelo local. 32 salieron bien
y 10 no. Las diez se explican por cuatro causas, y cada una se ha tratado por separado.

- **La serie se elegía sin mirar si tenía el dato.** «¿Cuánto subieron los precios en la zona
  euro en 2022?» respondía que no había dato. «Precios» era sinónimo de una sola serie, el índice
  de precios de Estados Unidos, y el parecido entre textos no sabe nada de cobertura. Peor: «en
  España y en Estados Unidos» daba solo la segunda cifra, sin avisar. Ahora la inflación del
  Banco Mundial tiene también esos sinónimos y, entre las series que la pregunta nombra, se
  quedan las que tienen dato en más países de la pregunta; si empatan, decide el vector, como
  antes (`con_mas_dato`, en `src/consulta.py`).
- **Arreglar un sinónimo abre otro hueco.** Con «precios» en las dos series, «los precios de la
  vivienda» se respondía con la inflación general: una cifra correcta para otra pregunta. La
  palabra solo nombra la serie si va sola o con «de consumo»; con otro complemento («de la
  energía», «agrícolas»), la pregunta va a los documentos. Y la inflación de Estados Unidos
  anterior a 1960 sale ahora del índice, como variación respecto al año anterior:
  π = 100 · (X_t / X_{t−1} − 1).
- **«Billion» no es «billón».** Una evidencia decía «HK$6.7 billion» y la respuesta, «6.7
  billones»: mil veces más. La comprobación lo dejaba pasar porque comparaba dígitos, y los
  dígitos coinciden. Al revés, «£1.1 billion» contado como «1,100 millones de libras» es
  correcto y se quitaba. Ahora se comparan cantidades, v = x · 10^e, con e el exponente de la
  palabra de escala (millones 6, *billion* 9, billones 12). Si la fuente escribe esos dígitos con
  una escala, la respuesta tiene que usar la misma; si no, vale la que tenga el mismo valor. Un
  número como «1.100» se lee de las dos maneras posibles (1100 o 1,1), porque depende del idioma.
- **Cómo se ha comprobado que eso detecta y no estorba.** Con las 11.621 respuestas generadas en
  el paso 2, cada una contra su fragmento, la comprobación nueva no rechaza ninguna que la
  antigua aceptara. Y cambiando a propósito la escala de esas respuestas (1.540 casos), la
  antigua no detectaba ninguno y la nueva detecta 1.524. Los 16 que se escapan son textos que
  escriben la misma cifra con las dos escalas o, casi siempre, sin ponerle la palabra al lado.
- **Avisar al modelo solo cuando hace falta.** Si alguna evidencia trae *billion* o *trillion*,
  el prompt añade cómo se traducen. Si no, el prompt es letra por letra el de antes, y lo que se
  midió con él sigue valiendo: de 90 preguntas con respuesta esperada, los arreglos cambian algo
  en 16, y solo esas hubo que repetir con el modelo local. 15 salen como se esperaba y la otra es
  la Revolución rusa, que es cosa de la búsqueda. Los contratos de Hong Kong se cuentan ahora como
  «6.7 mil millones», y ninguna de las 16 pierde una frase en la comprobación.
- **La búsqueda no encuentra algunos nombres propios.** Para el corralito, el fragmento bueno
  queda en el puesto 48 por significado y en el 1 por palabras. `src/comparar_busqueda.py` mide
  si compensa juntar las dos búsquedas. Por palabras se usa BM25; para juntarlas, RRF, que suma
  puestos y no puntuaciones: 1/(60 + puesto por significado) + w/(60 + puesto por palabras).

  | Manera | Recall@4 | español | inglés | a mano: aciertos | precisión |
  |---|---|---|---|---|---|
  | significado (la que había) | 81,9 % | 82,5 % | 80,7 % | 47 de 50 | 74,0 % |
  | solo palabras | 72,4 % | 96,2 % | 28,1 % | 44 de 50 | 68,5 % |
  | RRF, w = 1 | 76,7 % | 93,3 % | 45,7 % | 48 de 50 | 75,5 % |
  | RRF, w = 0,25 | 81,3 % | 88,1 % | 68,7 % | 46 de 50 | 73,5 % |
  | 3 por significado + 1 por palabras | 89,3 % | 94,3 % | 80,0 % | 48 de 50 | 73,0 % |
  | 5 por significado | 84,2 % | 84,9 % | 82,9 % | 47 de 50 | 71,6 % |
  | 4 por significado + 1 por palabras | 90,9 % | 95,2 % | 82,9 % | 48 de 50 | 71,6 % |

- **Cómo leer esa tabla.** Las preguntas generadas las escribió un modelo leyendo el fragmento,
  con sus mismas palabras: favorecen a la búsqueda por palabras. Por eso se añadieron 50 escritas
  a mano, con los documentos que deberían aparecer apuntados mirando solo los títulos del corpus.
  Las sumas hunden el inglés, porque una pregunta en español no comparte palabras con un texto en
  inglés. Con la regla escrita antes de medir (no bajar ni el inglés ni las escritas a mano)
  ninguna manera sustituye a la de ahora. Las dos filas de cinco evidencias se añadieron después
  de ver los resultados, porque la reserva perdía por quitar la cuarta evidencia buena, y así hay
  que leerlas. Probada la quinta evidencia con las cinco preguntas del banco que falla la
  búsqueda: el corralito y la libra de 1992 pasan a responderse bien, Corea gana un documento, y
  la Revolución rusa y la caída del Muro siguen igual. El cambio se cuenta en la sección
  siguiente.
- **El mismo banco con la API de Claude** (2,18 $; 3,4 segundos de mediana por respuesta
  redactada, 5,7 como máximo). Con los mismos documentos, tres de las respuestas malas salen
  bien: no invierte causa y efecto en la hiperinflación de Zimbabue, avisa de que el 34 % de
  Turquía no lleva año y dice que las cifras argentinas no son la tasa anual. Eran fallos del
  modelo local. En cambio, el corralito, la libra de 1992 y la Revolución rusa acaban en
  abstención con los dos, y Corea se responde con los dos a partir de un único fragmento: el
  texto bueno no les llega, y eso es la búsqueda.
- **Un fallo nuevo, visto con la API** (se arregla más abajo, en «Qué se quita y qué no»). En 11 de 31 respuestas el sistema quita
  alguna frase (12 en total), y ninguna es una cifra inventada. Nueve hablan de las propias
  evidencias («ninguna de las evidencias da un coste global»), dos llevan la cita al principio
  («Según [4], los gobiernos…») y la comprobación solo la busca al final, y una cita una
  evidencia equivocada. Quitar advertencias empeora la respuesta: en la de Corea se quitó «esa
  fecha no encaja, conviene tomarla con cautela» y la fecha se quedó.
- **Pruebas.** Diez nuevas en `tests/prueba_consulta.py` (106) que detectan nueve roturas hechas
  a propósito. Una se escapó la primera vez: los casos de intervalos no dependían de heredar la
  escala de la segunda cifra, y hubo que escribir uno que sí. Las preguntas usadas para ajustar
  (8 de camino y las 42 del banco) pasan a `evaluation/preguntas_repaso.csv`: ya no sirven como
  medida independiente, y la batería de control sigue sin pasarse.

## Una quinta evidencia, buscada por palabras (17 dic 2026)

Al modelo le llegaban los cuatro padres más parecidos por significado. Ahora le llega uno más: el
mejor por palabras (BM25) que no esté ya entre ellos.

- **Por qué sumar y no mezclar.** Las dos búsquedas fallan en sitios distintos: los vectores no
  entienden «corralito» y las palabras no cruzan de idioma. Al mezclar las dos listas (RRF), una
  evidencia buena puede salir por la mala de la otra, y los textos en inglés se hundían. Sumar una
  quinta no quita nada de lo que había. Cuesta unas 300 palabras más de prompt.
- **El mínimo de similitud lo sigue poniendo el significado.** La primera idea fue pedirle a la
  quinta el mismo 0,55 que a las demás. Medido, no servía: los fragmentos del corralito y de la
  libra de 1992 tienen 0,53, justo los que había que encontrar, y el acierto bajaba del 90,9 % al
  89,1 %. La regla es otra: si alguna de las cuatro llega a 0,55, hay de qué hablar y la quinta
  entra con la similitud que tenga; si no llega ninguna, no se busca y el sistema se abstiene
  igual que antes.
- **Dónde va.** Detrás de las que valen y delante de las descartadas, para que las que recibe el
  modelo se numeren seguidas; las series estadísticas siguen detrás. Cada evidencia lleva ahora
  apuntado si vale (`valida`) y cómo se encontró (`por_palabras`): antes, la página, el registro
  y la terminal lo deducían de la similitud, cada uno por su cuenta, y con esta se equivocarían.
- **Qué se enseña.** La página dice «otra más, encontrada por sus palabras», y el Excel tiene una
  columna nueva, «Encontrada por». Al probarlo se vio un fallo: la ficha marcaba el fragmento más
  parecido por significado, que en el corralito hablaba de una huelga. En esta evidencia se marca
  el fragmento con las palabras de la pregunta que más pesan (la suma de sus idf).
- **Lo implementado es lo medido.** Con 1.500 preguntas generadas al azar, `consulta.recuperar`
  trae el fragmento esperado en el 90,9 % (82,2 % solo con las cuatro), y elige las mismas cinco
  que la medida en 1.485; en las otras 15 difieren porque Chroma busca de forma aproximada. El
  índice se construye al arrancar en poco más de un segundo y cada búsqueda tarda unos 50 ms más.
- **Las 90 preguntas con respuesta esperada, repetidas con el modelo local.** Se abstiene en las 29
  que no tienen respuesta y responde 58 de las 61 que sí (antes, 57). El corralito y la libra de
  1992 pasan a responderse; la Revolución rusa y la caída del Muro siguen en abstención; y una
  empeora: «¿Cuánto dinero recibió España del Plan Marshall?». Antes decía que España quedó fuera
  del plan y ahora solo se abstiene, aunque ese texto sigue entre sus evidencias. La quinta se
  cita en 24 de las 53 respuestas redactadas.
- **Con la API de Claude, siete de esas preguntas** (0,42 $): se responden el corralito, la libra de
  1992, Corea, Vietnam y el dólar, el Plan Marshall en España y la caída del Muro, esta última
  avisando de que las evidencias casi no hablan de economía. La Revolución rusa acaba en
  abstención: ninguna de las dos búsquedas encuentra el texto bueno.
- **Pruebas.** Siete nuevas en `tests/prueba_consulta.py` (113), con una base de mentira para las
  reglas y los dos casos reales, el corralito y la libra. Nueve roturas hechas a propósito,
  detectadas las nueve.

## Qué se quita y qué no (17 dic 2026)

La comprobación de citas quitaba también cosas buenas. El principio no cambia: en la respuesta no
entra nada que no salga de nuestra base. Lo que cambia es cómo se reconoce lo que sí sale de ella.

- **Por qué hace falta la cita.** El modelo escribe con lo que lee en las evidencias y con lo que
  recuerda de su entrenamiento, y en el texto las dos cosas se ven igual. La cita es lo único que
  permite distinguirlas, y por eso un hecho sin cita no se entrega aunque sea verdad.
- **Los cálculos no pasan por ahí.** Variaciones, acumulados, máximos y diferencias los hace el
  programa con las series y van en su bloque, con la fórmula y la referencia. La comprobación solo
  mira el texto del modelo. El único cálculo que ha quitado es uno que el modelo hizo por su
  cuenta («en 1946», sumando siete años a 1939).
- **Una advertencia no es un hecho.** «Ninguna de las evidencias da un coste total» habla de las
  fuentes, no de la historia, así que no necesita cita. Se queda si niega algo de las evidencias
  o pide cautela con lo que se acaba de citar. Para que no sirva de disfraz, lo que afirme no
  puede traer cifras ajenas, nombres propios sin citar ni más de tres palabras nuevas.
- **La cita puede ir delante.** «Según [4], los gobiernos…» vale para su frase y solo para ella. Y
  «subieron otros impuestos [3]:» vale para los puntos de la lista que presenta, siempre que las
  cifras de cada punto estén en esa evidencia. Este segundo caso salió al probar el arreglo con
  una pregunta de verdad: se habían quitado cuatro subidas de impuestos que sí estaban en la base.
- **Medido sin volver a llamar al modelo.** Como el registro guarda lo que el modelo escribió antes
  de comprobarlo, la regla nueva se puede pasar por las respuestas ya pagadas. En 106 respuestas
  se quitaban 22 frases y ahora 6. Al revés, con 11.621 hechos de la base escritos sin cita, ninguno
  pasa por advertencia.
- **Lo que sigue quitándose:** dos frases que citan la evidencia equivocada, el cálculo de 1946, una
  paráfrasis («dicho de forma sencilla…») y dos advertencias escritas de una forma que la regla no
  reconoce. No se ha ampliado para ellas: cada excepción más es otra puerta abierta.
- **Por qué el mínimo de similitud es 0,55.** Depende del modelo de embeddings: 0,55 en uno y 0,55 en
  otro no son lo mismo. Con el de este proyecto:

  | Mínimo | Generadas que se perderían | Con respuesta, escritas a mano | Sin respuesta que para |
  |---|---|---|---|
  | 0,45 | 0,1 % | 0 de 56 | 4 de 29 |
  | 0,50 | 0,2 % | 0 de 56 | 7 de 29 |
  | 0,55 | 1,1 % | 0 de 56 | 10 de 29 |
  | 0,60 | 3,1 % | 0 de 56 | 15 de 29 |
  | 0,65 | 8,5 % | 4 de 56 | 20 de 29 |

  Una receta de tortilla tiene 0,451 y la capital de Australia, 0,525: con 0,45 pasarían. Subir a
  0,60 pararía cinco preguntas más, a cambio de perder casi el triple de las que sí tienen respuesta, y
  esas cinco ya las para el modelo. Los dos grupos se solapan (hay preguntas sin respuesta en 0,75
  y con respuesta en 0,63), así que ningún mínimo los separa: por eso la abstención tiene dos capas.
- **Pruebas.** Siete nuevas en `tests/prueba_consulta.py` (120). De quince roturas hechas a propósito
  se escaparon tres: una era una condición que sobraba, y se quitó; para las otras dos se
  endurecieron los casos. Las cuatro de la lista de impuestos se detectaron a la primera.

## El corpus crece a 3.773 padres: qué hay que volver a medir (17 dic 2026)

Con los 48 artículos de la novena tanda (los misiles de Cuba, Suez, el apartheid, el corralito, Corea
del Sur…) la base pasa a 3.773 padres y 45.814 hijas. Añadir textos no solo añade respuestas: también
mueve las medidas y cambia qué preguntas tienen que acabar en abstención.

- **La búsqueda baja un poco, y es lo esperable.** Las 11.621 preguntas generadas son las mismas y ahora
  hay más padres entre los que elegir: cuatro por significado y una por palabras dan un Recall del
  90,2 % (antes, 90,9 %); solo las cuatro, 80,6 % (antes, 81,9 %). El orden entre las ocho maneras de
  buscar no cambia, así que la decisión tampoco.
- **El mínimo de 0,55 sigue valiendo.** Pierde el 1,0 % de las generadas y ninguna de las 58 escritas a
  mano con respuesta. Con 0,60 se perderían casi el triple; con 0,65, el 8,1 % y cuatro de las 58.
- **Cuatro preguntas cambian de etiqueta.** Los misiles de Cuba, Suez, las sanciones del apartheid y la
  burbuja de los tulipanes debían acabar en abstención y ahora tienen respuesta. La de los
  tulipanes no se buscaba: la contesta, en una línea, el artículo «Burbuja económica».
- **Tener un artículo no es tener la respuesta.** «¿Qué consecuencias económicas tuvo la partición de la
  India?» y la misma pregunta sobre los misiles de Cuba encuentran ya su artículo y siguen en
  abstención. Leídos los dos, es lo correcto: cuentan la política, no la economía.
- **Las 25 preguntas sin respuesta acaban todas en abstención** con el modelo local: 9 las para el
  mínimo de similitud y 16 el modelo.

## Cálculos en las explicaciones sobre una crisis (17 dic 2026)

«¿Qué diferencias existen entre las crisis de 1929 y 2008?» se contestaba bien y sin una sola cifra,
teniendo las series delante. Ahora la explicación de una crisis lleva debajo lo que midieron.

- **En un bloque aparte.** La alternativa era dar los cálculos al modelo como una evidencia más, para
  que los escribiera dentro del texto. Se descartó: las cifras de las series no pasan por el modelo, y
  esa regla es la que permite decir que ninguna está inventada.
- **Todas las crisis se miden igual**, para que se puedan comparar. Con X_t el valor de un año y p el de
  PIB más alto entre el del inicio de la crisis y el anterior:

  | Medida | Cuenta |
  |---|---|
  | Caída del PIB | mín_k 100 · (X_{p+k} / X_p − 1), con k = 1…5 |
  | Recuperación | el primer año posterior al peor en que X_t ≥ X_p |
  | Subida del paro | máx_k U_{q+k} − U_q, con q el año de paro más bajo de esos dos |
  | Precios | variación entre p y el peor año (si el PIB no cayó, el quinto) |

- **Con la misma vara.** Si la pregunta nombra dos crisis, se usa la serie que cubre las dos. Para
  España en 1929 y 2008 es la de Maddison; para 2008 sola, la del Banco Mundial. El paro no lo
  permite: ninguna serie llega de 1929 a 2008, y cada dato cita la suya.
- **Siete crisis**: 1929, las del petróleo de 1973 y 1979, la deuda latinoamericana, 2008, el euro y la
  pandemia. La asiática de 1997 no está: no hay series de Tailandia, Indonesia ni Corea del Sur, y
  el agregado de su región incluye China y Japón.
- **Lo que no dicen.** Miden lo que pasó después, no qué parte se debe a la crisis. España no vuelve al
  nivel de 1929 hasta 1954, y en medio hay una guerra civil. La respuesta lo avisa.
- **Dos fallos que solo se vieron en la página.** El modelo acababa diciendo que «las evidencias no
  ofrecen cifras comparables» justo encima de ellas: ahora sabe que van aparte, aunque no cuáles son.
  Y la segunda crisis salía apelotonada en un párrafo. Lo mismo pasaba ya con la segunda tabla de
  cualquier pregunta con dos series, como el PIB per cápita, y nadie lo había visto: las pruebas
  miraban el texto, no cómo se pinta.
- **El navegador guardaba la página antigua.** Tras corregirla se seguía viendo la de antes. El
  servidor le pide ahora que pregunte si ha cambiado.
- **Pruebas.** Doce nuevas en `tests/prueba_consulta.py` (132). Las cuentas se repiten con otro código
  leyendo el fichero, sin números escritos a mano, porque las fuentes revisan sus datos. Catorce
  roturas hechas a propósito: al principio se escapó una, la del año de partida del paro.

## Preguntas cortas con un nombre propio (17 dic 2026)

«¿Qué fue el corralito argentino?» se contestaba y «¿Qué fue el corralito?» acababa en abstención, con
un artículo entero dedicado a él. La causa: el modelo de embeddings no conoce la palabra y la pregunta
no trae ninguna otra. Su mejor padre se quedaba en 0,51, era del Muro de Berlín, y la búsqueda por
palabras solo se hacía si alguno pasaba el mínimo de 0,55.

- **La regla nueva.** Si ningún padre llega al mínimo, valen los que hablan del nombre por el que se
  pregunta, hasta cuatro. Con C las palabras con contenido de la pregunta, n_t los padres que tienen la
  palabra t, N el total y r la más rara de C, un padre d vale si

      C ⊆ d,   n_r / N ≤ 0,01   y   f(r, d) ≥ 2

  Tiene todas las palabras; la más rara lo es de verdad; y la dice al menos dos veces.
- **Por qué no bajar el mínimo.** El corralito pide 0,51 y Soros 0,47, y con 0,45 solo se paran 3 de las
  25 preguntas sin respuesta en vez de 9.
- **Por qué «dos veces».** Pidiendo solo que la palabra aparezca, «¿Qué es el fútbol?» abría la puerta
  por un artículo sobre la peseta que lo menciona de pasada.
- **Las otras preguntas no cambian.** De las 90 de desarrollo con respuesta o abstención conocida, la
  regla no abre ninguna: las 9 que paraba el mínimo siguen paradas.
- **Comprobada con 42 preguntas que no se usaron para ajustarla**, 19 de economía y 23 ajenas. Abre
  cinco, todas de economía: la PAC, Menem, los chaebol, Fannie Mae y Northern Rock. El modelo local
  contesta las tres primeras y se abstiene en las otras dos.
- **Abrir la puerta no es contestar.** «¿Qué es una mesa?» también pasa, por las mesas de negociación de
  la reunificación alemana, y el modelo se abstiene. La segunda capa sigue haciendo falta.
- **Lo que no arregla.** Un nombre que los textos solo mencionan una vez por padre (Janet Yellen) sigue en
  abstención. El 1 % es un corte, y «agua» se queda fuera por un solo padre: 38, con el límite en 37.
- **La respuesta vale lo que vale el texto.** De la troika, el modelo local dice que la forman el BCE, el
  FMI y «un fondo patrocinado por un gobierno europeo». Es lo que pone el fragmento que recibió, y otro
  del mismo artículo, que no llegó, dice lo correcto: la Comisión Europea.
- **Pruebas.** Dos nuevas en `tests/prueba_consulta.py` (134) y ocho roturas hechas a propósito. Se
  escaparon dos al principio, y por eso ahora se comprueba también que las palabras estén en el mismo
  padre y que un documento no salga dos veces.

## Paso 6: quince preguntas sin ver los documentos y la primera pasada (17 dic 2026)

La batería de control tiene 48 preguntas: 8 del enunciado, 25 escritas para cubrir temas y tipos, y 15
«a ciegas». Esta primera pasada no usa ningún modelo de lenguaje: mide qué camino elige el sistema, qué
documentos encuentra y si las cifras son las del fichero.

- **De dónde salen las 15.** Quien conoce los documentos tiende a preguntar lo que sabe que está. Así
  que las escribió un modelo local (`gemma4:12b`) al que solo se le dijo el tema, «economía mundial de
  1900 a hoy»: 60 preguntas en tres clases (explicar, dar una cifra y las dos cosas). Un sorteo con
  semilla fija eligió 7, 5 y 3, sin quitar ni retocar ninguna. No las ha escrito una persona, y ese
  mismo modelo es uno de los dos que redactan: conviene recordarlo al leer los resultados.
- **La respuesta esperada se fijó antes de ejecutar nada**, leyendo los textos y el fichero de
  observaciones con código aparte. Cinco de las 15 no tienen respuesta en la base (la OIT, la Revolución
  Industrial, la población de los países en desarrollo, la deuda externa de México y el turismo español
  de los ochenta).
- **El resultado:**

  | Grupo | Sin ninguna pega | Camino correcto | Documento esperado | Recall |
  |---|---|---|---|---|
  | Enunciado | 6 de 8 | 8 de 8 | 4 de 4 | 0,65 |
  | Cobertura | 24 de 25 | 18 de 19 | 10 de 11 | 0,82 |
  | A ciegas | 9 de 15 | 8 de 10 | 5 de 7 | 0,48 |

  Las 190 cifras leídas de las series coinciden con el fichero. Las 18 explicaciones llegan al modelo.
- **Lo que enseña la diferencia.** Con preguntas propias, el sistema parecía casi perfecto: 24 de 25. Con
  las ajenas baja a 9 de 15. La segunda cifra se acerca más a lo que pasará en la demostración.
- **Fallos del sistema, con su causa:**
  - «Producto Interior Bruto por habitante en Brasil» da el PIB total. El catálogo conoce «PIB por
    habitante», pero no con el nombre entero. Es el peor: una cifra correcta que no es la que se pide.
  - «¿Qué porcentaje del PIB representaba el turismo?» enseña el PIB de España. Ver «PIB» en la pregunta
    no significa que se pregunte por el PIB.
  - «¿Qué causó la crisis del petróleo de 1979 y cuánto subió el barril?» da solo la cifra. La regla
    reconoce «causas» y «por qué», pero no «qué causó».
  - El patrón oro trae cuatro fragmentos de «Edad de oro del capitalismo» y ninguno de su artículo.
  - Las causas de 2008 y el sur de Europa traen cuatro fragmentos del mismo informe, todos de España.
- **Límites ya conocidos.** Si una pregunta pide dos magnitudes, solo se contesta una: la inflación de los
  setenta sale sin el precio del crudo, y el PIB de la pandemia, sin su tasa de crecimiento.
- **Dos pegas son de la etiqueta, no del sistema.** Argentina y Tailandia están como explicaciones porque
  su cifra vive en los textos; el sistema entiende que piden las dos cosas, y es verdad. No se cambia la
  etiqueta después de ver el resultado: se cuenta así.
- **Nada se ha corregido todavía.** Esta pasada queda guardada en `evaluation/evaluacion_sin_modelo.csv`
  para poder comparar el antes y el después.

## Paso 6: las 48 preguntas con los dos modelos (17 dic 2026)

`python src/6_evaluar.py --pasada primera` pasa la batería por el sistema entero, con la API de Claude y con
`gemma4:12b`. Cada respuesta se guarda al llegar, y si se corta sigue donde iba. Un modelo redacta 30 de las
48; las otras 18 son cifras, o no encuentran texto que pasarle.

| | API de Claude | `gemma4:12b` |
|---|---|---|
| Responde cuando la base tiene la respuesta | 36 de 37 | 34 de 37 |
| Se abstiene cuando no la tiene | **3 de 8** | 6 de 8 |
| Cita algún documento esperado | 19 de 22 | 18 de 22 |
| Frases quitadas por no poder comprobarse | 7 | 1 |
| Espera, mediana y máximo | 3,2 s y 7,0 s | 19,5 s y 33,0 s |
| Coste de las 48 | 2,02 $ | 0 $ |

- **La abstención es el punto débil del modelo de la API.** Cuando falta la respuesta lo dice, pero con sus
  palabras, y sigue con datos cercanos bien citados: del paro de Dinamarca en 2015 pasa al de 2021. No
  inventa, pero el enunciado pide una frase exacta como requisito prioritario, y solo la da en 3 de 8.
- **Responder no es acertar.** El 36 de 37 cuenta como respondidas tres explicaciones (Hoover, el patrón oro y
  las causas de 2008) que empiezan diciendo que las evidencias no explican lo que se pregunta. El
  programa mide si hay texto con citas; si ese texto contesta, lo tiene que leer una persona.
- **Casi todo lo que sale mal viene de la búsqueda, no de quien redacta.** En esas tres preguntas los dos
  modelos recibieron los mismos fragmentos y ninguno pudo contestar. Que el documento esperado aparezca
  tampoco basta: de los mensajes de Hoover llegaron tres fragmentos y ninguno era el del arancel. Por
  eso medir la búsqueda por documento la deja mejor de lo que es.
- **Las respuestas mixtas se contradicen.** Los dos modelos acaban diciendo que no tienen el PIB de Rusia de
  1998, justo encima de la línea que lo da (−5,30 %). No ven las cifras, y el aviso que reciben no basta.
- **Quitar una frase puede dejar coja la siguiente.** «Según ese texto, los Aliados…» se queda sin saber de qué
  texto habla, porque la frase que lo decía llevaba un dato sin cita.
- **La premisa falsa la resuelven los dos.** A «¿por qué abandonó Alemania el euro?» uno contesta que sigue
  entre los países de la eurozona, con su cita, y el otro se abstiene.
- **Es una sola pasada.** Otra podría cambiar alguna frase, sobre todo con la API, donde no se fija la
  temperatura. Nada se ha corregido todavía: esto es el «antes».

## Paso 6: los arreglos y la segunda pasada (17 dic 2026)

Con los fallos de la primera pasada a la vista se corrigió el sistema, y las 48 preguntas se pasaron otra vez
por los dos modelos (`--pasada segunda`). Cada arreglo se probó antes con preguntas del desarrollo.

| | API de Claude, antes → después | `gemma4:12b`, antes → después |
|---|---|---|
| Responde cuando la base tiene la respuesta | 36 → 34 de 37 | 34 → 36 de 37 |
| Se abstiene cuando no la tiene | 3 → **7 de 8** | 6 → 7 de 8 |
| Cita algún documento esperado | 19 → 19 de 22 | 18 → 21 de 22 |
| Frases quitadas por no poder comprobarse | 7 → 0 | 1 → 0 |
| Espera mediana | 3,2 → 3,1 s | 19,5 → 17,9 s |
| Coste de las 48 | 2,02 → 2,15 $ | 0 $ |

Sin modelo, las preguntas sin ningún fallo pasan de 39 a 45 de 48, los 22 documentos esperados llegan al modelo
(al menos uno por pregunta) y las 200 cifras leídas coinciden con su fichero.

- **Solo la frase exacta.** Se decidió que, si falta la respuesta, el sistema dé la frase del enunciado y nada
  más. Lo pide el prompt y lo asegura el código: si la respuesta se abre con «las evidencias no…», se
  sustituye por la frase. Negar lo que la pregunta da por hecho («no recogen que Alemania abandonara el
  euro») no es abstenerse y se queda.
- **Tiene un precio.** La API deja sin contestar la descolonización y la deuda argentina: tenía parte de la
  respuesta, pero empezó por lo que faltaba. Antes las daba a medias. Se prefiere callar de más.
- **Más sitio para las evidencias y un tope por documento.** Pasan de 4 a 5 por significado, más la de
  palabras, y como mucho 3 del mismo documento. Con la regla escrita antes de medir, el Recall sube del
  90,2 % al 91,1 % y se encuentran 77 de los 101 documentos esperados, en vez de 71. El patrón oro y las causas
  de 2008, que nadie podía contestar, ya se responden.
- **El tope solo cuesta Recall** (91,5 % sin él). Las preguntas generadas salen de un único padre y no ven la
  ventaja de variar; las escritas a mano, que piden varios documentos, sí. Una sola medida habría engañado.
- **«Producto Interior Bruto por habitante» es «PIB per cápita».** Los nombres se comparan después de pasarlos a
  una misma forma, en vez de añadir sinónimos uno a uno. Y en «qué porcentaje del PIB», el PIB es la base
  del porcentaje, no lo que se pregunta.
- **Dos magnitudes, dos tablas.** «El petróleo y la inflación de los años setenta» da ya las dos series.
- **El modelo sabe qué cifras van debajo.** Sin verlas, para no copiarlas. Si aun así dice que faltan, el código
  quita esa frase. También quita la que remite a otra quitada («Según ese texto, …»).
- **Una rotura «detectada» puede no serlo.** Al probar las pruebas con 16 fallos a propósito, dos salían
  detectados solo porque ya fallaba otra prueba. Repetido con todas en verde, uno destapó una regla que no
  cambiaba nada: se quitó.
- **Esta batería ya no es a ciegas.** Se ha usado para arreglar, así que el «después» es optimista. La
  medida limpia es la primera pasada; otra exigiría preguntas nuevas.
- Sigue sin salir el pasaje del arancel de Hoover, y la Revolución Industrial se contesta en parte con otros
  artículos. Si cada respuesta es exacta y completa está por puntuar a mano.

## Paso 6: una página para puntuar a ciegas (17 dic 2026)

El programa sabe si una respuesta cita o se abstiene, no si es verdad. Eso se puntúa a mano, de 0 a 2, con los
cuatro criterios del enunciado: exactitud, fidelidad, relevancia y completitud. `python src/auditoria.py` abre
la página y `--resultado` hace las cuentas.

- **Doce preguntas, dos respuestas cada una.** Cuatro de cada grupo, al azar con semilla, entre las que los dos
  modelos contestan con texto. Así se comparan respuestas a lo mismo, pregunta por pregunta.
- **A ciegas.** Son «A» y «B» en un orden al azar, y la página no recibe el nombre del modelo. No es perfecto:
  uno de los dos escribe casi el doble.
- **Lo que no dirán las notas.** Solo cuentan las respuestas que se dan. Cuántas veces se responde o se calla
  un modelo ya está medido aparte, y hay que leer las dos cosas juntas.
- **El texto citado se abre debajo del párrafo que lo cita.** En la primera versión estaba al final de la página:
  comprobar una cita obligaba a perder el sitio, y la fidelidad es justo lo que más se comprueba.
- **Cada nota lleva la huella de su respuesta.** Si se repite la pasada y el texto cambia, las notas viejas no se
  mezclan con respuestas nuevas: el programa para y lo dice.

## Cierre: métricas, documentación y muestra web (17 dic 2026)

- **Las tablas mandan y MLflow las enseña.** `python src/metricas.py` rehace la base entera a partir de
  `evaluation/`: 16 tamaños de hija, 18 maneras de buscar y las dos pasadas. Si las métricas se escribieran en
  dos sitios, tarde o temprano dirían cosas distintas.
- **Cada cosa en su documento.** El README dice qué hace y cómo se arranca; `docs/arquitectura.md`, cómo está
  hecho, por qué y qué no sabe hacer; esta bitácora, lo aprendido. Antes el README lo llevaba todo.
- **El inventario de fuentes lo escribe un programa** con los registros de descarga: 243 documentos y 22 series
  con su dirección, licencia y fecha. Hacerlo al final fue fácil porque se guardaron desde el primer día.
- **La web publicada es una muestra.** El sistema necesita la base vectorial y los embeddings, así que no cabe en un
  servidor de páginas. Si la página no encuentra el servidor local, ofrece 14 preguntas ya respondidas.
- **Repetir sin pagar.** La muestra vuelve a pasar cada pregunta por el sistema con el texto que el modelo
  devolvió en la segunda pasada, y para si la respuesta no sale idéntica. Guardar la respuesta en bruto, además de
  la final, es lo que lo permite.
- **Publicar no es lo mismo que usar en clase.** En la muestra solo va el texto de los documentos con licencia
  libre. Del informe del Banco de España quedan el título y el enlace.

## Las notas de 12 preguntas (17 dic 2026)

Las 24 respuestas de la muestra se puntuaron de 0 a 2. Al final no las puntuó una persona, sino un modelo de
lenguaje que solo recibió la pregunta, las respuestas A y B y los textos citados.

| Media | Exactitud | Fidelidad | Relevancia | Completitud |
|---|---|---|---|---|
| API de Claude | 1,58 | 2,00 | 2,00 | 1,67 |
| `gemma4:12b` | 1,50 | 1,50 | 1,83 | 1,17 |

- **Ser fiel no es ser exacto.** Las cinco respuestas de la API con un error lo copian de su fuente: «31.1 a 94.6
  millones de dólares» son miles de millones, y el artículo lo dice así. El sistema comprueba la cita, no la
  fuente.
- **Las medidas automáticas no veían la diferencia entre los modelos.** En ellas `gemma4:12b` sale igual o mejor:
  responde más y cita más veces lo esperado. Al leer las respuestas, queda por detrás en fidelidad y en
  completitud.
- **Decir quién puntúa.** Las notas van en un fichero aparte, `auditoria_segunda_por_modelo.csv`. No se corrigieron
  después de saber de qué modelo era cada respuesta.
- **Doce preguntas son pocas** y quien puntúa es otro modelo, que puede preferir lo que se le parece. Una
  persona puede repetirlo con la misma página.

## Un solo modelo en la aplicación (17 dic 2026)

El enunciado pide «un único modelo de lenguaje (LLM) en todo el flujo». En cada respuesta redactaba uno, pero la
página dejaba elegir entre dos. Se quita el desplegable: redacta siempre el que nombra `.env`, y el servidor ya no
acepta que la página pida otro. `gemma4:12b` se queda en la evaluación, como término de comparación.

- **Releer el enunciado al final.** El desplegable era cómodo para probar, pero contradecía un requisito escrito.
- **La diapositiva enseña las dos fases.** Contaba casi solo cómo se responde; ahora dedica media lámina al indexado y media a la respuesta.

## El tipo de pregunta no es el camino (17 dic 2026)

«¿Cuántos años tiene Freddie Mercury?» salía como cualitativa, aunque pide un número. Lo que se enseñaba era el camino:
como no hay ninguna serie con ese dato, se busca en los documentos. Ahora son dos cosas: `pide`, lo que pide la pregunta
y se enseña en la página y en el Excel, y `tipo`, dónde se busca. De las 238 preguntas del proyecto, 20 cambian de
tipo. Ninguna cambia de camino, así que las respuestas y las medidas son las mismas.
