# Procesamiento integrado: silver parcial

Actualizado: 2026-11-05. Versión activa de esquema: `silver-partial-7-start-reference`.
El origen de la pierna 0 se consulta en la señal de largada, conservando la
geometría reportada posteriormente por separado; ver [ADR 0014](adr/0014-referencia-de-largada.md).
La sección de ejecución de `step03` al final conserva los resultados históricos
de `silver-partial-1`, que usaba la regla de flota; no describe la limpieza actual.

## Qué hace este bloque

Se agregaron dos funciones en `sail_data/pipeline.py`:

- `process_race`: conecta preparación temporal, exclusión de participaciones,
  recorte de prelargada, asignación de piernas, revisión GPS y
  reconstrucción. Devuelve posiciones conservadas, excluidas y conteos por barco.
- `run_pipeline`: lee bronze por regata, incorpora referencias CSV, llama a la
  primera función y escribe las tablas e informe en una carpeta nueva.

Son pasos reutilizables del procesamiento, no scripts de exploración. El módulo
se ejecuta desde la raíz con Python 3.12 o posterior, sin dependencias adicionales:

```powershell
.\.venv\Scripts\python.exe -m sail_data.pipeline output/dataset/tractrac_raw_optimist_history output/silver/nueva-ejecucion --max-races 2 --gps-percentile 0.95 --gps-return-ratio 0.1
```

Omitir `--max-races` para procesar todo. La selección limitada utiliza los
primeros bloques completos de regata del archivo, no una muestra aleatoria.
Si una regata reaparece posteriormente, la ejecución falla: no se pierde una
parte del barco ni se fragmenta su comparación. No se sobrescribe una salida
existente ni se permiten salidas dentro de bronze.

## Orden y reglas

1. Agrupar por barco dentro de cada regata, conservando número de registro CSV.
2. Leer la largada declarada, con zona explícita y precisión de milisegundos.
   Si falta o no es interpretable, separar toda la regata con motivo
   `missing_race_start` o `invalid_race_start`. No usar el inicio del tracking.
3. Ordenar la trayectoria completa y aplicar la exclusión por huecos de más
   de 20 horas acordada. No eliminar al competidor de otras regatas.
4. Conservar desde largada menos 30 segundos, inclusive. Separar las filas
   anteriores con `before_prestart_window`. Reiniciar el intervalo de la primera
   fila conservada: ninguna diferencia depende de una fila recortada.
5. Asignar piernas a intervalos confirmados entre dos controles consecutivos.
6. Calcular distancia, velocidad y rumbo GPS entre posiciones originales del
   mismo barco, sin atravesar huecos mayores a 10 segundos o coordenadas inválidas.
7. Revisar candidatos por percentil y buscar saltos aislados con regreso.
   Reconstruir solo las coordenadas que cumplan las condiciones geométricas y
   estadísticas documentadas en [gps.md](gps.md), conservando el original.
8. Recalcular la velocidad GPS en los dos intervalos afectados por la coordenada
   reconstruida. Esos intervalos usan `speed_quality=gps_recomputed`.
   Las velocidades originales altas sin ese patrón se conservan. Para velocidades
   faltantes o inválidas siguen vigentes los apoyos temporales hasta 10 segundos.
9. Agregar unidades y formatos uniformes, conservando originales y calidad:
   UTC con milisegundos, velocidad tratada y GPS en m/s y nudos, intervalos en
   segundos y rumbo reportado módulo 360. Ver [normalización](normalization.md).
10. Estimar referencias por control/visita con los pasos válidos de la flota ya
    limpiada; calificar soporte, dispersión y estabilidad temporal. Resolver los
    controles de cada pierna mediante posiciones de sus elementos
    en el tiempo; agregar avance, separación lateral y distancias en metros y
    proporciones. Ver [geometría de cancha](course_geometry.md). Se incorpora
    `control_positions.csv.gz` como entrada obligatoria, con hash y referencias.
    Ambas tablas de posiciones deben seguir el orden de regatas en `races.csv`;
    bloques ausentes de controles producen flags y no eliminan filas de barcos.
    Antes de indexar, se resuelven las identidades directas de elementos y las
    históricas de control más índice de extremo; ver [diagnóstico de boyas](buoy_review.md).
    Para marcas puntuales, usar una referencia elegible si el reporte falta o
    discrepa claramente; conservar los extremos de líneas/puertas y registrar
    geometría reportada/utilizada por separado. Ver [reglas de selección](estimated_marks.md).

Los duplicados de telemetría y timestamps ilegibles aún causan un error explícito;
no hay una resolución automática de conflictos en esta versión. En el histórico
disponible, la inspección previa no encontró esos casos. Una falla deja archivos
`.partial` sin informe final; no deben consumirse como una ejecución completada.

## Piernas y nuevas columnas

