# Catálogo de datos económicos

Metadatos de todas las series numéricas del proyecto. Se escriben a mano, se revisan
y se comprueban con `python src/validar_catalogo.py`. Ninguna serie entra en
`data/processed/observaciones.csv` sin su fila en `indicadores.csv`.

## Modelo

```text
fuentes.csv ──< indicadores.csv ──< observaciones.csv >── ambitos.csv
```

Una fila de `indicadores.csv` es una serie concreta: un concepto medido por una fuente.
Si dos fuentes miden lo mismo (PIB per cápita del Banco Mundial y de Maddison), son dos
filas con el mismo `concepto`. Así se conservan las dos cifras y no se elige una en silencio.

## indicadores.csv

| Columna | Qué contiene | Ejemplo |
|---|---|---|
| indicador_id | Clave única de la serie (minúsculas, números y _) | `pib_real_crec_bm` |
| concepto | Agrupa series que miden lo mismo con distinta fuente | `pib_real_crecimiento` |
| nombre_es | Nombre en español | Crecimiento del PIB real |
| nombre_en | Nombre oficial en la fuente, en inglés | GDP growth (annual %) |
| sinonimos | Términos en español e inglés separados por `\|` | `PIB\|GDP\|producto interior bruto` |
| definicion_es | Qué mide, en una frase | Variación porcentual anual del PIB... |
| unidad | Unidad del valor | % anual |
| tipo_medida | `nivel`, `tasa_variacion`, `ratio` o `indice` | tasa_variacion |
| precios | `reales`, `nominales` o `no_aplica` | reales |
| frecuencia | `anual`, `trimestral` o `mensual` | anual |
| ajuste_estacional | `si` o `no` | no |
| fuente_id | Clave de `fuentes.csv` | bm |
| codigo_fuente | Código de la serie en la fuente | NY.GDP.MKTP.KD.ZG |
| ambitos | Ámbitos para los que se descarga la serie: claves de `ambitos.csv` separadas por `\|` | `ESP\|USA\|DEU\|GBR` |
| agregacion | Cómo calcula la fuente el dato de un agregado: `media_ponderada`, `total`, `mediana` o `no_aplica`. Vacío si la serie no lista ningún agregado | media_ponderada |
| url_serie | Página pública de la serie | https://data.worldbank.org/... |
| notas | Cobertura y advertencias de uso (opcional) | Desde 1961. |

`nombre_es`, `nombre_en`, `sinonimos` y `definicion_es` son el texto que se vectoriza
para encontrar la serie a partir de la pregunta: "GDP", "PIB" o "producto interior bruto"
llevan a la misma fila. El valor nunca se busca por similitud: con el `indicador_id`
encontrado se hace la consulta exacta en `observaciones.csv`.

`ambitos` dice qué se le pide a la fuente. Una serie solo lleva los ámbitos para los que
la fuente tiene dato: la deuda del gobierno central no existe para la zona euro ni para
el mundo, así que no los lista. El precio del petróleo no es de ningún país y va en
`WLD`. Añadir un ámbito a una serie es añadirlo aquí, sin tocar código; después hay que
volver a descargar con `python src/1_extraer_series.py --actualizar`, porque el bruto
guardado ya no trae los ámbitos que pide el catálogo y el script se para si no coinciden.
Y después `python src/3_vectorizar.py`, porque la base vectorial guarda los ámbitos de cada
serie.

`agregacion` es el método con el que el Banco Mundial calcula el dato de una región, de la
Unión Europea, de la zona euro o del Mundo. Sale del campo «Aggregationmethod» de los
metadatos de cada serie (`/v2/sources/2/series/<código>/metadata`), consultados el 16 dic
2026, y lo explica su ayuda («What methods are used to calculate aggregates for groups of
countries?», World Bank Data Help Desk):

| Valor | En la fuente | Qué significa | Series |
|---|---|---|---|
| `media_ponderada` | Weighted average | Media de las economías con dato, ponderada (en una ratio, por su denominador). No se calcula si falta más de un tercio del peso | crecimiento del PIB, PIB per cápita, paro, comercio, inversión extranjera |
| `total` | Gap-filled total | Suma de las economías; la fuente estima los datos que faltan | PIB real y PIB nominal |
| `mediana` | Median | Mediana de las economías con dato: no es una media | inflación |
| `no_aplica` | (sin método) | El dato no es una agregación: el tipo de cambio de la zona euro es el del euro, y el precio del petróleo es un precio de referencia | tipo de cambio, petróleo |

La inflación de una región es, por tanto, la de su economía «del medio», y no pesa más
un país grande que uno pequeño: conviene decirlo al dar la cifra, y la respuesta lo dice.
La deuda pública no lleva regiones (el Banco Mundial solo da dato de América del Norte,
de Asia meridional y de tres años de América Latina) ni el tipo de cambio (no tiene).

