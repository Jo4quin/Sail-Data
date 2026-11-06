# Posición relativa a la pierna

Implementado en `sail_data/course_geometry.py`; el esquema inicial fue
`silver-partial-4-course`. La versión activa es `silver-partial-7-start-reference`:
resuelve mensajes históricos de control más extremo antes de indexar y aplica
[referencias estimadas elegibles a marcas puntuales](estimated_marks.md).
Además, fija el origen de la primera pierna en la largada declarada cuando
`race_start_ms` está disponible, conservando la consulta contemporánea por
separado; ver [ADR 0014](adr/0014-referencia-de-largada.md). Los
resultados de `step06` de este documento son antecedentes; consultar
[diagnóstico y corrección posterior](buoy_review.md) para interpretar sus aparentes
referencias ausentes y conflictos.
Este bloque agrega features geométricas; no predice rendimiento ni modifica las
posiciones o velocidades existentes.

## Dos funciones públicas

- `build_control_tracks(records, race_id)` ordena las posiciones de elementos de
  una regata por elemento e instante, detecta conflictos y conserva referencias.
- `add_course_features(records, route, control_tracks, max_control_age_ms=10000)`
  resuelve los dos controles de la pierna a la hora de cada observación del barco
  y agrega medidas en metros y proporciones. Ninguna modifica sus entradas.

La integración lee `control_positions.csv.gz` por regata para evitar cargar sus
1.818.849 filas simultáneamente. Telemetría y controles deben venir en bloques
contiguos, en el orden de `races.csv`; el histórico inspeccionado cumple ese orden.
Un bloque faltante de controles produce features faltantes para esa regata; no
se toman posiciones de otra. Un archivo inexistente, esquema inválido, timestamp
ilegible, identidad desconocida u orden de bloques incompatible detiene la
ejecución con error, sin publicar un informe de éxito. En una ejecución completa
también se validan los bloques de controles posteriores al último de telemetría.

## Qué posiciones definen la cancha

1. La pierna sigue siendo la confirmada por pasos consecutivos, con origen
   `sequence=leg_index` y destino `sequence=leg_index+1`. Se incluyen `race_id`
   y `route_id` para que visitas repetidas al mismo control no se confundan.
2. `positioned_item_ids` en `routes.csv` identifica los elementos físicos.
   Se busca por `(race_id, positioned_item_id)`, no por el `control_id` asociado
   a la posición: un mismo elemento puede formar parte de Start y Finish.
3. Para cada elemento se usa la última medición cuyo tiempo es menor o igual
   al del barco. No se interpola ni se usa una posición futura de la boya.
4. La antigüedad máxima inicial es 10 segundos, inclusive, configurable mediante
   `--max-control-age-ms`. No se prolonga indefinidamente una posición ni se
   supone que una boya está fija. Es un parámetro experimental de disponibilidad,
   no una garantía de exactitud del GPS de la boya.
5. Una coordenada ilegible, no finita o fuera de WGS84 queda inutilizable.
   Si la última medición es inválida o conflictiva, no se salta hacia atrás para
   ocultarla. Los duplicados con las mismas coordenadas comparten posición y
   conservan todas sus referencias; coordenadas distintas dejan un conflicto.
6. Un control con un elemento es una boya; con dos se usa el punto medio de ambos,
   como acordó el entrenador. Se conservan los extremos. Si falta uno, no se
   convierte la puerta en una sola boya. Cero, más de dos elementos o identificadores
   repetidos se marcan como geometría no soportada.

Inspección de soporte temporal: entre mediciones únicas ordenadas de elementos,
la mediana fue 3 s y P95/P99 fueron 5 s; 10.592 de 1.638.412 intervalos excedieron
10 s. Esta evidencia fundamenta un margen inicial acotado, que se debe revisar
con la cobertura y las situaciones concretas, sin borrar registros del barco.
La deduplicación previa de telemetría no implica ausencia de conflictos en esta
otra tabla: se encontraron 179.794 filas adicionales con clave elemento/tiempo
repetida. Los conteos de claves conflictivas se calculan separadamente.

## Plano local y fórmulas

Se reutiliza la distancia y el rumbo esféricos existentes, con radio
6.371.008,8 m. El primer elemento del control de origen es el centro de una
proyección azimutal equidistante: `x = distancia × sin(rumbo)` hacia el este y
`y = distancia × cos(rumbo)` hacia el norte. Todos los elementos y el barco se
proyectan en ese mismo plano. Es una aproximación local esférica, no una medición
geodésica elipsoidal de precisión; las distancias entre puntos proyectados no son
en general distancias exactas sobre WGS84. El cruce de ±180° usa el arco corto.

