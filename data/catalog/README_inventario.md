# Inventario de fuentes del corpus de texto

Versión 6 (17 dic 2026: la versión 5 y 11 artículos sobre sucesos sin documento propio): **335 documentos** sobre **25 temas** de la
economía mundial de 1900 a hoy. Es la entrada del paso 1a (extracción): el script lee `documentos.csv` y
descarga cada fuente. También sirve para el entregable «Inventario de fuentes».

## Ficheros

- `temas.csv`: los 25 temas o épocas (T01–T25).
- `documentos.csv`: una fila por documento, con su URL, licencia y temas.

Ambos siguen las reglas de CSV del proyecto: UTF-8 con BOM, coma, una cabecera.

## Temas

| | Tema | | Tema |
|---|---|---|---|
| T01 | Patrón oro y Primera Guerra Mundial | T14 | Japón y crisis asiática |
| T02 | Entreguerras: reparaciones e hiperinflación | T15 | Globalización y OMC |
| T03 | Gran Depresión | T16 | Crisis financiera global |
| T04 | Economía de la Segunda Guerra Mundial | T17 | Crisis del euro |
| T05 | Bretton Woods y reconstrucción | T18 | Pandemia de COVID-19 |
| T06 | Edad de oro del capitalismo | T19 | Inflación de 2021-2023 |
| T07 | Fin de Bretton Woods | T20 | Economía española |
| T08 | Crisis del petróleo y estanflación | T21 | Economías planificadas y bloque soviético |
| T09 | Giro liberal y desregulación | T22 | Desarrollo y Sur global |
| T10 | Crisis de la deuda latinoamericana | T23 | Crisis de los mercados emergentes |
| T11 | Reforma y apertura de China | T24 | Economía mundial reciente (2016–2026) |
| T12 | Transición poscomunista | T25 | Pensamiento económico del siglo XX |
| T13 | Integración europea y euro | | |

## temas.csv

| Columna | Contenido |
|---|---|
| tema_id | `T01` … `T25` |
| nombre_es, nombre_en | Nombre del tema en español e inglés |
| anio_inicio, anio_fin | Periodo aproximado que cubre |
| descripcion_es | Qué incluye |

## documentos.csv

| Columna | Contenido |
|---|---|
| documento_id | Clave estable. Wikipedia: `wiki_<idioma>_<pageid>` |
| titulo, autor, anio | Identificación. En Wikipedia, `anio` es el año de la revisión comprobada |
| tipo | `wikipedia`, `html`, `pdf`, `txt` (fichero de texto plano) o `repositorio` (página de un repositorio que enlaza el PDF) |
| idioma | `es` o `en` (el modelo de embeddings es multilingüe) |
| url | Enlace comprobado el 7 dic 2026 (los 32 artículos de la versión 4, el 15 dic 2026; los 2 textos planos de la versión 5, el 16 dic 2026; los 11 artículos de la versión 6, el 17 dic 2026) |
| licencia | Condiciones de reutilización (ver criterio abajo) |
| temas | Claves de `temas.csv` separadas por `\|` |
| prioridad | 1 = núcleo, procesar primero; 2 = ampliación; 3 = opcional |
| pageid, revid_verificado | Solo Wikipedia: identificador del artículo y revisión que existía al comprobarlo. Al descargar se guarda la revisión real del momento |
| notas | Tamaño, capítulos a seleccionar, avisos de descarga (opcional) |

Cuando el mismo tema tiene artículo en español y en inglés, el español suele llevar
prioridad 1 y el inglés 2 o 3: el inglés añade detalle, pero repite contenido.

## Cómo se ha comprobado

- **Wikipedia**: los 276 títulos se consultaron en la API de MediaWiki (existencia,
  redirecciones, `pageid`, última revisión y tamaño; en los de las versiones 4 y 6, también
  que no fueran páginas de desambiguación).
- **Webs y PDF institucionales**: respuesta 200 y título real de la página, o lectura del
  PDF (número de páginas y aviso de reproducción). Los informes del Banco Mundial, con su
  API (título, fecha y licencia).