En Maddison, `codigo_fuente` es el nombre de la columna en la hoja «Full data» del Excel
(`gdppc`, `pop`). Sus series salen todas del mismo fichero, que se descarga una sola vez,
y solo se guardan los años desde 1900, aunque la base tiene estimaciones anteriores.

En FRED, `codigo_fuente` es el identificador de la serie (`UNRATE`, `CPIAUCNS`) y cada
serie tiene un solo ámbito. La descarga pide una clave gratuita, que va en `FRED_API_KEY`
del fichero `.env` y no se escribe en ningún otro sitio. FRED pone un punto donde no
tiene dato (el paro y el IPC de octubre de 2025): ese periodo no lleva fila. Los títulos,
unidades y ajustes estacionales de sus diez series se contrastaron con los metadatos de
FRED el 15 dic 2026.

## ambitos.csv

| Columna | Qué contiene |
|---|---|
| codigo_ambito | Código ISO 3166 alfa-3 del país, o código del agregado del Banco Mundial (WLD, EMU, ECS…) |
| nombre_es, nombre_en | Nombre en español e inglés (en los agregados, el que les da la fuente) |
| sinonimos | Formas de nombrarlo separadas por `\|` (EE. UU., USA, US...) |
| tipo | `pais` o `agregado` |
| composicion | Solo en los agregados: los territorios que incluye, en códigos ISO 3166 alfa-3 separados por `\|`. El Mundo lleva los códigos de sus 7 regiones |
| aproxima | Solo en los agregados: nombres que la fuente no publica y para los que este agregado es el más cercano (`Europa`, `Asia`), separados por `\|` |

Son 12 países (España, Estados Unidos, Alemania, Reino Unido, Francia, Italia, Japón,
Canadá, China, India, Rusia y Brasil) y 10 agregados del Banco Mundial: sus 7 regiones
(Europa y Asia central; Asia oriental y el Pacífico; Asia meridional; América Latina y el
Caribe; Oriente Medio, Norte de África, Afganistán y Pakistán; África al sur del Sahara;
América del Norte), la Unión Europea, la zona euro y el Mundo. Las 7 regiones no se
solapan y suman las 217 economías que clasifica el Banco Mundial.

`composicion` responde a lo que pide el enunciado: en un resultado agregado hay que decir
qué territorios incluye. Es la clasificación vigente el 16 dic 2026, leída de la API:
`/v2/country?region=<código>` para las regiones y `/v2/region/<código>/country` para la
Unión Europea y la zona euro. Dos cosas que no son evidentes: Malta está en la región de
Oriente Medio y Norte de África, no en Europa y Asia central; y América del Norte son
Bermudas, Canadá y Estados Unidos (México va con América Latina).

`aproxima` existe porque el Banco Mundial no publica «Europa», «Asia» ni «África» como
agregados. Una pregunta por «Europa» recibe los dos más cercanos (Europa y Asia central y
Unión Europea), y una por «Asia», Asia oriental y el Pacífico y Asia meridional; la
respuesta dice que son aproximaciones. Varios agregados pueden compartir un nombre en
`aproxima`, pero ese nombre no puede ser a la vez nombre o sinónimo de un ámbito. Si
detrás del nombre viene una parte («Europa del Este», «África occidental»), el agregado
no se da: respondería a otra pregunta. «América» no está, a propósito: unas veces quiere
decir el continente y otras Estados Unidos. Rusia no lleva
«URSS» ni «Unión Soviética» entre sus sinónimos a propósito: el Banco Mundial no tiene
datos de la Unión Soviética y Maddison la da como una serie distinta. Una pregunta sobre
la URSS no debe contestarse con cifras de Rusia.

## fuentes.csv

| Columna | Qué contiene |
|---|---|
| fuente_id | Clave de la fuente |
| nombre, institucion, url | Identificación de la fuente |
| acceso | Cómo se descargan los datos |
| licencia | Condiciones de reutilización |
| cita | Cómo citarla en las respuestas y en la memoria |

La cita de Maddison tiene condiciones. La base se puede citar como un todo, con la cita
de `fuentes.csv`, salvo en dos casos: si sus datos se enseñan en un gráfico, o si se usan
menos de 12 países. El catálogo pide exactamente 12, así que la cita general basta
mientras no se dibuje ningún gráfico con estas series y no se quite ningún país. En
cualquiera de los dos casos hay que citar además los trabajos originales de cada país,
que están en las hojas «Sources» y «Maddison original sources» del Excel.

## observaciones.csv (la genera el script de extracción)

| Columna | Qué contiene | Ejemplo |
|---|---|---|
| indicador_id | Clave de `indicadores.csv` | pib_real_crec_bm |
| codigo_ambito | Clave de `ambitos.csv` | ESP |
| periodo | `AAAA` o `AAAA-MM` | 2009 |
| valor | Número con punto decimal, sin unidad | -3.8 |
| fecha_extraccion | Día de la descarga, `AAAA-MM-DD` | 2026-12-02 |

