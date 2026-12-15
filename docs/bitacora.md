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