Sean A y B los centros de los controles proyectados, P el barco y L la distancia
entre A y B. Para líneas/puertas, A y B son el promedio de sus extremos en ese plano.

| Columna | Definición |
| --- | --- |
| `leg_length_m` | L, longitud del eje entre centros de controles |
| `leg_along_m` | `dot(P−A, B−A) / L`, avance proyectado en metros |
| `leg_progress` | `leg_along_m / L`, avance relativo |
| `leg_cross_m` | `cross(B−A, P−A) / L`, separación lateral en metros |
| `leg_lateral_ratio` | `leg_cross_m / L`, separación lateral relativa |
| `next_control_center_distance_m` | Distancia en el plano al centro B |
| `next_control_center_distance_ratio` | Distancia al centro / L |
| `next_control_distance_m` | Distancia mínima a la boya o al segmento finito entre extremos del destino |
| `next_control_distance_ratio` | Distancia al control / L |

Signo lateral: positivo a la izquierda mirando de A hacia B; negativo a la derecha.
Por ejemplo, 300 m de avance en un eje de 600 m y 600 m en uno de 1.200 m dan
ambos `leg_progress=0.5`. Estar 60 m a la izquierda en el primero da
`leg_lateral_ratio=0.1`.

No se limita el avance a `[0,1]` ni la separación lateral a un rango artificial:
pueden existir barcos detrás del origen o más allá del destino. Tampoco se
confunde avance proyectado con fracción de distancia navegada, ranking, layline
o porcentaje de regata completado. Una longitud menor que `1e-8` m se trata como
cero numérico y no se divide por ella. No se aplican umbrales tácticos.

Se usa `latitude_clean`/`longitude_clean`; si la posición fue reconstruida se
conserva `geometry_uses_reconstructed_position=True`, junto con los flags GPS
existentes. El origen y destino se actualizan con sus mediciones: la longitud
del eje puede variar dentro de una pierna. No suavizamos las boyas ni validamos
todavía sus posibles saltos GPS; una feature disponible no certifica su exactitud.

## Calidad y trazabilidad

`geometry_status` distingue `available`, `no_assigned_leg`,
`unavailable_control_geometry`, `missing_route_control`, `invalid_boat_position`
y `zero_length_leg`. Cuando no se puede calcular, las features numéricas quedan
nulas y la observación se conserva.
`available` significa calculable con las comprobaciones actuales, no cancha
validada: todavía pueden existir desplazamientos erróneos de boyas o ejes
demasiado cortos para representar una pierna real.

`geometry_origin_status` y `geometry_destination_status` explican el problema
por control: ausencia de posición previa, antigüedad, conflicto, coordenada inválida
o estructura no soportada. Si hay varios problemas se separan por `+`.

`geometry_origin_points` y `geometry_destination_points` guardan las coordenadas
WGS84 usadas, en el orden de elementos del recorrido. Las listas
`geometry_*_source_records` remiten a registros de **control_positions.csv.gz**,
con cabecera en registro 1. Las referencias de recorrido y pasos ya existentes
siguen disponibles. `geometry_*_age_s` informa la antigüedad máxima de los elementos
seleccionados de cada control. En casos fallidos puede existir referencia/antigüedad
sin una coordenada utilizable, para permitir revisar la causa.

El informe agrega conteos de geometría por barco/regata y calidad de las posiciones
de controles por regata, además de su hash y el del módulo nuevo. No confundir
filas de competidores afectadas con claves duplicadas de boyas. Las posiciones de
boyas no usan futuro, pero **la asignación de piernas y la limpieza previa siguen
siendo retrospectivas**; estas features no están declaradas aptas para predicción
en vivo.

## Ejecutar y verificar

```powershell
.\.venv\Scripts\python.exe -m sail_data.pipeline output/dataset/tractrac_raw_optimist_history output/silver/mi-cancha-subset --max-races 2 --max-control-age-ms 10000
.\.venv\Scripts\python.exe -m pytest
.\.venv\Scripts\python.exe -m ruff check sail_data tests
.\.venv\Scripts\python.exe -m ruff format --check sail_data tests
```

Omitir `--max-races` para exportar las 100 regatas a una carpeta nueva. Las salidas
se consultan en `telemetry.csv.gz` y `report.json`; quedan fuera de Git. El esquema
actual requiere `control_positions.csv.gz`, además de las entradas anteriores.

Los tests incluyen escala y rotación de cancha, signo lateral, avance fuera de
`[0,1]`, cruce de antimeridiano, puertas, distancia al segmento finito, boyas
móviles, límite temporal inclusivo, ausencia de posiciones futuras, duplicados
idénticos/conflictivos, coordenadas inválidas, visitas repetidas, falta de media
puerta y falta de controles de una regata. Se ejecutan mediante la CI existente.