- **Textos planos (versión 5)**: los dos son libros de Project Gutenberg (n.º 104 y n.º 5037).
  En su ficha figuran como dominio público en Estados Unidos y son discursos de un presidente
  en el ejercicio del cargo. Project Gutenberg reserva su web a las personas y remite los
  programas a sus espejos: la URL del inventario es la del espejo principal
  (`gutenberg.pglaf.org`), y allí se comprobó que cada fichero responde y cuánto ocupa. El
  cuarto mensaje de Hoover (6 dic 1932) está incompleto en esa edición.
- **FMI, CEPAL, repositorio del Banco de España y EUR-Lex** bloquean las descargas
  automáticas desde servidores: se verificaron con el buscador. Hay que probar su descarga
  desde el Mac.

## Criterio de licencias

| Licencia | Documentos | Uso en el corpus |
|---|---|---|
| CC BY-SA 4.0 (Wikipedia) | 276 | Sí, citando título, URL y revisión |
| Dominio público (Gobierno de EE. UU.) | 20 | Sí |
| CC BY 3.0 IGO (Banco Mundial) | 19 | Sí, citando la fuente |
| BIS, Banco de España (informe de la crisis), BCE | 5 | Sí: permiten uso docente o no comercial citando la fuente |
| «Comprobar» (OMC, FMI, CEPAL, capítulos de informes anuales del BdE, Acuerdo Plaza, EUR-Lex) | 13 | Descarga pública; revisar el aviso de cada documento antes de la entrega |

## Fuentes descartadas y por qué

- **Federal Reserve History**: sus condiciones de uso **prohíben reproducir** el contenido
  sin autorización. Se puede leer como referencia, pero no entra en el corpus.
- **Informes Económicos del Presidente anteriores a 1995**: govinfo no los tiene (devuelve
  una página de «no encontrado»). Están en FRASER, sin revisar todavía.
- Wikipedia demasiado corta o poco útil: «Primera Guerra Mundial» (casi todo militar),
  «Economía de guerra», «Década perdida» (desambiguación), «Primera globalización»,
  «Milagro económico coreano» y «Samba effect» (2–3 KB), «Volcker shock» (redirige a una
  biografía).
- No existen en es.wikipedia y se cubren con el artículo en inglés: Acuerdo Smithsoniano,
  Terapia de choque, inflación de 2021-2023, Pánico de 1907, planes quinquenales
  soviéticos, ajuste estructural, NextGenerationEU, Troika, quiebra de SVB y ampliación
  de la Unión Europea de 2004.
- Corrección de la versión 4: tres que la versión 3 daba por inexistentes sí están en
  es.wikipedia, con otro título, y han entrado: «Ley Hawley-Smoot», «Crisis de la deuda
  soberana en Grecia» e «Impacto socioeconómico de la pandemia de COVID-19». Buscar un
  solo título no demuestra que el artículo no exista.

## Volumen estimado y consecuencias

- Wikipedia: 276 artículos, 17,0 MB de wikitexto ≈ **1,2 millones de palabras** de texto
  plano (estimación con lo ya descargado: 90 palabras útiles por kB de wikitexto en
  español y 63 en inglés; la versión 3 estimaba más de la cuenta).
- Los PDF largos (FCIC 663 páginas, Banco de España 257, BCE 158, informes del Banco
  Mundial de cientos de páginas) multiplican esa cifra si se procesan enteros.
- Clío tarda varios segundos por fragmento en el Mac. Por eso:
  1. Primera pasada: solo `prioridad = 1` (153 documentos).
  2. En los PDF largos, procesar solo los capítulos relevantes (anotar el rango de páginas).
  3. Medir el tiempo real por fragmento antes de lanzar el resto.

## Auditoría de cobertura

Se cruzó el inventario con una lista de control de 42 hitos y conceptos de la economía
mundial del siglo XX y XXI (Fordismo, Felices años veinte, Glass-Steagall, CECA, OCDE,
eurodólar, dilema de Triffin, Volcker, cajas de ahorro, Lunes Negro, Louvre, crisis del SME
de 1992, LTCM, China en la OMC, BRICS, Islandia, Dodd-Frank, Basilea III, Abenomía,
estancamiento secular, crisis de suministros, Credit Suisse, peseta, Plan de Recuperación,
Chile, franco CFA, petrodólar, Teoría General, curva de Phillips, nueva macroeconomía
clásica, Prebisch…). Resultado final:

- 42 de 42 hitos con al menos un documento propio.
- Ningún año entre 1900 y 2026 sin tema asignado.
- Los 25 temas tienen documentos de prioridad 1 y documentos en español.
- Cada tema tiene al menos 7 fuentes (el mínimo es T07, fin de Bretton Woods, un
  periodo de solo tres años).

## Segunda auditoría de cobertura (versión 4, 15 dic 2026)

La primera auditoría comprobaba que cada hito tuviera un documento en el inventario. Esta
comprueba el texto que de verdad está descargado: una lista de 143 sucesos y conceptos,
repartidos por los 25 temas, se buscó por patrón (en español y en inglés) en el texto de
los padres del corpus. De cada suceso se contó cuántos padres lo nombran y si algún
documento del corpus lo lleva en el título.

| Cobertura del suceso | Antes (1.915 padres) | Después (2.950 padres) |
|---|---|---|
| Con documento propio en el corpus | 85 | 122 |
| Sin documento propio, nombrado en 10 padres o más | 21 | 20 |
| Nombrado en 3 a 9 padres | 21 | 1 |
| Nombrado en 1 o 2 padres | 10 | 0 |
| Sin ninguna mención | 6 | 0 |

- Los 6 sin ninguna mención eran: Revolución verde, ampliación de la Unión Europea de
  2004, Brexit, rescate bancario de EE. UU. de 2008 (TARP), ERTE y microcréditos.
- De los 37 sucesos con menos de 10 padres, 19 tenían artículo en el inventario, con
  prioridad 2 o 3 y sin descargar. Para los otros 18 se añadieron artículos: son los 32
  de la versión 4 (26 en español y 6 en inglés), con prioridad 2.
- Entraron en el corpus (tanda 7) 62 artículos, que dan 1.035 padres: esos 32 y 30 del
  inventario. Estos 30 son los artículos de aquellos 19 sucesos y todo lo que el
  inventario tenía de Wikipedia sobre los dos temas con menos texto (T18, que pasa de 13
  a 169 padres, y T04, de 22 a 192).
- El suceso que queda con 9 padres (ERTE) tiene artículo propio: el patrón no reconoce
  su título.
- Límites: la lista es una elección y se puede discutir; el recuento mide menciones, no
  calidad; un patrón puede acertar de más («troika» dentro de «Perestroika») o de menos
  (un título escrito de otra forma), y por eso los resultados se leyeron uno a uno.

Sucesos comprobados, por tema:

| Tema | Sucesos |
|---|---|
| T01 | Patrón oro clásico; Pánico de 1907; Creación de la Reserva Federal (1913); Economía de la Primera Guerra Mundial; Revolución rusa (1917); Fordismo y producción en cadena |
| T02 | Tratado de Versalles y reparaciones; Hiperinflación de Weimar (1923); Plan Dawes (1924); Plan Young (1929); Nueva Política Económica soviética (NEP); Felices años veinte |
| T03 | Crac de 1929; Gran Depresión; Arancel Smoot-Hawley (1930); New Deal; Abandono del patrón oro (1931-1933); Ley Glass-Steagall (1933); Teoría general de Keynes (1936); Planes quinquenales y colectivización; Economía de la Alemania nazi |
| T04 | Economía de guerra y movilización; Préstamo y Arriendo (1941); Racionamiento |
| T05 | Conferencia de Bretton Woods (1944); Fondo Monetario Internacional; Banco Mundial; GATT (1947); Plan Marshall (1948); CECA (1951); Tratado de Roma y CEE (1957); Reforma monetaria y milagro alemán; COMECON (1949) |
| T06 | Edad de oro del capitalismo; Milagro económico japonés; Estado del bienestar; Descolonización; Gran Salto Adelante (1958); Sustitución de importaciones; CEPAL y Prebisch; Revolución verde |
| T07 | Nixon cierra la ventanilla del oro (1971); Acuerdo Smithsoniano (1971); Tipos de cambio flotantes (1973); Dilema de Triffin |
| T08 | Crisis del petróleo de 1973; OPEP; Crisis del petróleo de 1979; Estanflación; Desinflación de Volcker (1979-1982) |
| T09 | Thatcher y el thatcherismo; Reaganomics; Monetarismo; Acuerdo del Plaza (1985); Lunes negro (1987); Consenso de Washington; Crisis de las cajas de ahorro de EE. UU.; Privatizaciones |
| T10 | Crisis de la deuda latinoamericana (1982); Plan Brady (1989); Hiperinflaciones latinoamericanas; Plan Real (1994); Convertibilidad y crisis argentina de 2001 |
| T11 | Reforma y apertura de Deng (1978); Zonas económicas especiales; China entra en la OMC (2001) |
| T12 | Perestroika; Disolución de la URSS (1991); Terapia de choque; Crisis rusa de 1998; Reunificación alemana (1990); Caída del Muro de Berlín (1989) |
| T13 | Acta Única y mercado único; SME y crisis de 1992; Tratado de Maastricht (1992); Nacimiento del euro (1999-2002); Banco Central Europeo; Ampliación al este (2004); Brexit |
| T14 | Burbuja japonesa (1986-1991); Décadas perdidas de Japón; Crisis asiática (1997); Tigres asiáticos |
| T15 | Ronda Uruguay; Organización Mundial del Comercio (1995); TLCAN / NAFTA (1994); Ronda de Doha; Burbuja puntocom (2000); Mercosur; Cadenas globales de valor y deslocalización |
| T16 | Hipotecas subprime; Quiebra de Lehman Brothers (2008); Rescate bancario de EE. UU. (TARP); Flexibilización cuantitativa; Ley Dodd-Frank (2010); Gran Recesión; Basilea III |
| T17 | Crisis de la deuda griega; Troika y mecanismos de rescate; Draghi y «lo que sea necesario» (2012); Rescate bancario español (2012) |
| T18 | Confinamientos de 2020; Recesión de la COVID-19; Fondos NextGenerationEU; ERTE y protección del empleo; Crisis de las cadenas de suministro |
| T19 | Repunte de la inflación (2021-2023); Invasión de Ucrania y crisis energética; Quiebra de Silicon Valley Bank (2023) |
| T20 | Autarquía franquista; Plan de Estabilización (1959); Milagro económico español; Pactos de la Moncloa (1977); Reconversión industrial; Entrada de España en la CEE (1986); Burbuja inmobiliaria española; Crisis española (2008-2014); Reforma laboral de 2012 |
| T21 | Planificación central y Gosplan |
| T22 | Liberalización de la India (1991); BRICS; Objetivos de Desarrollo (ODM y ODS); Teoría de la dependencia; Ajuste estructural; Microcréditos; Nuevo Orden Económico Internacional |
| T23 | Efecto Tequila (1994); Quiebra de LTCM (1998); Hiperinflación de Zimbabue; Crisis de Venezuela |
| T24 | Guerra comercial China-EE. UU.; Criptomonedas; Desigualdad; Cambio climático y transición energética; Inteligencia artificial y automatización; Estancamiento secular |
| T25 | Keynesianismo; Hayek y la escuela austríaca; Schumpeter y la destrucción creativa; Neoliberalismo; Curva de Phillips; Economía marxista; Teoría Monetaria Moderna |

## Huecos pendientes

- T25 (pensamiento económico) solo tiene Wikipedia: es un tema conceptual, pero conviene
  buscar alguna fuente académica abierta.
- T04 (Segunda Guerra Mundial) tiene casi todo en inglés.
- T19 (inflación de 2021-2023) es el tema con menos texto en el corpus: 42 padres, todos en
  inglés. Lo que el inventario tiene de él sin descargar son informes en PDF (Banco de
  España, BIS y Banco Mundial).
- Quedan sin descargar 46 artículos de Wikipedia, todos en inglés: casi todos son la versión
  en el otro idioma de sucesos que ya tienen documento propio.
- «Guerra civil española» y «Guerra de Vietnam» se probaron y se dejaron fuera (17 dic): son
  179 padres casi todos militares que aparecían al preguntar por otros temas.
- Informes Económicos del Presidente históricos (1947–1994) en FRASER.
