# Inventario de fuentes

Lo escribe `python src/inventario.py` a partir del catálogo y de los registros de descarga: no se edita a mano. Los documentos candidatos que no se han incorporado están en [`data/catalog/documentos.csv`](../data/catalog/documentos.csv).

## Resumen

| Formato | Idioma | Documentos | Padres |
| --- | --- | --- | --- |
| API (JSON) | español | 173 | 2.485 |
| API (JSON) | inglés | 57 | 988 |
| Página web | inglés | 10 | 41 |
| TXT | inglés | 2 | 72 |
| PDF | español | 1 | 187 |
| **Total** |  | **243** | **3.773** |

Un padre es el trozo de texto que lee el modelo y que se cita: hasta 400 palabras.

## Series estadísticas

| Indicador | Unidad | Frecuencia | Fuente | Código | Datos | Descarga |
| --- | --- | --- | --- | --- | --- | --- |
| [Crecimiento del PIB real](https://data.worldbank.org/indicator/NY.GDP.MKTP.KD.ZG) | % anual | anual | World Development Indicators | `NY.GDP.MKTP.KD.ZG` | 1.401 | 2026-12-16 |
| [PIB real](https://data.worldbank.org/indicator/NY.GDP.MKTP.KD) | US$ constantes de 2015 | anual | World Development Indicators | `NY.GDP.MKTP.KD` | 1.423 | 2026-12-16 |
| [PIB nominal](https://data.worldbank.org/indicator/NY.GDP.MKTP.CD) | US$ corrientes | anual | World Development Indicators | `NY.GDP.MKTP.CD` | 1.424 | 2026-12-16 |
| [PIB per cápita real](https://data.worldbank.org/indicator/NY.GDP.PCAP.KD) | US$ constantes de 2015 por habitante | anual | World Development Indicators | `NY.GDP.PCAP.KD` | 1.423 | 2026-12-16 |
| [PIB per cápita real (serie histórica)](https://www.rug.nl/ggdc/historicaldevelopment/maddison/releases/maddison-project-database-2023) | dólares internacionales de 2011 por habitante | anual | Maddison Project Database 2023 | `gdppc` | 1.439 | 2026-12-16 |
| [Inflación (IPC)](https://data.worldbank.org/indicator/FP.CPI.TOTL.ZG) | % anual | anual | World Development Indicators | `FP.CPI.TOTL.ZG` | 1.252 | 2026-12-16 |
| [Tasa de paro](https://data.worldbank.org/indicator/SL.UEM.TOTL.ZS) | % de la población activa | anual | World Development Indicators | `SL.UEM.TOTL.ZS` | 770 | 2026-12-16 |
| [Tasa de paro de Estados Unidos (mensual)](https://fred.stlouisfed.org/series/UNRATE) | % de la población activa | mensual | FRED | `UNRATE` | 946 | 2026-12-16 |
| [Deuda del gobierno central](https://data.worldbank.org/indicator/GC.DOD.TOTL.GD.ZS) | % del PIB | anual | World Development Indicators | `GC.DOD.TOTL.GD.ZS` | 215 | 2026-12-16 |
| [Comercio (% del PIB)](https://data.worldbank.org/indicator/NE.TRD.GNFS.ZS) | % del PIB | anual | World Development Indicators | `NE.TRD.GNFS.ZS` | 1.248 | 2026-12-16 |
| [Inversión extranjera directa, entradas netas (% del PIB)](https://data.worldbank.org/indicator/BX.KLT.DINV.WD.GD.ZS) | % del PIB | anual | World Development Indicators | `BX.KLT.DINV.WD.GD.ZS` | 1.199 | 2026-12-16 |
| [Tipo de cambio oficial](https://data.worldbank.org/indicator/PA.NUS.FCRF) | moneda nacional por US$ | anual | World Development Indicators | `PA.NUS.FCRF` | 784 | 2026-12-16 |
| [Precio del petróleo WTI](https://fred.stlouisfed.org/series/WTISPLC) | US$ por barril | mensual | FRED | `WTISPLC` | 971 | 2026-12-16 |
| [Población (serie histórica)](https://www.rug.nl/ggdc/historicaldevelopment/maddison/releases/maddison-project-database-2023) | miles de habitantes | anual | Maddison Project Database 2023 | `pop` | 1.426 | 2026-12-16 |
| [Índice de precios al consumo de Estados Unidos (mensual)](https://fred.stlouisfed.org/series/CPIAUCNS) | índice, 1982-1984 = 100 | mensual | FRED | `CPIAUCNS` | 1.366 | 2026-12-16 |
| [Producción industrial de Estados Unidos (mensual)](https://fred.stlouisfed.org/series/INDPRO) | índice, 2022 = 100 | mensual | FRED | `INDPRO` | 1.295 | 2026-12-16 |
| [Tasa de paro de Estados Unidos, 1929-1942 (mensual)](https://fred.stlouisfed.org/series/M0892AUSM156SNBR) | % de la población activa | mensual | FRED | `M0892AUSM156SNBR` | 159 | 2026-12-16 |
| [Índice bursátil Dow Jones Industrial, 1914-1968 (mensual)](https://fred.stlouisfed.org/series/M1109BUSM293NNBR) | US$ por acción | mensual | FRED | `M1109BUSM293NNBR` | 649 | 2026-12-16 |
| [PIB real de Estados Unidos (serie histórica)](https://fred.stlouisfed.org/series/GDPCA) | miles de millones de US$ encadenados de 2017 | anual | FRED | `GDPCA` | 97 | 2026-12-16 |
| [Crecimiento del PIB real de Estados Unidos (serie histórica)](https://fred.stlouisfed.org/series/A191RL1A225NBEA) | % anual | anual | FRED | `A191RL1A225NBEA` | 96 | 2026-12-16 |
| [Deuda federal bruta de Estados Unidos](https://fred.stlouisfed.org/series/GFDGDPA188S) | % del PIB | anual | FRED | `GFDGDPA188S` | 87 | 2026-12-16 |
| [Tipo de interés de los fondos federales de Estados Unidos (mensual)](https://fred.stlouisfed.org/series/FEDFUNDS) | % anual | mensual | FRED | `FEDFUNDS` | 869 | 2026-12-16 |
| **Total** |  |  |  |  | **20.539** |  |

Citas y licencias de las fuentes de datos:

- World Bank, World Development Indicators. Licencia: CC BY 4.0
- Federal Reserve Bank of St. Louis, FRED. Licencia: Depende de cada serie: ver el aviso de copyright de la serie
- Bolt, J. y van Zanden, J. L. (2024). Maddison style estimates of the evolution of the world economy: A new 2023 update. Journal of Economic Surveys. DOI 10.1111/joes.12618. Licencia: CC BY 4.0

## Documentos

| Título | Autor o editor | Idioma | Formato | Licencia | Padres | Revisión | Descarga |
| --- | --- | --- | --- | --- | --- | --- | --- |
| [Gran Depresión](https://es.wikipedia.org/wiki/Gran_Depresi%C3%B3n) | Colaboradores de Wikipedia | español | API (JSON) | CC BY-SA 4.0 | 30 | 176024185 | 2026-12-14 |
| [Acuerdos de Bretton Woods](https://es.wikipedia.org/wiki/Acuerdos_de_Bretton_Woods) | Colaboradores de Wikipedia | español | API (JSON) | CC BY-SA 4.0 | 8 | 176204104 | 2026-12-14 |
| [Plan Marshall](https://es.wikipedia.org/wiki/Plan_Marshall) | Colaboradores de Wikipedia | español | API (JSON) | CC BY-SA 4.0 | 33 | 176242158 | 2026-12-14 |
| [Crisis del petróleo de 1973](https://es.wikipedia.org/wiki/Crisis_del_petr%C3%B3leo_de_1973) | Colaboradores de Wikipedia | español | API (JSON) | CC BY-SA 4.0 | 10 | 175405345 | 2026-12-14 |
| [Globalización](https://es.wikipedia.org/wiki/Globalizaci%C3%B3n) | Colaboradores de Wikipedia | español | API (JSON) | CC BY-SA 4.0 | 27 | 176571631 | 2026-12-14 |
| [Crisis financiera de 2007-2008](https://es.wikipedia.org/wiki/Crisis_financiera_de_2007-2008) | Colaboradores de Wikipedia | español | API (JSON) | CC BY-SA 4.0 | 17 | 175566666 | 2026-12-14 |
| [Recesión por la pandemia de COVID-19](https://es.wikipedia.org/wiki/Recesi%C3%B3n_por_la_pandemia_de_COVID-19) | Colaboradores de Wikipedia | español | API (JSON) | CC BY-SA 4.0 | 3 | 165316565 | 2026-12-14 |
| [Patrón oro](https://es.wikipedia.org/wiki/Patr%C3%B3n_oro) | Colaboradores de Wikipedia | español | API (JSON) | CC BY-SA 4.0 | 21 | 171395378 | 2026-12-15 |
| [Crac del 29](https://es.wikipedia.org/wiki/Crac_del_29) | Colaboradores de Wikipedia | español | API (JSON) | CC BY-SA 4.0 | 15 | 176233243 | 2026-12-15 |
| [New Deal](https://es.wikipedia.org/wiki/New_Deal) | Colaboradores de Wikipedia | español | API (JSON) | CC BY-SA 4.0 | 34 | 173554368 | 2026-12-15 |
| [Conferencia de Bretton Woods](https://es.wikipedia.org/wiki/Conferencia_de_Bretton_Woods) | Colaboradores de Wikipedia | español | API (JSON) | CC BY-SA 4.0 | 10 | 171776632 | 2026-12-15 |
| [Crisis del petróleo de 1979](https://es.wikipedia.org/wiki/Crisis_del_petr%C3%B3leo_de_1979) | Colaboradores de Wikipedia | español | API (JSON) | CC BY-SA 4.0 | 2 | 176318490 | 2026-12-15 |
| [Estanflación](https://es.wikipedia.org/wiki/Estanflaci%C3%B3n) | Colaboradores de Wikipedia | español | API (JSON) | CC BY-SA 4.0 | 6 | 175405347 | 2026-12-15 |
| [Burbuja puntocom](https://es.wikipedia.org/wiki/Burbuja_puntocom) | Colaboradores de Wikipedia | español | API (JSON) | CC BY-SA 4.0 | 12 | 175413670 | 2026-12-15 |
| [Crisis de las hipotecas subprime](https://es.wikipedia.org/wiki/Crisis_de_las_hipotecas_subprime) | Colaboradores de Wikipedia | español | API (JSON) | CC BY-SA 4.0 | 15 | 176338462 | 2026-12-15 |
| [Gran Recesión](https://es.wikipedia.org/wiki/Gran_Recesi%C3%B3n) | Colaboradores de Wikipedia | español | API (JSON) | CC BY-SA 4.0 | 33 | 176613629 | 2026-12-15 |
| [Quiebra de Lehman Brothers](https://es.wikipedia.org/wiki/Quiebra_de_Lehman_Brothers) | Colaboradores de Wikipedia | español | API (JSON) | CC BY-SA 4.0 | 14 | 176743413 | 2026-12-15 |
| [Burbuja inmobiliaria en España](https://es.wikipedia.org/wiki/Burbuja_inmobiliaria_en_Espa%C3%B1a) | Colaboradores de Wikipedia | español | API (JSON) | CC BY-SA 4.0 | 45 | 174987791 | 2026-12-15 |
| [Crisis económica española (2008-2014)](https://es.wikipedia.org/wiki/Crisis_econ%C3%B3mica_espa%C3%B1ola_(2008-2014)) | Colaboradores de Wikipedia | español | API (JSON) | CC BY-SA 4.0 | 22 | 176692646 | 2026-12-15 |
| [Gran Moderación](https://es.wikipedia.org/wiki/Gran_Moderaci%C3%B3n) | Colaboradores de Wikipedia | español | API (JSON) | CC BY-SA 4.0 | 6 | 176605763 | 2026-12-15 |
| [Organización de Países Exportadores de Petróleo](https://es.wikipedia.org/wiki/Organizaci%C3%B3n_de_Pa%C3%ADses_Exportadores_de_Petr%C3%B3leo) | Colaboradores de Wikipedia | español | API (JSON) | CC BY-SA 4.0 | 18 | 175166064 | 2026-12-15 |
| [Tratado de Libre Comercio de América del Norte](https://es.wikipedia.org/wiki/Tratado_de_Libre_Comercio_de_Am%C3%A9rica_del_Norte) | Colaboradores de Wikipedia | español | API (JSON) | CC BY-SA 4.0 | 10 | 175839813 | 2026-12-15 |
| [Ronda de Uruguay](https://es.wikipedia.org/wiki/Ronda_de_Uruguay) | Colaboradores de Wikipedia | español | API (JSON) | CC BY-SA 4.0 | 5 | 171083548 | 2026-12-15 |
| [Felices años veinte](https://es.wikipedia.org/wiki/Felices_a%C3%B1os_veinte) | Colaboradores de Wikipedia | español | API (JSON) | CC BY-SA 4.0 | 6 | 176714532 | 2026-12-15 |
| [Comunidad Europea del Carbón y del Acero](https://es.wikipedia.org/wiki/Comunidad_Europea_del_Carb%C3%B3n_y_del_Acero) | Colaboradores de Wikipedia | español | API (JSON) | CC BY-SA 4.0 | 13 | 175668384 | 2026-12-15 |
| [Paul Volcker](https://es.wikipedia.org/wiki/Paul_Volcker) | Colaboradores de Wikipedia | español | API (JSON) | CC BY-SA 4.0 | 13 | 174930882 | 2026-12-15 |
| [Crisis financiera en Islandia de 2008-2011](https://es.wikipedia.org/wiki/Crisis_financiera_en_Islandia_de_2008-2011) | Colaboradores de Wikipedia | español | API (JSON) | CC BY-SA 4.0 | 25 | 176479765 | 2026-12-15 |
| [Plan de Recuperación, Transformación y Resiliencia](https://es.wikipedia.org/wiki/Plan_de_Recuperaci%C3%B3n,_Transformaci%C3%B3n_y_Resiliencia) | Colaboradores de Wikipedia | español | API (JSON) | CC BY-SA 4.0 | 5 | 175600410 | 2026-12-15 |
| [Petrodólar](https://es.wikipedia.org/wiki/Petrod%C3%B3lar) | Colaboradores de Wikipedia | español | API (JSON) | CC BY-SA 4.0 | 6 | 172502201 | 2026-12-15 |
| [Teoría general del empleo, el interés y el dinero](https://es.wikipedia.org/wiki/Teor%C3%ADa_general_del_empleo,_el_inter%C3%A9s_y_el_dinero) | Colaboradores de Wikipedia | español | API (JSON) | CC BY-SA 4.0 | 37 | 174911084 | 2026-12-15 |
| [Curva de Phillips](https://es.wikipedia.org/wiki/Curva_de_Phillips) | Colaboradores de Wikipedia | español | API (JSON) | CC BY-SA 4.0 | 5 | 176423821 | 2026-12-15 |
| [Reparaciones de la Primera Guerra Mundial](https://es.wikipedia.org/wiki/Reparaciones_de_la_Primera_Guerra_Mundial) | Colaboradores de Wikipedia | español | API (JSON) | CC BY-SA 4.0 | 24 | 176394200 | 2026-12-15 |
| [Hiperinflación en la República de Weimar](https://es.wikipedia.org/wiki/Hiperinflaci%C3%B3n_en_la_Rep%C3%BAblica_de_Weimar) | Colaboradores de Wikipedia | español | API (JSON) | CC BY-SA 4.0 | 8 | 175228027 | 2026-12-15 |
| [Edad de oro del capitalismo](https://es.wikipedia.org/wiki/Edad_de_oro_del_capitalismo) | Colaboradores de Wikipedia | español | API (JSON) | CC BY-SA 4.0 | 20 | 174459228 | 2026-12-15 |
| [Milagro económico alemán](https://es.wikipedia.org/wiki/Milagro_econ%C3%B3mico_alem%C3%A1n) | Colaboradores de Wikipedia | español | API (JSON) | CC BY-SA 4.0 | 9 | 173025469 | 2026-12-15 |
| [Milagro económico japonés](https://es.wikipedia.org/wiki/Milagro_econ%C3%B3mico_japon%C3%A9s) | Colaboradores de Wikipedia | español | API (JSON) | CC BY-SA 4.0 | 6 | 175440227 | 2026-12-15 |
| [Nixon shock](https://es.wikipedia.org/wiki/Nixon_shock) | Colaboradores de Wikipedia | español | API (JSON) | CC BY-SA 4.0 | 3 | 169177303 | 2026-12-15 |
| [Reaganomía](https://es.wikipedia.org/wiki/Reaganom%C3%ADa) | Colaboradores de Wikipedia | español | API (JSON) | CC BY-SA 4.0 | 15 | 175816452 | 2026-12-15 |
| [Thatcherismo](https://es.wikipedia.org/wiki/Thatcherismo) | Colaboradores de Wikipedia | español | API (JSON) | CC BY-SA 4.0 | 12 | 176572790 | 2026-12-15 |
| [Consenso de Washington](https://es.wikipedia.org/wiki/Consenso_de_Washington) | Colaboradores de Wikipedia | español | API (JSON) | CC BY-SA 4.0 | 30 | 176560487 | 2026-12-15 |
| [Crisis de la deuda latinoamericana](https://es.wikipedia.org/wiki/Crisis_de_la_deuda_latinoamericana) | Colaboradores de Wikipedia | español | API (JSON) | CC BY-SA 4.0 | 4 | 175343762 | 2026-12-15 |
| [Reforma económica china](https://es.wikipedia.org/wiki/Reforma_econ%C3%B3mica_china) | Colaboradores de Wikipedia | español | API (JSON) | CC BY-SA 4.0 | 23 | 175743201 | 2026-12-15 |
| [Crisis financiera en Rusia de 1998](https://es.wikipedia.org/wiki/Crisis_financiera_en_Rusia_de_1998) | Colaboradores de Wikipedia | español | API (JSON) | CC BY-SA 4.0 | 7 | 175566732 | 2026-12-15 |
| [Tratado de Maastricht](https://es.wikipedia.org/wiki/Tratado_de_Maastricht) | Colaboradores de Wikipedia | español | API (JSON) | CC BY-SA 4.0 | 4 | 175787583 | 2026-12-15 |
| [Unión Económica y Monetaria de la Unión Europea](https://es.wikipedia.org/wiki/Uni%C3%B3n_Econ%C3%B3mica_y_Monetaria_de_la_Uni%C3%B3n_Europea) | Colaboradores de Wikipedia | español | API (JSON) | CC BY-SA 4.0 | 8 | 171447476 | 2026-12-15 |
| [Crisis financiera asiática](https://es.wikipedia.org/wiki/Crisis_financiera_asi%C3%A1tica) | Colaboradores de Wikipedia | español | API (JSON) | CC BY-SA 4.0 | 16 | 175566658 | 2026-12-15 |
| [Burbuja financiera e inmobiliaria en Japón](https://es.wikipedia.org/wiki/Burbuja_financiera_e_inmobiliaria_en_Jap%C3%B3n) | Colaboradores de Wikipedia | español | API (JSON) | CC BY-SA 4.0 | 6 | 174896248 | 2026-12-15 |
| [Década perdida (Japón)](https://es.wikipedia.org/wiki/D%C3%A9cada_perdida_(Jap%C3%B3n)) | Colaboradores de Wikipedia | español | API (JSON) | CC BY-SA 4.0 | 8 | 176136734 | 2026-12-15 |
| [Crisis del euro](https://es.wikipedia.org/wiki/Crisis_del_euro) | Colaboradores de Wikipedia | español | API (JSON) | CC BY-SA 4.0 | 46 | 176692643 | 2026-12-15 |
| [Plan de Estabilización de 1959](https://es.wikipedia.org/wiki/Plan_de_Estabilizaci%C3%B3n_de_1959) | Colaboradores de Wikipedia | español | API (JSON) | CC BY-SA 4.0 | 7 | 167155351 | 2026-12-15 |
| [Milagro económico español](https://es.wikipedia.org/wiki/Milagro_econ%C3%B3mico_espa%C3%B1ol) | Colaboradores de Wikipedia | español | API (JSON) | CC BY-SA 4.0 | 10 | 175609969 | 2026-12-15 |
| [Pactos de la Moncloa](https://es.wikipedia.org/wiki/Pactos_de_la_Moncloa) | Colaboradores de Wikipedia | español | API (JSON) | CC BY-SA 4.0 | 4 | 175802626 | 2026-12-15 |
| [Economía de la Alemania nazi](https://es.wikipedia.org/wiki/Econom%C3%ADa_de_la_Alemania_nazi) | Colaboradores de Wikipedia | español | API (JSON) | CC BY-SA 4.0 | 12 | 176507991 | 2026-12-15 |
| [Comunidad Económica Europea](https://es.wikipedia.org/wiki/Comunidad_Econ%C3%B3mica_Europea) | Colaboradores de Wikipedia | español | API (JSON) | CC BY-SA 4.0 | 8 | 175249638 | 2026-12-15 |
| [Sistema Monetario Europeo](https://es.wikipedia.org/wiki/Sistema_Monetario_Europeo) | Colaboradores de Wikipedia | español | API (JSON) | CC BY-SA 4.0 | 5 | 164430774 | 2026-12-15 |
| [Industrialización por sustitución de importaciones](https://es.wikipedia.org/wiki/Industrializaci%C3%B3n_por_sustituci%C3%B3n_de_importaciones) | Colaboradores de Wikipedia | español | API (JSON) | CC BY-SA 4.0 | 13 | 175395791 | 2026-12-15 |
| [Historia económica de España](https://es.wikipedia.org/wiki/Historia_econ%C3%B3mica_de_Espa%C3%B1a) | Colaboradores de Wikipedia | español | API (JSON) | CC BY-SA 4.0 | 32 | 176443477 | 2026-12-15 |
| [Plan Young](https://es.wikipedia.org/wiki/Plan_Young) | Colaboradores de Wikipedia | español | API (JSON) | CC BY-SA 4.0 | 7 | 174553113 | 2026-12-15 |
| [Nueva Política Económica](https://es.wikipedia.org/wiki/Nueva_Pol%C3%ADtica_Econ%C3%B3mica) | Colaboradores de Wikipedia | español | API (JSON) | CC BY-SA 4.0 | 25 | 176633545 | 2026-12-15 |
| [COMECON](https://es.wikipedia.org/wiki/COMECON) | Colaboradores de Wikipedia | español | API (JSON) | CC BY-SA 4.0 | 8 | 176325715 | 2026-12-15 |
| [Perestroika](https://es.wikipedia.org/wiki/Perestroika) | Colaboradores de Wikipedia | español | API (JSON) | CC BY-SA 4.0 | 9 | 175055002 | 2026-12-15 |
| [Gran Salto Adelante](https://es.wikipedia.org/wiki/Gran_Salto_Adelante) | Colaboradores de Wikipedia | español | API (JSON) | CC BY-SA 4.0 | 8 | 176613767 | 2026-12-15 |
| [Cuatro tigres asiáticos](https://es.wikipedia.org/wiki/Cuatro_tigres_asi%C3%A1ticos) | Colaboradores de Wikipedia | español | API (JSON) | CC BY-SA 4.0 | 7 | 173370786 | 2026-12-15 |
| [Crisis económica en México de 1994](https://es.wikipedia.org/wiki/Crisis_econ%C3%B3mica_en_M%C3%A9xico_de_1994) | Colaboradores de Wikipedia | español | API (JSON) | CC BY-SA 4.0 | 11 | 175989038 | 2026-12-15 |
| [Plan Real](https://es.wikipedia.org/wiki/Plan_Real) | Colaboradores de Wikipedia | español | API (JSON) | CC BY-SA 4.0 | 7 | 176739709 | 2026-12-15 |
| [Crisis de diciembre de 2001 en Argentina](https://es.wikipedia.org/wiki/Crisis_de_diciembre_de_2001_en_Argentina) | Colaboradores de Wikipedia | español | API (JSON) | CC BY-SA 4.0 | 16 | 176326430 | 2026-12-15 |
| [Hiperinflación en Zimbabue](https://es.wikipedia.org/wiki/Hiperinflaci%C3%B3n_en_Zimbabue) | Colaboradores de Wikipedia | español | API (JSON) | CC BY-SA 4.0 | 7 | 176740797 | 2026-12-15 |
| [Guerra comercial entre China y Estados Unidos](https://es.wikipedia.org/wiki/Guerra_comercial_entre_China_y_Estados_Unidos) | Colaboradores de Wikipedia | español | API (JSON) | CC BY-SA 4.0 | 10 | 176643197 | 2026-12-15 |
| [John Maynard Keynes](https://es.wikipedia.org/wiki/John_Maynard_Keynes) | Colaboradores de Wikipedia | español | API (JSON) | CC BY-SA 4.0 | 11 | 175897672 | 2026-12-15 |
| [Milton Friedman](https://es.wikipedia.org/wiki/Milton_Friedman) | Colaboradores de Wikipedia | español | API (JSON) | CC BY-SA 4.0 | 16 | 176381991 | 2026-12-15 |
| [Friedrich Hayek](https://es.wikipedia.org/wiki/Friedrich_Hayek) | Colaboradores de Wikipedia | español | API (JSON) | CC BY-SA 4.0 | 14 | 176459692 | 2026-12-15 |
| [Economía de España durante el período de autarquía](https://es.wikipedia.org/wiki/Econom%C3%ADa_de_Espa%C3%B1a_durante_el_per%C3%ADodo_de_autarqu%C3%ADa) | Colaboradores de Wikipedia | español | API (JSON) | CC BY-SA 4.0 | 32 | 176559316 | 2026-12-15 |
| [Adhesión de España a las Comunidades Europeas](https://es.wikipedia.org/wiki/Adhesi%C3%B3n_de_Espa%C3%B1a_a_las_Comunidades_Europeas) | Colaboradores de Wikipedia | español | API (JSON) | CC BY-SA 4.0 | 29 | 175144339 | 2026-12-15 |
| [Crisis económica en España de 1993](https://es.wikipedia.org/wiki/Crisis_econ%C3%B3mica_en_Espa%C3%B1a_de_1993) | Colaboradores de Wikipedia | español | API (JSON) | CC BY-SA 4.0 | 6 | 176565447 | 2026-12-15 |
| [Comunismo de guerra](https://es.wikipedia.org/wiki/Comunismo_de_guerra) | Colaboradores de Wikipedia | español | API (JSON) | CC BY-SA 4.0 | 11 | 169998645 | 2026-12-15 |
| [Eurodólar](https://es.wikipedia.org/wiki/Eurod%C3%B3lar) | Colaboradores de Wikipedia | español | API (JSON) | CC BY-SA 4.0 | 7 | 176276984 | 2026-12-15 |
| [Milagro económico italiano](https://es.wikipedia.org/wiki/Milagro_econ%C3%B3mico_italiano) | Colaboradores de Wikipedia | español | API (JSON) | CC BY-SA 4.0 | 8 | 174688909 | 2026-12-15 |
| [BRICS](https://es.wikipedia.org/wiki/BRICS) | Colaboradores de Wikipedia | español | API (JSON) | CC BY-SA 4.0 | 19 | 175838172 | 2026-12-15 |
| [Estancamiento secular](https://es.wikipedia.org/wiki/Estancamiento_secular) | Colaboradores de Wikipedia | español | API (JSON) | CC BY-SA 4.0 | 6 | 174449828 | 2026-12-15 |
| [Peseta](https://es.wikipedia.org/wiki/Peseta) | Colaboradores de Wikipedia | español | API (JSON) | CC BY-SA 4.0 | 13 | 176440322 | 2026-12-15 |
| [Milagro de Chile](https://es.wikipedia.org/wiki/Milagro_de_Chile) | Colaboradores de Wikipedia | español | API (JSON) | CC BY-SA 4.0 | 7 | 173500719 | 2026-12-15 |
| [Chicago Boys](https://es.wikipedia.org/wiki/Chicago_Boys) | Colaboradores de Wikipedia | español | API (JSON) | CC BY-SA 4.0 | 6 | 173850248 | 2026-12-15 |
| [Franco CFA](https://es.wikipedia.org/wiki/Franco_CFA) | Colaboradores de Wikipedia | español | API (JSON) | CC BY-SA 4.0 | 9 | 176441988 | 2026-12-15 |
| [Economía de la oferta](https://es.wikipedia.org/wiki/Econom%C3%ADa_de_la_oferta) | Colaboradores de Wikipedia | español | API (JSON) | CC BY-SA 4.0 | 8 | 175912507 | 2026-12-15 |
| [Raúl Prébisch](https://es.wikipedia.org/wiki/Ra%C3%BAl_Pr%C3%A9bisch) | Colaboradores de Wikipedia | español | API (JSON) | CC BY-SA 4.0 | 5 | 169458816 | 2026-12-15 |
| [Bretton Woods system](https://en.wikipedia.org/wiki/Bretton_Woods_system) | Colaboradores de Wikipedia | inglés | API (JSON) | CC BY-SA 4.0 | 32 | 1379208281 | 2026-12-15 |
| [Latin American debt crisis](https://en.wikipedia.org/wiki/Latin_American_debt_crisis) | Colaboradores de Wikipedia | inglés | API (JSON) | CC BY-SA 4.0 | 8 | 1356110819 | 2026-12-15 |
| [Shock therapy (economics)](https://en.wikipedia.org/wiki/Shock_therapy_(economics)) | Colaboradores de Wikipedia | inglés | API (JSON) | CC BY-SA 4.0 | 14 | 1389642342 | 2026-12-15 |
| [2021–2023 inflation surge](https://en.wikipedia.org/wiki/2021%E2%80%932023_inflation_surge) | Colaboradores de Wikipedia | inglés | API (JSON) | CC BY-SA 4.0 | 23 | 1387286522 | 2026-12-15 |
| [Economic history of World War I](https://en.wikipedia.org/wiki/Economic_history_of_World_War_I) | Colaboradores de Wikipedia | inglés | API (JSON) | CC BY-SA 4.0 | 20 | 1390282919 | 2026-12-15 |
| [Reform and opening up](https://en.wikipedia.org/wiki/Reform_and_opening_up) | Colaboradores de Wikipedia | inglés | API (JSON) | CC BY-SA 4.0 | 26 | 1389556002 | 2026-12-15 |
| [Panic of 1907](https://en.wikipedia.org/wiki/Panic_of_1907) | Colaboradores de Wikipedia | inglés | API (JSON) | CC BY-SA 4.0 | 15 | 1377439745 | 2026-12-15 |
| [Five-year plans of the Soviet Union](https://en.wikipedia.org/wiki/Five-year_plans_of_the_Soviet_Union) | Colaboradores de Wikipedia | inglés | API (JSON) | CC BY-SA 4.0 | 13 | 1389515507 | 2026-12-15 |
| [Era of Stagnation](https://en.wikipedia.org/wiki/Era_of_Stagnation) | Colaboradores de Wikipedia | inglés | API (JSON) | CC BY-SA 4.0 | 14 | 1380032529 | 2026-12-15 |
| [Structural adjustment](https://en.wikipedia.org/wiki/Structural_adjustment) | Colaboradores de Wikipedia | inglés | API (JSON) | CC BY-SA 4.0 | 18 | 1375860796 | 2026-12-15 |
| [Heavily indebted poor countries](https://en.wikipedia.org/wiki/Heavily_indebted_poor_countries) | Colaboradores de Wikipedia | inglés | API (JSON) | CC BY-SA 4.0 | 7 | 1345380715 | 2026-12-15 |
| [Economic liberalisation in India](https://en.wikipedia.org/wiki/Economic_liberalisation_in_India) | Colaboradores de Wikipedia | inglés | API (JSON) | CC BY-SA 4.0 | 16 | 1390619582 | 2026-12-15 |
| [Economic history of Africa](https://en.wikipedia.org/wiki/Economic_history_of_Africa) | Colaboradores de Wikipedia | inglés | API (JSON) | CC BY-SA 4.0 | 17 | 1389589503 | 2026-12-15 |
| [Miracle on the Han River](https://en.wikipedia.org/wiki/Miracle_on_the_Han_River) | Colaboradores de Wikipedia | inglés | API (JSON) | CC BY-SA 4.0 | 6 | 1375886022 | 2026-12-15 |
| [2020s energy crisis](https://en.wikipedia.org/wiki/2020s_energy_crisis) | Colaboradores de Wikipedia | inglés | API (JSON) | CC BY-SA 4.0 | 14 | 1391468399 | 2026-12-15 |
| [Economic consequences of the Russo-Ukrainian war (2022–present)](https://en.wikipedia.org/wiki/Economic_consequences_of_the_Russo-Ukrainian_war_(2022%E2%80%93present)) | Colaboradores de Wikipedia | inglés | API (JSON) | CC BY-SA 4.0 | 26 | 1391266695 | 2026-12-15 |
| [Tariffs in the second Trump administration](https://en.wikipedia.org/wiki/Tariffs_in_the_second_Trump_administration) | Colaboradores de Wikipedia | inglés | API (JSON) | CC BY-SA 4.0 | 19 | 1391636090 | 2026-12-15 |
| [Economic history of Latin America](https://en.wikipedia.org/wiki/Economic_history_of_Latin_America) | Colaboradores de Wikipedia | inglés | API (JSON) | CC BY-SA 4.0 | 39 | 1382382142 | 2026-12-15 |
| [1979 oil crisis](https://en.wikipedia.org/wiki/1979_oil_crisis) | Colaboradores de Wikipedia | inglés | API (JSON) | CC BY-SA 4.0 | 6 | 1386565368 | 2026-12-15 |
| [Post–World War II economic expansion](https://en.wikipedia.org/wiki/Post%E2%80%93World_War_II_economic_expansion) | Colaboradores de Wikipedia | inglés | API (JSON) | CC BY-SA 4.0 | 12 | 1389987759 | 2026-12-15 |
| [Savings and loan crisis](https://en.wikipedia.org/wiki/Savings_and_loan_crisis) | Colaboradores de Wikipedia | inglés | API (JSON) | CC BY-SA 4.0 | 15 | 1387956373 | 2026-12-15 |
| [Black Monday (1987)](https://en.wikipedia.org/wiki/Black_Monday_(1987)) | Colaboradores de Wikipedia | inglés | API (JSON) | CC BY-SA 4.0 | 18 | 1380906864 | 2026-12-15 |
| [Black Wednesday](https://en.wikipedia.org/wiki/Black_Wednesday) | Colaboradores de Wikipedia | inglés | API (JSON) | CC BY-SA 4.0 | 7 | 1383922276 | 2026-12-15 |
| [Long-Term Capital Management](https://en.wikipedia.org/wiki/Long-Term_Capital_Management) | Colaboradores de Wikipedia | inglés | API (JSON) | CC BY-SA 4.0 | 15 | 1390386689 | 2026-12-15 |
| [2021–2023 global supply chain crisis](https://en.wikipedia.org/wiki/2021%E2%80%932023_global_supply_chain_crisis) | Colaboradores de Wikipedia | inglés | API (JSON) | CC BY-SA 4.0 | 5 | 1388230687 | 2026-12-15 |
| [Acquisition of Credit Suisse by UBS](https://en.wikipedia.org/wiki/Acquisition_of_Credit_Suisse_by_UBS) | Colaboradores de Wikipedia | inglés | API (JSON) | CC BY-SA 4.0 | 14 | 1385767315 | 2026-12-15 |
| [2000s commodities boom](https://en.wikipedia.org/wiki/2000s_commodities_boom) | Colaboradores de Wikipedia | inglés | API (JSON) | CC BY-SA 4.0 | 19 | 1391513737 | 2026-12-15 |
| [China and the World Trade Organization](https://en.wikipedia.org/wiki/China_and_the_World_Trade_Organization) | Colaboradores de Wikipedia | inglés | API (JSON) | CC BY-SA 4.0 | 10 | 1386425959 | 2026-12-15 |
| [Abenomics](https://en.wikipedia.org/wiki/Abenomics) | Colaboradores de Wikipedia | inglés | API (JSON) | CC BY-SA 4.0 | 16 | 1387446024 | 2026-12-15 |
| [Triffin dilemma](https://en.wikipedia.org/wiki/Triffin_dilemma) | Colaboradores de Wikipedia | inglés | API (JSON) | CC BY-SA 4.0 | 5 | 1391454703 | 2026-12-15 |
| [Petrodollar recycling](https://en.wikipedia.org/wiki/Petrodollar_recycling) | Colaboradores de Wikipedia | inglés | API (JSON) | CC BY-SA 4.0 | 7 | 1372433821 | 2026-12-15 |
| [Glass–Steagall legislation](https://en.wikipedia.org/wiki/Glass%E2%80%93Steagall_legislation) | Colaboradores de Wikipedia | inglés | API (JSON) | CC BY-SA 4.0 | 9 | 1390886602 | 2026-12-15 |
| [Dodd–Frank Act](https://en.wikipedia.org/wiki/Dodd%E2%80%93Frank_Act) | Colaboradores de Wikipedia | inglés | API (JSON) | CC BY-SA 4.0 | 18 | 1389620200 | 2026-12-15 |
| [New classical macroeconomics](https://en.wikipedia.org/wiki/New_classical_macroeconomics) | Colaboradores de Wikipedia | inglés | API (JSON) | CC BY-SA 4.0 | 6 | 1388501391 | 2026-12-15 |
| [Military production during World War II](https://en.wikipedia.org/wiki/Military_production_during_World_War_II) | Colaboradores de Wikipedia | inglés | API (JSON) | CC BY-SA 4.0 | 10 | 1365704058 | 2026-12-15 |
| [Bretton Woods-GATT, 1941–1947](https://history.state.gov/milestones/1937-1945/bretton-woods) | Office of the Historian, U.S. Department of State | inglés | Página web | Dominio público (obra del Gobierno de EE. UU.) | 3 |  | 2026-12-15 |
| [Marshall Plan, 1948](https://history.state.gov/milestones/1945-1952/marshall-plan) | Office of the Historian, U.S. Department of State | inglés | Página web | Dominio público (obra del Gobierno de EE. UU.) | 1 |  | 2026-12-15 |
| [Nixon and the End of the Bretton Woods System, 1971–1973](https://history.state.gov/milestones/1969-1976/nixon-shock) | Office of the Historian, U.S. Department of State | inglés | Página web | Dominio público (obra del Gobierno de EE. UU.) | 3 |  | 2026-12-15 |
| [Oil Embargo, 1973–1974](https://history.state.gov/milestones/1969-1976/oil-embargo) | Office of the Historian, U.S. Department of State | inglés | Página web | Dominio público (obra del Gobierno de EE. UU.) | 3 |  | 2026-12-15 |
| [Protectionism in the Interwar Period](https://history.state.gov/milestones/1921-1936/protectionism) | Office of the Historian, U.S. Department of State | inglés | Página web | Dominio público (obra del Gobierno de EE. UU.) | 3 |  | 2026-12-15 |
| [The Dawes Plan, the Young Plan, German Reparations, and Inter-allied War Debts](https://history.state.gov/milestones/1921-1936/dawes) | Office of the Historian, U.S. Department of State | inglés | Página web | Dominio público (obra del Gobierno de EE. UU.) | 5 |  | 2026-12-15 |
| [Address to the Nation Outlining a New Economic Policy: The Challenge of Peace](https://www.presidency.ucsb.edu/documents/address-the-nation-outlining-new-economic-policy-the-challenge-peace) | Richard Nixon (American Presidency Project, UCSB) | inglés | Página web | Dominio público (obra del Gobierno de EE. UU.) | 7 |  | 2026-12-15 |
| [The Great Depression and U.S. Foreign Policy](https://history.state.gov/milestones/1921-1936/great-depression) | Office of the Historian, U.S. Department of State | inglés | Página web | Dominio público (obra del Gobierno de EE. UU.) | 4 |  | 2026-12-15 |
| [The Collapse of the Soviet Union](https://history.state.gov/milestones/1989-1992/collapse-soviet-union) | Office of the Historian, U.S. Department of State | inglés | Página web | Dominio público (obra del Gobierno de EE. UU.) | 4 |  | 2026-12-15 |
| [Announcement of the Ministers of Finance and Central Bank Governors (Plaza Accord), 22 September 1985](https://www.g7.utoronto.ca/finance/fm850922.htm) | G5 (G7 Research Group, Universidad de Toronto) | inglés | Página web | Comunicado oficial; comprobar condiciones del sitio | 8 |  | 2026-12-15 |
| [Informe sobre la crisis financiera y bancaria en España, 2008-2014](https://www.bde.es/f/webbde/GAP/Secciones/SalaPrensa/InformacionInteres/ReestructuracionSectorFinanciero/Arc/Fic/InformeCrisis_Completo_web.pdf) | Banco de España | español | PDF | Reproducción permitida con fines docentes o sin ánimo de lucro citando la fuente | 187 |  | 2026-12-15 |
| [Smoot–Hawley Tariff Act](https://en.wikipedia.org/wiki/Smoot%E2%80%93Hawley_Tariff_Act) | Colaboradores de Wikipedia | inglés | API (JSON) | CC BY-SA 4.0 | 12 | 1389980144 | 2026-12-15 |
| [Ley de Préstamo y Arriendo](https://es.wikipedia.org/wiki/Ley_de_Pr%C3%A9stamo_y_Arriendo) | Colaboradores de Wikipedia | español | API (JSON) | CC BY-SA 4.0 | 13 | 176636437 | 2026-12-15 |
| [Smithsonian Agreement](https://en.wikipedia.org/wiki/Smithsonian_Agreement) | Colaboradores de Wikipedia | inglés | API (JSON) | CC BY-SA 4.0 | 3 | 1364788419 | 2026-12-15 |
| [Greek government-debt crisis](https://en.wikipedia.org/wiki/Greek_government-debt_crisis) | Colaboradores de Wikipedia | inglés | API (JSON) | CC BY-SA 4.0 | 37 | 1388468510 | 2026-12-15 |
| [Economic impact of the COVID-19 pandemic](https://en.wikipedia.org/wiki/Economic_impact_of_the_COVID-19_pandemic) | Colaboradores de Wikipedia | inglés | API (JSON) | CC BY-SA 4.0 | 50 | 1391691945 | 2026-12-15 |
| [Economy of Nazi Germany](https://en.wikipedia.org/wiki/Economy_of_Nazi_Germany) | Colaboradores de Wikipedia | inglés | API (JSON) | CC BY-SA 4.0 | 27 | 1390465350 | 2026-12-15 |
| [Aftermath of World War II](https://en.wikipedia.org/wiki/Aftermath_of_World_War_II) | Colaboradores de Wikipedia | inglés | API (JSON) | CC BY-SA 4.0 | 32 | 1391081842 | 2026-12-15 |
| [Mercado Único Europeo](https://es.wikipedia.org/wiki/Mercado_%C3%9Anico_Europeo) | Colaboradores de Wikipedia | español | API (JSON) | CC BY-SA 4.0 | 7 | 175255505 | 2026-12-15 |
| [Sistema de la Reserva Federal](https://es.wikipedia.org/wiki/Sistema_de_la_Reserva_Federal) | Colaboradores de Wikipedia | español | API (JSON) | CC BY-SA 4.0 | 5 | 173585793 | 2026-12-15 |
| [Revolución verde](https://es.wikipedia.org/wiki/Revoluci%C3%B3n_verde) | Colaboradores de Wikipedia | español | API (JSON) | CC BY-SA 4.0 | 6 | 176350705 | 2026-12-15 |
| [Nuevo Orden Económico Internacional](https://es.wikipedia.org/wiki/Nuevo_Orden_Econ%C3%B3mico_Internacional) | Colaboradores de Wikipedia | español | API (JSON) | CC BY-SA 4.0 | 4 | 170007331 | 2026-12-15 |
| [Plan Brady](https://es.wikipedia.org/wiki/Plan_Brady) | Colaboradores de Wikipedia | español | API (JSON) | CC BY-SA 4.0 | 3 | 172126014 | 2026-12-15 |
| [Mercosur](https://es.wikipedia.org/wiki/Mercosur) | Colaboradores de Wikipedia | español | API (JSON) | CC BY-SA 4.0 | 29 | 176750449 | 2026-12-15 |
| [Expansión cuantitativa](https://es.wikipedia.org/wiki/Expansi%C3%B3n_cuantitativa) | Colaboradores de Wikipedia | español | API (JSON) | CC BY-SA 4.0 | 4 | 174626788 | 2026-12-15 |
| [Reconversión industrial](https://es.wikipedia.org/wiki/Reconversi%C3%B3n_industrial) | Colaboradores de Wikipedia | español | API (JSON) | CC BY-SA 4.0 | 13 | 175144293 | 2026-12-15 |
| [Descolonización](https://es.wikipedia.org/wiki/Descolonizaci%C3%B3n) | Colaboradores de Wikipedia | español | API (JSON) | CC BY-SA 4.0 | 18 | 176608345 | 2026-12-15 |
| [Salida del Reino Unido de la Unión Europea](https://es.wikipedia.org/wiki/Salida_del_Reino_Unido_de_la_Uni%C3%B3n_Europea) | Colaboradores de Wikipedia | español | API (JSON) | CC BY-SA 4.0 | 18 | 176745679 | 2026-12-15 |
| [Collapse of Silicon Valley Bank](https://en.wikipedia.org/wiki/Collapse_of_Silicon_Valley_Bank) | Colaboradores de Wikipedia | inglés | API (JSON) | CC BY-SA 4.0 | 18 | 1389598526 | 2026-12-15 |
| [Next Generation EU](https://en.wikipedia.org/wiki/Next_Generation_EU) | Colaboradores de Wikipedia | inglés | API (JSON) | CC BY-SA 4.0 | 52 | 1386417912 | 2026-12-15 |
| [Dependency theory](https://en.wikipedia.org/wiki/Dependency_theory) | Colaboradores de Wikipedia | inglés | API (JSON) | CC BY-SA 4.0 | 14 | 1387905206 | 2026-12-15 |
| [New International Economic Order](https://en.wikipedia.org/wiki/New_International_Economic_Order) | Colaboradores de Wikipedia | inglés | API (JSON) | CC BY-SA 4.0 | 6 | 1381194784 | 2026-12-15 |
| [COVID-19 recession](https://en.wikipedia.org/wiki/COVID-19_recession) | Colaboradores de Wikipedia | inglés | API (JSON) | CC BY-SA 4.0 | 39 | 1391406594 | 2026-12-15 |
| [Fordismo](https://es.wikipedia.org/wiki/Fordismo) | Colaboradores de Wikipedia | español | API (JSON) | CC BY-SA 4.0 | 18 | 175288463 | 2026-12-15 |
| [Reunificación alemana](https://es.wikipedia.org/wiki/Reunificaci%C3%B3n_alemana) | Colaboradores de Wikipedia | español | API (JSON) | CC BY-SA 4.0 | 31 | 175648704 | 2026-12-15 |
| [Bitcoin](https://es.wikipedia.org/wiki/Bitcoin) | Colaboradores de Wikipedia | español | API (JSON) | CC BY-SA 4.0 | 21 | 176529715 | 2026-12-15 |
| [United States home front during World War II](https://en.wikipedia.org/wiki/United_States_home_front_during_World_War_II) | Colaboradores de Wikipedia | inglés | API (JSON) | CC BY-SA 4.0 | 44 | 1389495900 | 2026-12-15 |
| [Lend-Lease](https://en.wikipedia.org/wiki/Lend-Lease) | Colaboradores de Wikipedia | inglés | API (JSON) | CC BY-SA 4.0 | 22 | 1388874245 | 2026-12-15 |
| [Economy of the Empire of Japan](https://en.wikipedia.org/wiki/Economy_of_the_Empire_of_Japan) | Colaboradores de Wikipedia | inglés | API (JSON) | CC BY-SA 4.0 | 9 | 1370500035 | 2026-12-15 |
| [War Production Board](https://en.wikipedia.org/wiki/War_Production_Board) | Colaboradores de Wikipedia | inglés | API (JSON) | CC BY-SA 4.0 | 6 | 1368564088 | 2026-12-15 |
| [Rationing in the United Kingdom](https://en.wikipedia.org/wiki/Rationing_in_the_United_Kingdom) | Colaboradores de Wikipedia | inglés | API (JSON) | CC BY-SA 4.0 | 17 | 1386968215 | 2026-12-15 |
| [Ley Hawley-Smoot](https://es.wikipedia.org/wiki/Ley_Hawley-Smoot) | Colaboradores de Wikipedia | español | API (JSON) | CC BY-SA 4.0 | 5 | 168406143 | 2026-12-15 |
| [Hiperinflación argentina de 1989 y 1990](https://es.wikipedia.org/wiki/Hiperinflaci%C3%B3n_argentina_de_1989_y_1990) | Colaboradores de Wikipedia | español | API (JSON) | CC BY-SA 4.0 | 13 | 176740650 | 2026-12-15 |
| [Hyperinflation in Brazil](https://en.wikipedia.org/wiki/Hyperinflation_in_Brazil) | Colaboradores de Wikipedia | inglés | API (JSON) | CC BY-SA 4.0 | 8 | 1379015093 | 2026-12-15 |
| [Zona económica especial](https://es.wikipedia.org/wiki/Zona_econ%C3%B3mica_especial) | Colaboradores de Wikipedia | español | API (JSON) | CC BY-SA 4.0 | 1 | 173102577 | 2026-12-15 |
| [Caída del Muro de Berlín](https://es.wikipedia.org/wiki/Ca%C3%ADda_del_Muro_de_Berl%C3%ADn) | Colaboradores de Wikipedia | español | API (JSON) | CC BY-SA 4.0 | 15 | 176750569 | 2026-12-15 |
| [2004 enlargement of the European Union](https://en.wikipedia.org/wiki/2004_enlargement_of_the_European_Union) | Colaboradores de Wikipedia | inglés | API (JSON) | CC BY-SA 4.0 | 11 | 1386301347 | 2026-12-15 |
| [Ronda de Doha](https://es.wikipedia.org/wiki/Ronda_de_Doha) | Colaboradores de Wikipedia | español | API (JSON) | CC BY-SA 4.0 | 1 | 160270281 | 2026-12-15 |
| [Deslocalización](https://es.wikipedia.org/wiki/Deslocalizaci%C3%B3n) | Colaboradores de Wikipedia | español | API (JSON) | CC BY-SA 4.0 | 24 | 175709312 | 2026-12-15 |
| [Doha Development Round](https://en.wikipedia.org/wiki/Doha_Development_Round) | Colaboradores de Wikipedia | inglés | API (JSON) | CC BY-SA 4.0 | 16 | 1388272540 | 2026-12-15 |
| [Global value chain](https://en.wikipedia.org/wiki/Global_value_chain) | Colaboradores de Wikipedia | inglés | API (JSON) | CC BY-SA 4.0 | 14 | 1390129323 | 2026-12-15 |
| [Ley de Estabilización Económica de Urgencia de 2008](https://es.wikipedia.org/wiki/Ley_de_Estabilizaci%C3%B3n_Econ%C3%B3mica_de_Urgencia_de_2008) | Colaboradores de Wikipedia | español | API (JSON) | CC BY-SA 4.0 | 4 | 173300663 | 2026-12-15 |
| [Reestructuración del sistema financiero en España](https://es.wikipedia.org/wiki/Reestructuraci%C3%B3n_del_sistema_financiero_en_Espa%C3%B1a) | Colaboradores de Wikipedia | español | API (JSON) | CC BY-SA 4.0 | 13 | 174614675 | 2026-12-15 |
| [Troubled Asset Relief Program](https://en.wikipedia.org/wiki/Troubled_Asset_Relief_Program) | Colaboradores de Wikipedia | inglés | API (JSON) | CC BY-SA 4.0 | 26 | 1388758655 | 2026-12-15 |
| [Crisis de la deuda soberana en Grecia](https://es.wikipedia.org/wiki/Crisis_de_la_deuda_soberana_en_Grecia) | Colaboradores de Wikipedia | español | API (JSON) | CC BY-SA 4.0 | 19 | 175975342 | 2026-12-15 |
| [Mario Draghi](https://es.wikipedia.org/wiki/Mario_Draghi) | Colaboradores de Wikipedia | español | API (JSON) | CC BY-SA 4.0 | 6 | 175523173 | 2026-12-15 |
| [Rescate bancario español](https://es.wikipedia.org/wiki/Rescate_bancario_espa%C3%B1ol) | Colaboradores de Wikipedia | español | API (JSON) | CC BY-SA 4.0 | 3 | 176745282 | 2026-12-15 |
| [Outright Monetary Transactions](https://en.wikipedia.org/wiki/Outright_Monetary_Transactions) | Colaboradores de Wikipedia | inglés | API (JSON) | CC BY-SA 4.0 | 6 | 1386120424 | 2026-12-15 |
| [Confinamiento por la pandemia de COVID-19](https://es.wikipedia.org/wiki/Confinamiento_por_la_pandemia_de_COVID-19) | Colaboradores de Wikipedia | español | API (JSON) | CC BY-SA 4.0 | 5 | 175487387 | 2026-12-15 |
| [Impacto socioeconómico de la pandemia de COVID-19](https://es.wikipedia.org/wiki/Impacto_socioecon%C3%B3mico_de_la_pandemia_de_COVID-19) | Colaboradores de Wikipedia | español | API (JSON) | CC BY-SA 4.0 | 6 | 171883421 | 2026-12-15 |
| [Expediente de Regulación Temporal de Empleo](https://es.wikipedia.org/wiki/Expediente_de_Regulaci%C3%B3n_Temporal_de_Empleo) | Colaboradores de Wikipedia | español | API (JSON) | CC BY-SA 4.0 | 4 | 158914549 | 2026-12-15 |
| [Reforma laboral española de 2012](https://es.wikipedia.org/wiki/Reforma_laboral_espa%C3%B1ola_de_2012) | Colaboradores de Wikipedia | español | API (JSON) | CC BY-SA 4.0 | 61 | 175350592 | 2026-12-15 |
| [Objetivos de Desarrollo del Milenio](https://es.wikipedia.org/wiki/Objetivos_de_Desarrollo_del_Milenio) | Colaboradores de Wikipedia | español | API (JSON) | CC BY-SA 4.0 | 13 | 175304717 | 2026-12-15 |
| [Agenda 2030 para el Desarrollo Sostenible](https://es.wikipedia.org/wiki/Agenda_2030_para_el_Desarrollo_Sostenible) | Colaboradores de Wikipedia | español | API (JSON) | CC BY-SA 4.0 | 18 | 176502967 | 2026-12-15 |
| [Microcrédito](https://es.wikipedia.org/wiki/Microcr%C3%A9dito) | Colaboradores de Wikipedia | español | API (JSON) | CC BY-SA 4.0 | 9 | 174688335 | 2026-12-15 |
| [Economía del cambio climático](https://es.wikipedia.org/wiki/Econom%C3%ADa_del_cambio_clim%C3%A1tico) | Colaboradores de Wikipedia | español | API (JSON) | CC BY-SA 4.0 | 34 | 176694210 | 2026-12-15 |
| [Transición energética](https://es.wikipedia.org/wiki/Transici%C3%B3n_energ%C3%A9tica) | Colaboradores de Wikipedia | español | API (JSON) | CC BY-SA 4.0 | 38 | 176544452 | 2026-12-15 |
| [Cuarta Revolución Industrial](https://es.wikipedia.org/wiki/Cuarta_Revoluci%C3%B3n_Industrial) | Colaboradores de Wikipedia | español | API (JSON) | CC BY-SA 4.0 | 12 | 176366363 | 2026-12-15 |
| [Joseph Alois Schumpeter](https://es.wikipedia.org/wiki/Joseph_Alois_Schumpeter) | Colaboradores de Wikipedia | español | API (JSON) | CC BY-SA 4.0 | 15 | 175232243 | 2026-12-15 |
| [Destrucción creativa](https://es.wikipedia.org/wiki/Destrucci%C3%B3n_creativa) | Colaboradores de Wikipedia | español | API (JSON) | CC BY-SA 4.0 | 14 | 175713086 | 2026-12-15 |
| [Economía marxista](https://es.wikipedia.org/wiki/Econom%C3%ADa_marxista) | Colaboradores de Wikipedia | español | API (JSON) | CC BY-SA 4.0 | 20 | 174458807 | 2026-12-15 |
| [Teoría monetaria moderna](https://es.wikipedia.org/wiki/Teor%C3%ADa_monetaria_moderna) | Colaboradores de Wikipedia | español | API (JSON) | CC BY-SA 4.0 | 18 | 175838242 | 2026-12-15 |
| [Teoría de la dependencia](https://es.wikipedia.org/wiki/Teor%C3%ADa_de_la_dependencia) | Colaboradores de Wikipedia | español | API (JSON) | CC BY-SA 4.0 | 5 | 175264185 | 2026-12-15 |
| [Inaugural Address of Franklin Delano Roosevelt](https://gutenberg.pglaf.org/cache/epub/104/pg104.txt) | Franklin D. Roosevelt (Project Gutenberg) | inglés | TXT | Dominio público (obra del Gobierno de EE. UU.) | 6 |  | 2026-12-16 |
| [State of the Union Addresses of Herbert Hoover](https://gutenberg.pglaf.org/cache/epub/5037/pg5037.txt) | Herbert Hoover (Project Gutenberg) | inglés | TXT | Dominio público (obra del Gobierno de EE. UU.) | 66 |  | 2026-12-16 |
| [Plan Dawes](https://es.wikipedia.org/wiki/Plan_Dawes) | Colaboradores de Wikipedia | español | API (JSON) | CC BY-SA 4.0 | 4 | 172965337 | 2026-12-17 |
| [Fondo Monetario Internacional](https://es.wikipedia.org/wiki/Fondo_Monetario_Internacional) | Colaboradores de Wikipedia | español | API (JSON) | CC BY-SA 4.0 | 14 | 176733379 | 2026-12-17 |
| [Banco Mundial](https://es.wikipedia.org/wiki/Banco_Mundial) | Colaboradores de Wikipedia | español | API (JSON) | CC BY-SA 4.0 | 17 | 174463830 | 2026-12-17 |
| [Acuerdo General sobre Aranceles Aduaneros y Comercio](https://es.wikipedia.org/wiki/Acuerdo_General_sobre_Aranceles_Aduaneros_y_Comercio) | Colaboradores de Wikipedia | español | API (JSON) | CC BY-SA 4.0 | 9 | 174317000 | 2026-12-17 |
| [Keynesianismo](https://es.wikipedia.org/wiki/Keynesianismo) | Colaboradores de Wikipedia | español | API (JSON) | CC BY-SA 4.0 | 27 | 172020452 | 2026-12-17 |
| [Monetarismo](https://es.wikipedia.org/wiki/Monetarismo) | Colaboradores de Wikipedia | español | API (JSON) | CC BY-SA 4.0 | 24 | 174632422 | 2026-12-17 |
| [Neoliberalismo](https://es.wikipedia.org/wiki/Neoliberalismo) | Colaboradores de Wikipedia | español | API (JSON) | CC BY-SA 4.0 | 34 | 176394406 | 2026-12-17 |
| [Disolución de la Unión Soviética](https://es.wikipedia.org/wiki/Disoluci%C3%B3n_de_la_Uni%C3%B3n_Sovi%C3%A9tica) | Colaboradores de Wikipedia | español | API (JSON) | CC BY-SA 4.0 | 11 | 176225431 | 2026-12-17 |
| [Tratados de Roma](https://es.wikipedia.org/wiki/Tratados_de_Roma) | Colaboradores de Wikipedia | español | API (JSON) | CC BY-SA 4.0 | 6 | 172864139 | 2026-12-17 |
| [Euro](https://es.wikipedia.org/wiki/Euro) | Colaboradores de Wikipedia | español | API (JSON) | CC BY-SA 4.0 | 24 | 176749363 | 2026-12-17 |
| [Organización Mundial del Comercio](https://es.wikipedia.org/wiki/Organizaci%C3%B3n_Mundial_del_Comercio) | Colaboradores de Wikipedia | español | API (JSON) | CC BY-SA 4.0 | 12 | 176079640 | 2026-12-17 |
| [Economía de la Unión Soviética](https://es.wikipedia.org/wiki/Econom%C3%ADa_de_la_Uni%C3%B3n_Sovi%C3%A9tica) | Colaboradores de Wikipedia | español | API (JSON) | CC BY-SA 4.0 | 56 | 175912398 | 2026-12-17 |
| [Economía de la República Popular China](https://es.wikipedia.org/wiki/Econom%C3%ADa_de_la_Rep%C3%BAblica_Popular_China) | Colaboradores de Wikipedia | español | API (JSON) | CC BY-SA 4.0 | 30 | 176389077 | 2026-12-17 |
| [Banco Central Europeo](https://es.wikipedia.org/wiki/Banco_Central_Europeo) | Colaboradores de Wikipedia | español | API (JSON) | CC BY-SA 4.0 | 13 | 176700343 | 2026-12-17 |
| [Desregulación](https://es.wikipedia.org/wiki/Desregulaci%C3%B3n) | Colaboradores de Wikipedia | español | API (JSON) | CC BY-SA 4.0 | 4 | 174325475 | 2026-12-17 |
| [Privatización](https://es.wikipedia.org/wiki/Privatizaci%C3%B3n) | Colaboradores de Wikipedia | español | API (JSON) | CC BY-SA 4.0 | 9 | 175407936 | 2026-12-17 |
| [Estado del bienestar](https://es.wikipedia.org/wiki/Estado_del_bienestar) | Colaboradores de Wikipedia | español | API (JSON) | CC BY-SA 4.0 | 21 | 176249830 | 2026-12-17 |
| [Club de París](https://es.wikipedia.org/wiki/Club_de_Par%C3%ADs) | Colaboradores de Wikipedia | español | API (JSON) | CC BY-SA 4.0 | 10 | 175401175 | 2026-12-17 |
| [Mecanismo Europeo de Estabilidad](https://es.wikipedia.org/wiki/Mecanismo_Europeo_de_Estabilidad) | Colaboradores de Wikipedia | español | API (JSON) | CC BY-SA 4.0 | 4 | 172294605 | 2026-12-17 |
| [Crisis alimentaria mundial de 2007-2008](https://es.wikipedia.org/wiki/Crisis_alimentaria_mundial_de_2007-2008) | Colaboradores de Wikipedia | español | API (JSON) | CC BY-SA 4.0 | 6 | 175564613 | 2026-12-17 |
| [Escuela de Economía de Chicago](https://es.wikipedia.org/wiki/Escuela_de_Econom%C3%ADa_de_Chicago) | Colaboradores de Wikipedia | español | API (JSON) | CC BY-SA 4.0 | 4 | 168518942 | 2026-12-17 |
| [Escuela austriaca](https://es.wikipedia.org/wiki/Escuela_austriaca) | Colaboradores de Wikipedia | español | API (JSON) | CC BY-SA 4.0 | 21 | 176208123 | 2026-12-17 |
| [Economía de la India](https://es.wikipedia.org/wiki/Econom%C3%ADa_de_la_India) | Colaboradores de Wikipedia | español | API (JSON) | CC BY-SA 4.0 | 11 | 175912261 | 2026-12-17 |
| [Comercio internacional](https://es.wikipedia.org/wiki/Comercio_internacional) | Colaboradores de Wikipedia | español | API (JSON) | CC BY-SA 4.0 | 29 | 175440982 | 2026-12-17 |
| [Banco de Pagos Internacionales](https://es.wikipedia.org/wiki/Banco_de_Pagos_Internacionales) | Colaboradores de Wikipedia | español | API (JSON) | CC BY-SA 4.0 | 9 | 176504554 | 2026-12-17 |
| [G7](https://es.wikipedia.org/wiki/G7) | Colaboradores de Wikipedia | español | API (JSON) | CC BY-SA 4.0 | 7 | 176488555 | 2026-12-17 |
| [Hiperinflación en Venezuela](https://es.wikipedia.org/wiki/Hiperinflaci%C3%B3n_en_Venezuela) | Colaboradores de Wikipedia | español | API (JSON) | CC BY-SA 4.0 | 26 | 176740795 | 2026-12-17 |
| [Organización para la Cooperación y el Desarrollo Económicos](https://es.wikipedia.org/wiki/Organizaci%C3%B3n_para_la_Cooperaci%C3%B3n_y_el_Desarrollo_Econ%C3%B3micos) | Colaboradores de Wikipedia | español | API (JSON) | CC BY-SA 4.0 | 7 | 175893504 | 2026-12-17 |
| [Basilea III](https://es.wikipedia.org/wiki/Basilea_III) | Colaboradores de Wikipedia | español | API (JSON) | CC BY-SA 4.0 | 7 | 171779570 | 2026-12-17 |
| [El capital en el siglo XXI](https://es.wikipedia.org/wiki/El_capital_en_el_siglo_XXI) | Colaboradores de Wikipedia | español | API (JSON) | CC BY-SA 4.0 | 10 | 176020802 | 2026-12-17 |
| [Desigualdad de ingreso](https://es.wikipedia.org/wiki/Desigualdad_de_ingreso) | Colaboradores de Wikipedia | español | API (JSON) | CC BY-SA 4.0 | 10 | 176720963 | 2026-12-17 |
| [Hiperinflación](https://es.wikipedia.org/wiki/Hiperinflaci%C3%B3n) | Colaboradores de Wikipedia | español | API (JSON) | CC BY-SA 4.0 | 19 | 176346280 | 2026-12-17 |
| [Deflación](https://es.wikipedia.org/wiki/Deflaci%C3%B3n) | Colaboradores de Wikipedia | español | API (JSON) | CC BY-SA 4.0 | 8 | 175674243 | 2026-12-17 |
| [Recesión](https://es.wikipedia.org/wiki/Recesi%C3%B3n) | Colaboradores de Wikipedia | español | API (JSON) | CC BY-SA 4.0 | 3 | 176454277 | 2026-12-17 |
| [Burbuja económica](https://es.wikipedia.org/wiki/Burbuja_econ%C3%B3mica) | Colaboradores de Wikipedia | español | API (JSON) | CC BY-SA 4.0 | 5 | 162939325 | 2026-12-17 |
| [Crisis financiera](https://es.wikipedia.org/wiki/Crisis_financiera) | Colaboradores de Wikipedia | español | API (JSON) | CC BY-SA 4.0 | 5 | 175566655 | 2026-12-17 |
| [Desarrollismo](https://es.wikipedia.org/wiki/Desarrollismo) | Colaboradores de Wikipedia | español | API (JSON) | CC BY-SA 4.0 | 4 | 173164532 | 2026-12-17 |
| [Crisis de los misiles de Cuba](https://es.wikipedia.org/wiki/Crisis_de_los_misiles_de_Cuba) | Colaboradores de Wikipedia | español | API (JSON) | CC BY-SA 4.0 | 13 | 176671594 | 2026-12-17 |
| [Embargo estadounidense a Cuba](https://es.wikipedia.org/wiki/Embargo_estadounidense_a_Cuba) | Colaboradores de Wikipedia | español | API (JSON) | CC BY-SA 4.0 | 28 | 176118711 | 2026-12-17 |
| [Revolución cubana](https://es.wikipedia.org/wiki/Revoluci%C3%B3n_cubana) | Colaboradores de Wikipedia | español | API (JSON) | CC BY-SA 4.0 | 27 | 176727509 | 2026-12-17 |
| [Guerra del Sinaí](https://es.wikipedia.org/wiki/Guerra_del_Sina%C3%AD) | Colaboradores de Wikipedia | español | API (JSON) | CC BY-SA 4.0 | 9 | 175563363 | 2026-12-17 |
| [Apartheid](https://es.wikipedia.org/wiki/Apartheid) | Colaboradores de Wikipedia | español | API (JSON) | CC BY-SA 4.0 | 26 | 176504974 | 2026-12-17 |
| [Partición de la India](https://es.wikipedia.org/wiki/Partici%C3%B3n_de_la_India) | Colaboradores de Wikipedia | español | API (JSON) | CC BY-SA 4.0 | 46 | 171989971 | 2026-12-17 |
| [Guerra de Corea](https://es.wikipedia.org/wiki/Guerra_de_Corea) | Colaboradores de Wikipedia | español | API (JSON) | CC BY-SA 4.0 | 23 | 176643813 | 2026-12-17 |
| [Revolución iraní](https://es.wikipedia.org/wiki/Revoluci%C3%B3n_iran%C3%AD) | Colaboradores de Wikipedia | español | API (JSON) | CC BY-SA 4.0 | 14 | 176743561 | 2026-12-17 |
| [Guerra del Golfo](https://es.wikipedia.org/wiki/Guerra_del_Golfo) | Colaboradores de Wikipedia | español | API (JSON) | CC BY-SA 4.0 | 25 | 174319486 | 2026-12-17 |
| [Corralito](https://es.wikipedia.org/wiki/Corralito) | Colaboradores de Wikipedia | español | API (JSON) | CC BY-SA 4.0 | 10 | 176238197 | 2026-12-17 |
| [Economía de Corea del Sur](https://es.wikipedia.org/wiki/Econom%C3%ADa_de_Corea_del_Sur) | Colaboradores de Wikipedia | español | API (JSON) | CC BY-SA 4.0 | 10 | 175910334 | 2026-12-17 |