`routes.csv` aporta el orden de controles y `control_passings.csv` los instantes
de paso de cada barco. La asignación usa la secuencia, no solo la marca, para
soportar visitas repetidas. Requiere coincidencia entre control y secuencia,
secuencia sin duplicados y tiempos estrictamente crecientes.

Se asigna una pierna en el intervalo `[paso_origen, paso_destino)`. En el instante
exacto del siguiente paso empieza la siguiente pierna. Si falta un paso intermedio
no se salta una pierna; si falta el último no se prolonga la anterior indefinidamente.
Los tiempos inconsistentes deshabilitan la asignación para esa participación,
conservando sus posiciones y los motivos. No se reconstruyen pasos por controles.

| Columna | Significado y unidad | Disponibilidad |
| --- | --- | --- |
| `seconds_from_start` | `(timestamp_ms - largada_declarada_ms) / 1000`, segundos | Usa la largada declarada disponible en la fuente |
| `leg_index` | Índice base cero del control de origen en el recorrido | Solo con dos pasos consecutivos confirmados |
| `next_control_id` | Control de destino de esa pierna | Solo con pierna asignada |
| `leg_start_timestamp_ms` | Paso por el control de origen, Unix ms | Fuente `control_passings.csv` |
| `leg_end_timestamp_ms` | Paso por el control de destino, Unix ms | Información posterior al instante de la fila |
| `leg_elapsed_s` | `(timestamp_ms - leg_start_timestamp_ms) / 1000`, segundos | Condicionado a la asignación retrospectiva |
| `leg_passing_source_records` | Dos registros CSV que sustentan el intervalo | Referencias a `control_passings.csv` |
| `leg_route_source_records` | Dos registros de la secuencia del recorrido | Referencias a `routes.csv` |

`leg_status` distingue `assigned`, `before_first_passing`, `after_last_control`,
`missing_passings`, `missing_next_passing` e `invalid_passings`. Los dos primeros
estados sin pierna temporal (antes del primer paso y después del último control)
no implican por sí solos datos malos. No equivalen automáticamente a una fase
oficial: la largada declarada y el paso individual por Start son instantes distintos.

Toda la asignación es **retrospectiva**, porque valida los pasos del barco y
confirma el destino posterior. También lo es la revisión de GPS, porque usa el
regreso posterior y percentiles de la trayectoria completa. `speed_uses_future_data` indica si la
reconstrucción de velocidad usa un apoyo posterior; un `False` no convierte
todo el procesamiento en apto para predicción en vivo. `processing_mode` y
`leg_assignment_mode` conservan esta distinción explícita.

## Salidas y trazabilidad

- `telemetry.csv.gz`: campos originales y derivados, una fila por observación
  retenida, agrupada por regata y barco, ordenada temporalmente dentro del barco.
  Los nulos se escriben como celdas vacías; listas y motivos múltiples como JSON.
- `excluded.csv.gz`: campos originales, `source_record` y `exclusion_reason`
  para cada fila separada. Permite revisar lo excluido sin perder el original.
- `report.json`: parámetros, manifiesto de origen, conteos por regata y barco,
  hashes SHA-256 de entradas, módulos ejecutados y salidas, y columnas de cada tabla.

En ambas tablas `source_record` identifica el registro de `telemetry.csv.gz`
original (encabezado = 1), no una línea física ni el índice del archivo de salida.
Los hashes de las entradas se verifican antes y después. La compresión usa
mtime cero y no incorpora el nombre del archivo: mismos datos, código y parámetros
producen los mismos bytes. Los tests verifican también esta reproducibilidad.
Un dataset sin filas conservadas o excluidas produce una tabla con encabezados.

La tabla conservada no significa que todas sus mediciones estén verificadas:
las velocidades sin evidencia de salto aislado se mantienen, aunque pueden
presentar otras inconsistencias que requieren revisión. Las velocidades faltantes
o inválidas no reconstruibles conservan su original y tienen velocidad tratada
nula. Los conteos de candidatos, intervalos afectados, disponibles y excluidos son
conceptos diferentes; una velocidad nula no elimina por sí sola toda la posición.

## Alcance pendiente

Esta es una primera salida integrada, no el módulo completo de feature engineering.
Ya se derivan distancias, velocidades y rumbos GPS, y se reconstruyen saltos
aislados bajo una regla explícita. También están implementadas unidades uniformes
y geometría/distancia/progreso relativos a la pierna. Faltan cambios de velocidad/rumbo,
reconstrucción de otros patrones de ruido o faltantes de posición y revisión de
inconsistencias en las posiciones/referencias de controles. Tampoco se agregaron
rankings, ganancias, maniobras ni modelos.
El número de vela/clase visible y la cobertura temporal real de prelargada por
barco todavía requieren integración. No se modificaron ni reutilizaron recursos
del repositorio anterior.

## Ejecución histórica de step03 (regla de flota, sustituida)

