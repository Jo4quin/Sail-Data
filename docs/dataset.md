# Dataset de telemetría de regatas

## Origen y método de obtención

La fuente es el historial público de replays del [visor de TracTrac](https://live.tractrac.com/).
Se realizó una extracción automatizada, que puede describirse como scraping del
catálogo y descarga de los recursos del visor:

1. Enumerar las páginas `https://live.tractrac.com/rest-api/events_1.json`,
   `events_2.json`, etc., hasta terminar el catálogo.
2. Consultar las configuraciones de los eventos y seleccionar regatas de Optimist.
3. Descargar las configuraciones JSON y los archivos de tracking `.mtb`.
4. Decodificar esos archivos utilizando el worker JavaScript del visor.
5. Convertir los registros a tablas CSV y comprimir las tablas de posiciones con gzip.

No se capturaron posiciones leyendo imágenes ni reproduciendo el video cuadro
por cuadro. Los endpoints usados por el visor no constituyen una API oficial
documentada y pueden cambiar. La extracción depende también de una versión
específica del decodificador: cambios en el worker pueden requerir adaptar el código.

## Versión activa y exclusión manual

Desde el 29/10/2026, `output/dataset/tractrac_raw_optimist_history` contiene la
versión **`optimist-history-99-2026-10-29`**, con **99 regatas** y **9.328.148
posiciones de competidores**. Los comandos habituales usan esta carpeta.

Por decisión explícita del entrenador, tras revisar el caso, se excluyó únicamente:

- Regata: **II Memorial JM Calzado Puertas (Optimist)**, del **03/08/2025**.
- `race_id`: `6e95ad60-5033-013e-50a7-04421a259aad`.
- Motivo: datos de referencias del recorrido y pasos cuya coherencia no resultó
  suficiente para conservar esta regata en el conjunto de análisis. No se afirma
  una causa física confirmada ni se establece un umbral para otras regatas.
- Alcance: todas sus filas en telemetría, posiciones de controles, regatas,
  barcos, clases, recorridos, pasos, selección e inventario. Se retiraron **200.807
  posiciones de competidores**. La selección se hizo por UUID, nunca por nombre
  de campeonato; todas las filas de las demás regatas conservan valores y orden.

La extracción original, sin modificar, queda como respaldo en
`output/dataset/tractrac_raw_optimist_history_original_100`. El manifiesto activo
registra la versión padre y la exclusión; `exclusion_report.json` contiene
conteos por tabla, hashes y verificaciones de conservación. Se regeneró el
informe estructural de calidad para la selección de 99 regatas.

Los informes y salidas silver generados con 100 regatas siguen perteneciendo a
la versión anterior: deben regenerarse para analizar esta nueva selección.
Los números de fila cambian al filtrar; no combinar `source_record` entre
versiones sin comprobar sus hashes. Una nueva extracción también debe aplicar
esta exclusión por UUID antes de utilizarse como dataset activo.

## Cobertura de la extracción histórica original

Los siguientes valores describen la extracción histórica del **13 de octubre de
2026**, según sus manifiestos e informes guardados; no garantizan el resultado
de una nueva extracción:

| Propiedad | Valor |
| --- | --- |
| Regatas seleccionadas originalmente | 100 |
| Identificadores de evento/campeonato | 23 |
| Fechas de las regatas | 29/07/2011 a 16/08/2026 |
| Posiciones de competidores tras deduplicar | 9.528.955 |
| Participaciones barco-regata | 6.298 |
| Posiciones de boyas y otros elementos | 1.818.849 |
| Filas de pasos por controles en el CSV | 30.493 |

También existe una muestra anterior de 16 regatas, con 1.338.440 posiciones,
utilizada en la POC. Sus resultados no representan una ejecución sobre las 100
regatas del histórico.

La selección del histórico exigió al menos seis competidores Optimist con
telemetría, dos controles de recorrido y dos elementos de mapa. Se recorrieron
candidatas de forma balanceada entre eventos hasta reunir 100 regatas válidas.
Diez candidatas fueron rechazadas; el manifiesto registra los motivos. Esta es
una muestra condicionada por disponibilidad y esos filtros, no una muestra
aleatoria de todas las regatas de Optimist.

## Archivos y claves

| Archivo | Contenido |
| --- | --- |
| `telemetry.csv.gz` | Una fila por posición de un competidor. |
| `control_positions.csv.gz` | Posiciones de boyas y otros elementos del recorrido. |
| `races.csv` | Metadatos de las regatas y URLs de origen. |
| `boats.csv` | Competidores por regata. |
| `classes.csv` | Clases declaradas por regata. |
| `routes.csv` | Secuencia de controles del recorrido. |
| `control_passings.csv` | Instantes de paso por controles informados por TracTrac. |
| `selected_races.csv` | Regatas incluidas, conteos y tamaños de origen. |
| `inventory.csv` | Inventario utilizado para seleccionar candidatas. |
| `manifest.json` | Parámetros, fecha de extracción, totales y rechazos. |
| `data_dictionary.csv` | Definiciones, tipos y unidades de las columnas. |
| `quality_report.json` | Comprobaciones automáticas de integridad. |

La clave esperada de la telemetría es
`(race_id, competitor_id, timestamp_unix_ms)`. Los competidores se relacionan con
`boats.csv` mediante `(race_id, competitor_id)`; `competitor_id` no debe suponerse
único entre regatas.

Corrección de interpretación detectada el 28/10/2026: en `control_positions.csv.gz`,
el campo histórico `positioned_item_id` puede contener el UUID del elemento o el
del control. En este último caso `decoder_aux_value` distingue el extremo 0/1.
Silver resuelve esa identidad contra el recorrido conservando los campos crudos;
ver [evidencias y reglas](buoy_review.md). La clave de posiciones de controles no
debe deducirse solo del nombre histórico de esa columna.

Los timestamps incluyen UTC y milisegundos Unix. Las coordenadas son latitud y
longitud WGS84 en grados decimales. `speed_kmh` conserva la velocidad en km/h y
`course_over_ground_deg` conserva el rumbo original, que puede tener signo.
`m_raw` es un campo opaco cuya interpretación no está establecida.

## Capas de procesamiento

| Capa | Contenido previsto |
| --- | --- |
| Bronze | Recursos originales y tablas decodificadas conservando los valores de origen. |
| Silver | Telemetría depurada, unidades y rumbos normalizados y reglas de calidad explícitas. |
| Gold | Tablas para analizar maniobras, ganancias/pérdidas y variables del modelo. |

El histórico llamado `raw` es una base decodificada cercana a bronze, pero ya
se eliminaron 215 claves duplicadas conservando la primera fila. No es una copia
intacta del origen. En nuevas ejecuciones conviene conservar la descarga bronze
y deduplicar sobre una copia de trabajo para silver.

La fuente no incluye métricas tácticas precalculadas: asignación de piernas por
posición, ranking, distancia al líder, ganancias/pérdidas, etiquetas de maniobras
ni targets futuros. Esas definiciones pertenecen al código analítico del proyecto.

## Cómo obtener los datos

### Copia de la extracción histórica

Para reproducir la POC ya se puede generar y entregar un paquete de dos regatas
completas mediante `frontend/scripts/data_bundle.py`. Su checksum está en
`frontend/config/reproduction-bundle.json`; consultar la
[guía de reproducción](../frontend/docs/ARRANQUE_LIMPIO.md). El mismo empaquetador
admite `--all` para las 99 regatas. El paquete se distribuye por separado del
código y todavía no tiene una ubicación remota publicada. No hace falta el
decodificador del visor para consumir estos paquetes de entradas ya extraídas.

El dataset completo no forma parte de los archivos versionados de Sail-Data.
Está pendiente definir una ubicación compartida para el equipo y publicar su
identificador de versión y checksums. Hasta entonces no hay un enlace de
descarga documentado. Una nueva extracción no reemplaza una copia exacta de la
muestra histórica.

### Nueva extracción desde TracTrac

Ejecutar desde la raíz de Sail-Data. Se necesita acceso a Internet, Node.js
(recomendado: 22 o posterior) y Python 3. Los scripts de extracción y validación
usan las bibliotecas estándar, sin requerir pandas ni npm install.

Archivos necesarios:

- [`build_raw_dataset.mjs`](../scripts/tractrac_dataset/build_raw_dataset.mjs): catálogo, selección y generación de tablas.
- [`decode_one.mjs`](../scripts/tractrac_dataset/decode_one.mjs): decodificación de una regata.
- `scripts/tractrac_dataset/MultipleDataReader.worker.js`: dependencia del visor utilizada por el decodificador.
- [`deduplicate_telemetry.py`](../scripts/tractrac_dataset/deduplicate_telemetry.py): deduplicación de la tabla principal.
- [`validate_raw_dataset.py`](../scripts/tractrac_dataset/validate_raw_dataset.py): informe de calidad y diccionario.

El worker proviene del visor de TracTrac; no debe presentarse como código propio.
Su procedencia y condiciones de redistribución deben quedar resueltas antes de
publicarlo como parte del repositorio. Sin una copia compatible, la extracción
no funciona.

Primero comprobar los requisitos:

```powershell
node --version
python --version
Test-Path scripts/tractrac_dataset/MultipleDataReader.worker.js
```

El último comando debe devolver `True`. Elegir una carpeta de salida nueva para
no sobrescribir una versión existente. Por ejemplo:

```powershell
node scripts/tractrac_dataset/build_raw_dataset.mjs --target-races 100 --event-pattern optimist --class-pattern optimist --min-boats 6 --output output/dataset/bronze_optimist_nueva --cache tmp/tractrac_optimist_nueva_cache
```

El proceso conserva recursos intermedios en la caché y genera las tablas y
`manifest.json` en la salida. Revisar `selection.successful_races` y `failures`:
solicitar 100 regatas no garantiza obtenerlas. El script termina con código 2 si
no alcanza el objetivo.

Para reproducir la preparación del histórico sin alterar la descarga bronze,
crear una copia y deduplicarla:

```powershell
Copy-Item -LiteralPath output/dataset/bronze_optimist_nueva -Destination output/dataset/optimist_nueva_deduplicada -Recurse
python scripts/tractrac_dataset/deduplicate_telemetry.py output/dataset/optimist_nueva_deduplicada
python scripts/tractrac_dataset/validate_raw_dataset.py output/dataset/optimist_nueva_deduplicada
```

La carpeta de destino también debe ser nueva. La copia deduplicada todavía
requiere la limpieza analítica para constituir silver. Revisar
`quality_report.json` y el diccionario generado antes de consumir las tablas.
No ejecutar la deduplicación sobre la única copia de una versión histórica.

El catálogo cambia con el tiempo y el comando selecciona candidatas disponibles
al momento de ejecutarse. Para repetir exactamente un experimento se debe
conservar la versión de datos, su manifiesto, checksums, parámetros y commit de
código; volver a scrapear no garantiza los mismos registros.

## Calidad y limitaciones conocidas

- El informe histórico registra una velocidad máxima de 1.243,8 km/h y rumbos
  negativos. La validación estructural no significa que las mediciones sean
  físicamente correctas; la limpieza debe aplicar reglas explícitas.
- El manifiesto histórico declara 30.501 pasos por controles, mientras que el
  CSV contiene 30.493 filas. Esa diferencia está pendiente de reconciliar.
- No hay medición confiable de viento en estas tablas. Un viento estimado a
  partir de la flota debe identificarse como una variable derivada.
- Los umbrales de limpieza diseñados para Optimist deben revisarse antes de
  aplicarlos a otras clases.

## Acceso y distribución

El uso previsto del dataset es académico. Que los recursos sean accesibles desde
un visor público no acredita una licencia de redistribución. La documentación
de la extracción original indica que esa licencia no fue verificada.

Para la corrección académica, el repositorio privado incluye únicamente el
[paquete de dos regatas de la POC](../data/poc/sail-data-poc-v1.zip) junto con su
[SHA-256](../data/poc/sail-data-poc-v1.sha256). El histórico completo, las cachés,
las sesiones y otros resultados regenerables quedan fuera de Git. La muestra
sintética se usa para pruebas independientes de los datos reales.
