# Inventario de fuentes del corpus de texto

Versión 3 (7 dic 2026, tras auditoría de cobertura): **290 documentos** sobre **25 temas** de la economía mundial de
1900 a hoy. Es la entrada del paso 1a (extracción): el script lee `documentos.csv` y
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
| tipo | `wikipedia`, `html`, `pdf` o `repositorio` (página de un repositorio que enlaza el PDF) |
| idioma | `es` o `en` (el modelo de embeddings es multilingüe) |
| url | Enlace comprobado el 7 dic 2026 |
| licencia | Condiciones de reutilización (ver criterio abajo) |
| temas | Claves de `temas.csv` separadas por `\|` |
| prioridad | 1 = núcleo, procesar primero; 2 = ampliación; 3 = opcional |
| pageid, revid_verificado | Solo Wikipedia: identificador del artículo y revisión que existía al comprobarlo. Al descargar se guarda la revisión real del momento |
| notas | Tamaño, capítulos a seleccionar, avisos de descarga (opcional) |

Cuando el mismo tema tiene artículo en español y en inglés, el español suele llevar
prioridad 1 y el inglés 2 o 3: el inglés añade detalle, pero repite contenido.

## Cómo se ha comprobado

- **Wikipedia**: los 233 títulos se consultaron en la API de MediaWiki (existencia,
  redirecciones, `pageid`, última revisión y tamaño).
- **Webs y PDF institucionales**: respuesta 200 y título real de la página, o lectura del
  PDF (número de páginas y aviso de reproducción). Los informes del Banco Mundial, con su
  API (título, fecha y licencia).
- **FMI, CEPAL, repositorio del Banco de España y EUR-Lex** bloquean las descargas
  automáticas desde servidores: se verificaron con el buscador. Hay que probar su descarga
  desde el Mac.

## Criterio de licencias

| Licencia | Documentos | Uso en el corpus |
|---|---|---|
| CC BY-SA 4.0 (Wikipedia) | 233 | Sí, citando título, URL y revisión |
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
  Ley Smoot-Hawley, Terapia de choque, crisis griega, impacto económico de la COVID-19,
  inflación de 2021-2023, Pánico de 1907, planes quinquenales soviéticos, ajuste
  estructural, NextGenerationEU, Troika, quiebra de SVB.

## Volumen estimado y consecuencias

- Wikipedia: 233 artículos, ~14,7 MB de wikitexto ≈ **1,4 millones de palabras** de texto
  plano (estimación).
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

## Huecos pendientes

- T25 (pensamiento económico) solo tiene Wikipedia: es un tema conceptual, pero conviene
  buscar alguna fuente académica abierta.
- T04 (Segunda Guerra Mundial) tiene casi todo en inglés.
- Informes Económicos del Presidente históricos (1947–1994) en FRASER.