Se ejecutó primero sobre dos regatas completas y luego sobre las 100:

```powershell
.\.venv\Scripts\python.exe -m sail_data.pipeline output/dataset/tractrac_raw_optimist_history output/silver/step03-subset --max-races 2
.\.venv\Scripts\python.exe -m sail_data.pipeline output/dataset/tractrac_raw_optimist_history output/silver/step03-history
```

Entorno: Windows, Python 3.15.2, pytest 9.2.0 y Ruff 0.17.3. Pasan los 64 tests
y las comprobaciones de Ruff sobre `sail_data` y `tests`. No se ejecutó CI remoto.
Los tests nuevos cubren el flujo integrado, el corte inclusivo de prelargada,
largada faltante o inválida sin sustitución, exclusión por hueco largo, trazabilidad,
contabilidad de filas, tablas vacías legibles, protección de entradas y salidas
y reproducibilidad byte a byte de CSV/gzip e informe.

El subconjunto terminó en 9,37 s. Se reabrieron ambas tablas y se verificó que
cada uno de sus 173.619 registros de origen aparece exactamente una vez, conservado
o excluido. La corrida completa terminó en 744,59 s (12 min 25 s aproximadamente).
Las entradas usadas conservaron sus SHA-256. Los conteos del informe concilian
globalmente y por cada una de las 100 regatas.

| Resultado | Histórico completo |
| --- | ---: |
| Filas de entrada | 9.528.955 |
| Filas conservadas | 7.787.073 |
| Anteriores a largada menos 30 s, separadas | 1.737.068 |
| Filas de participaciones con huecos >20 h, separadas | 4.814 |
| Posiciones con pierna asignada | 5.618.277 |
| Posiciones evaluables por la regla de velocidad | 5.495.809 |
| Velocidades marcadas sospechosas | 52.573 |
| Velocidades reconstruidas | 39.689 |
| Velocidades tratadas no disponibles por apoyos separados >10 s | 12.884 |

Las 4.814 filas separadas por hueco largo corresponden a las mismas cuatro
participaciones identificadas en el ensayo previo. No se eliminaron de bronze.
Las reconstrucciones son 13.486 interpolaciones con apoyos separados hasta 5 s,
26.195 con separación mayor a 5 y hasta 10 s, y 8 copias acotadas en extremos.
No hubo largadas faltantes ni inválidas en este histórico.

Cobertura de piernas entre las 7.787.073 posiciones conservadas:

| Estado | Filas |
| --- | ---: |
| Pierna asignada | 5.618.277 |
| Después del último control | 1.595.661 |
| Antes del primer paso individual registrado | 237.346 |
| Sin pasos por controles | 145.289 |
| Sin siguiente paso que permita confirmar la pierna | 178.085 |
| Pasos inconsistentes | 12.415 |

Los pasos inconsistentes afectan 15 participaciones. No se borraron sus posiciones.
No todas las filas sin pierna son errores: muchas están antes o después del
recorrido registrado. Entre las posiciones con pierna, 115.731 no tienen tres
barcos comparables simultáneos y 6.737 tienen mediana cero; no se aplica el umbral.

### Resultado del delta del 50 %: todavía experimental

El detector marca el **0,9566 % de las posiciones evaluables**, pero la proporción
varía mucho por regata. Hay marcas en 99 regatas y 4.437 participaciones; un
porcentaje bajo de posiciones no equivale a pocos barcos afectados.

La mayor proporción es **24,402 %** (5.798 de 23.760 evaluables), en
`II Memorial JM Calzado Puertas(Optimist)`, regata
`6e95ad60-5033-013e-50a7-04421a259aad`. Las siguientes son 5,050 % en Yellow Race 6
y 4,255 % en Blue Race 6 del Campeonato de España Optimist 2026.

Ejemplo revisado de la primera: registro de origen 712376, competidor
`d2ba5f00-5034-013e-50fe-04421a259aad`, 2025-08-03 13:44:24 UTC, pierna 0.
Velocidad original 0,1 km/h; mediana de seis barcos 0,05 km/h; límite 0,075 km/h.
Cumple la regla porcentual, pero eso no demuestra un error físico. La salida
experimental la reconstruyó a 0 km/h con apoyos originales; el valor original
y sus referencias siguen disponibles para revisar y regenerar.

El porcentaje por sí solo es muy sensible cerca de cero. No se aprobó un piso
absoluto ni se cambió la regla. Queda pendiente contrastar con desplazamiento
GPS y el criterio del entrenador antes de adoptar estos reemplazos como verdad
para análisis o entrenamiento. El usuario solicitó una explicación de esta
limitación; no eligió una política alternativa.

Las salidas locales pesan aproximadamente 482 MB para telemetría comprimida,
56 MB para exclusiones y 4,4 MB para el informe. Se mantienen fuera de Git.
No se hicieron commits ni pushes de este bloque.