## Resultados de este bloque

La exportación `output/silver/step06-course-subset` procesó dos regatas completas:
173.619 filas de entrada; 137.636 conservadas; 35.983 excluidas por el recorte
de prelargada existente. Entre las 82.072 filas con pierna asignada, 81.719
(99,57 %) tienen geometría; 353 no disponen de posiciones de controles recientes.
Otras 55.564 filas no tienen pierna asignada y conservan su motivo anterior.

Se compararon las 137.636 filas con `step05-units-subset`: todas las columnas
anteriores son idénticas y el archivo de exclusiones también. Se verificaron
antigüedades, valores finitos y que la distancia al segmento no exceda la distancia
a su centro. Los avances fuera de `[0,1]` se conservaron para revisión.

Ejemplo de calidad pendiente: en la regata
`6258aa40-7b55-013f-6a2f-04421a259aad`, pierna 1, el registro de competidor
122.966 usa posiciones de controles 15.031 y 15.027 y produce un eje de 29,20 m.
Su avance relativo es 3,90. Es un resultado de las coordenadas y pasos disponibles,
no una validación de que esa fuera la cancha correcta. Los extremos del subconjunto
se guardaron en `geometry_extremes.json` junto a la salida, con referencias para
revisarlos. La limpieza de boyas y la consistencia entre geometría y pasos quedan
pendientes; no se reinterpretan esos ratios automáticamente como errores del barco.

La exportación del subconjunto precedió al añadido de una comprobación de bloques
de controles sobrantes al final de ejecuciones completas; su hash de pipeline
registra esa versión. El cambio no afecta a los cálculos ni a la selección del
subconjunto. La auditoría histórica posterior usa el código con esa comprobación.

La auditoría posterior ejecutó `process_race` y las funciones nuevas sobre las
**100 regatas**, sin exportar una segunda tabla silver completa. El auxiliar local
fue `python -m tmp.course_audit`; el resultado está en
`output/diagnostics/step06-course-history/report.json`, con hashes de fuentes y
código, parámetros, conteos por barco/regata y rangos. Duración: 592,46 s.
El auxiliar y el informe quedan fuera de Git; el CLI documentado permite repetir
el procesamiento completo y además exportar sus filas.

| Medida del histórico | Conteo |
| --- | ---: |
| Filas de telemetría de entrada | 9.528.955 |
| Filas conservadas | 7.787.073 |
| Filas excluidas por reglas anteriores | 1.741.882 |
| Filas con pierna asignada | 5.618.277 |
| Filas con geometría calculable | 2.144.845 |
| Filas con pierna pero controles no disponibles | 3.473.424 |
| Filas con eje de longitud numéricamente cero | 8 |
| Filas sin pierna asignada | 2.168.796 |
| Regatas con alguna geometría calculable | 51 de 100 |

La cobertura es 38,18 % de las filas con pierna asignada. Predominan las posiciones
de controles sin referencia previa disponible; el reporte distingue ese estado
de la antigüedad excesiva por control de origen y destino. La inspección encontró
identificadores del recorrido ausentes de la tabla de posiciones. No se intentó
resolverlos por nombre ni trasladar coordenadas entre regatas.

Se indexaron 1.818.849 posiciones de elementos: 179.794 filas adicionales con clave
repetida, 179.735 claves con coordenadas conflictivas y ninguna coordenada fuera
de rango/no finita. Esos conteos pertenecen a los controles, no a los competidores.

**Calidad pendiente:** entre los resultados calculables, la longitud mínima de
eje es 0,09074 m y la máxima 3.866,34 m; el avance llega a −18.235,69 y 8.960,34,
y la separación lateral relativa a alrededor de ±22.330. No son métricas tácticas
validadas. Hacen falta revisar la geometría reportada y acordar reglas para
controlar ejes casi coincidentes, movimientos de boyas y coherencia con pasos.
No se eligió un mínimo arbitrario de longitud ni se recortaron los cocientes.

Todos los conteos anteriores de limpieza coinciden con la auditoría GPS de
`step04`; también coinciden los hashes de las fuentes comunes. El procesamiento
verificó que los archivos fuente no cambiaran durante la ejecución y se comprobaron
los hashes del código al terminar. La suite final tiene **117 tests aprobados**;
Ruff y formato pasan en `sail_data` y `tests`. No se ejecutó CI remota. Se exportaron
dos regatas y se auditaron las 100; la exportación silver completa con este esquema
queda pendiente. No se hicieron commits ni pushes.