La combinación `indicador_id + codigo_ambito + periodo` no se puede repetir. El ámbito
tiene que ser uno de los `ambitos` de su serie, y el periodo sigue la frecuencia de la
serie: `AAAA` si es anual y `AAAA-MM` si es mensual.

## Inventario de fuentes de texto: temas.csv y documentos.csv

```text
temas.csv >──< documentos.csv      (un documento lleva uno o varios temas, separados por |)
```

Catalogan las fuentes candidatas para el corpus de texto (versión 3: 290 documentos,
25 temas). Columnas, licencias y criterios, en `README_inventario.md`. El validador
también los comprueba.

Es un catálogo, no el corpus: qué parte se descarga y se procesa se decide antes del
paso 1a. Comprobado desde el Mac el 8 dic 2026:

- Los 233 artículos de Wikipedia existen con ese título y ese `pageid`.
- De los otros 57 enlaces responden 52. No se descargan `fmi_weo_2020_04_cap1` y
  `cepal_hirschman_isi_1973` (error 403), `doc_maastricht_1992` (respuesta vacía),
  `bde_ia_2022_cap1` (error 500) ni `bde_ia_2022_cap3` (devuelve HTML en lugar del PDF).

## Corpus de trabajo: corpus.csv

```text
documentos.csv ──< corpus.csv      (cada fila elige un documento del inventario)
```

Lista los documentos del inventario que se descargan y se procesan: ampliar el corpus es
añadir filas, sin tocar código. Cada script se queda con los suyos:
`src/1_extraer_wikipedia.py`, con los artículos de Wikipedia (en español y en inglés), y
`src/1_extraer_documentos.py`, con los demás. De estos sabe leer páginas web de tres
sitios (Office of the Historian, The American Presidency Project y G7 Research Group) y
los PDF que tienen ficha en el script (qué páginas entran): de un PDF toma solo el texto
corrido, saca las secciones de sus marcadores y apunta las páginas de cada fragmento.
También lee ficheros de texto plano (`txt`) de Project Gutenberg: se queda con lo que va
entre las dos líneas de marca del editor, toma cada discurso como una sección y sus
títulos en mayúsculas como apartados.

| Columna | Qué contiene | Ejemplo |
|---|---|---|
| documento_id | Clave de `documentos.csv`; no se repite | wiki_es_33437 |
| tanda | En qué tanda entró: `1` son los 7 artículos que nombra la guía; `2`, el resto de los seis temas elegidos; `3`, los demás artículos de prioridad 1 de Wikipedia en español; `4`, los de prioridad 1 de Wikipedia en inglés; `5`, las páginas web de prioridad 1: nueve de dominio público y el comunicado del Plaza, cuya página lo reproduce con permiso de su editor (su texto se usa para el trabajo y, como todo lo descargado, no se sube al repositorio); `6`, el primer informe en PDF; `7`, los artículos de Wikipedia que tapan huecos de cobertura: 30 que ya estaban en el inventario con prioridad 2 o 3 y 32 añadidos al inventario para eso; `8`, los dos documentos en texto plano (discursos de Roosevelt y de Hoover sobre la Gran Depresión); `9`, otros 48 artículos de Wikipedia en español: los 37 del inventario que no se habían descargado y 11 añadidos sobre sucesos de los que se puede preguntar (crisis de los misiles, apartheid, partición de la India…) | 1 |

## Qué es un buen CSV

1. **Codificación UTF-8 con BOM** (`utf-8-sig` en Python), para que Excel muestre bien
   las tildes. En Python se lee con `encoding="utf-8-sig"`.
2. **Una sola fila de cabecera** con nombres en minúsculas, sin tildes ni espacios.
3. **Formato largo: una observación por fila.** Nunca un año por columna, que es como
   descarga el Banco Mundial: hay que transformarlo.
4. **Separador coma y punto decimal** en todos los CSV del proyecto. Sin separador de miles.
5. **El valor es solo un número.** La unidad va en su columna: `5.2`, no `5,2 %`.
6. **Un dato que no existe no se inventa:** ni 0 ni "N/A". En `observaciones.csv`
   simplemente no se escribe esa fila.
7. **Fechas en formato ISO** (`2026-12-02`, `1973-10`).
8. **Claves estables y códigos estándar** (ISO para países) en lugar de nombres libres.
9. **Nada de celdas combinadas, filas de notas, totales ni colores.** Las notas van al catálogo.
10. **Todo dato es trazable:** cada observación sabe de qué serie, fuente y día viene.

Para abrir un CSV con coma en Excel en español: Datos → Obtener datos → Desde texto/CSV,
y elegir "Coma" como delimitador.
