# Diagnóstico inicial de Sail Data

Fecha: 2026-10-27. Alcance: primer bloque, previo a silver.

Este documento conserva los resultados de ese primer bloque. Las decisiones
posteriores de limpieza y reconstrucción están en [cleaning.md](cleaning.md).

## Tres funciones

- `inspect_row`: interpreta números finitos y timestamps; devuelve valores
  auxiliares y hallazgos sin cambiar el diccionario de entrada.
- `profile_race`: acumula por barco los faltantes, errores, rangos, rumbos
  negativos, duplicados e intervalos en orden de origen.
- `run_diagnostic`: lee CSV/gzip con o sin BOM, procesa regatas completas,
  verifica hashes y escribe el informe en una carpeta nueva.

## Reglas de este bloque

| Comprobación | Definición | Acción |
| --- | --- | --- |
| Faltante | Celda vacía o solo espacios | Contar por campo; no imputar |
| Número inválido | No convertible o no finito, incluyendo NaN/inf | Informar; no usar en rangos |
| Entero | Timestamp y tipo de posición requieren dígitos ASCII con signo opcional | Informar fracciones o formatos diferentes |
| Fecha | ISO parseable con zona explícita | Informar ausencia de zona o formato inválido |
| Consistencia temporal | Fecha convertida a microsegundos desde Unix = milisegundos × 1000 | Informar diferencias, no elegir una representación |
| Coordenadas | Latitud en [-90, 90], longitud en [-180, 180], inclusivas | Informar fuera de dominio; no inferir calidad física dentro del rango |
| Velocidad negativa | `speed_kmh < 0` | Informar; ninguna corrección |
| Rumbo negativo | Número finito menor que cero | Contar por separado; no tratar como error |
| Duplicado idéntico | Misma clave y todos los valores textuales iguales | Contar claves y filas adicionales |
| Duplicado conflictivo | Misma clave y al menos dos versiones distintas | Contar claves y todas sus filas; no elegir una versión |
| Orden temporal | Diferencia con la fila previa del mismo barco y regata | Contar inversiones y repeticiones |
| Intervalos positivos | Diferencias mayores que cero, en ms | Histograma exacto; sin umbral de hueco |

No se calculan intervalos entre barcos o regatas. Un timestamp faltante o
ilegible corta la continuidad. Una diferencia positiva después de una inversión
sigue siendo una diferencia en **orden de archivo**, no una estimación fiable
de frecuencia del sensor. No se ordena la trayectoria para ocultar inversiones.
Una diferencia positiva muy larga no se interpola ni clasifica automáticamente
como mala. Los rangos incluyen todo valor numérico finito, incluso coordenadas
fuera de rango, para permitir inspeccionar sus extremos.

`issue_counts` incluye completitud de todos los campos esperados, también
`m_raw`, de significado desconocido. `rows_with_issues` cuenta filas con al
menos uno de esos hallazgos y no equivale a filas inválidas o rechazadas.
Los duplicados tienen contadores propios; una repetición no consecutiva puede
ser detectada como duplicado sin generar `repeated_time`.
Columnas obligatorias ausentes, encabezados repetidos, celdas extra o registros
sin las celdas obligatorias detienen la ejecución. No se inventa otro esquema.

## Ejecuciones y resultados del 27 de octubre de 2026

Entorno local: Windows, Python 3.15.2, pytest 9.2.0, Ruff 0.17.3.
CI conserva Python 3.12; no se ejecutó GitHub Actions ni un intérprete 3.12 local.

```powershell
.\.venv\Scripts\python.exe -m sail_data.diagnostics output/dataset/tractrac_raw_optimist_history output/diagnostics/step01-subset --max-races 2
.\.venv\Scripts\python.exe -m sail_data.diagnostics output/dataset/tractrac_raw_optimist_history output/diagnostics/step01-history
.\.venv\Scripts\python.exe -m pytest --basetemp tmp/pytest-diagnostic-02 -q
.\.venv\Scripts\python.exe -m ruff check sail_data tests
.\.venv\Scripts\python.exe -m ruff format --check sail_data tests
```

| Resultado | Subconjunto | Histórico |
| --- | ---: | ---: |
| Regatas | 2 | 100 |
| Grupos regata-barco | 124 | 6.298 |
| Filas examinadas | 173.619 | 9.528.955 |
| Filas modificadas / excluidas | 0 / 0 | 0 / 0 |
| Claves duplicadas idénticas / conflictivas | 0 / 0 | 0 / 0 |
| Retrocesos temporales | 0 | 72 |
| Faltantes `m_raw` | 173.619 | 9.528.955 |
| Rumbos negativos | 0 | 54.669 |
| Máxima velocidad reportada, km/h | 22,6 | 1.243,8 |

El histórico terminó en 321,98 segundos de tiempo de pared. Dos mediciones
puntuales del proceso durante la ejecución dieron aproximadamente 147 MB de
memoria residente; no se midió el pico. Los hashes de entrada antes y después
coincidieron. Las 9.528.955 filas permanecen intactas en bronze: no hay todavía
un conteo de filas conservadas en silver porque esa salida no se generó.

Las 72 inversiones afectan 42 grupos barco-regata de 10 regatas. Ejemplo:
regata `dbe21f20-c807-013d-fcf5-04421a259aad`, competidor
`6ff90e50-c4d3-013d-e369-04421a259aad`, registros CSV 914270, 917892 y 919097.
Se conserva el orden de archivo en el diagnóstico. La corrección por ordenado
se evaluará al producir silver, conservando siempre la referencia original.

No se encontraron faltantes de otros campos de telemetría, valores numéricos
no finitos, coordenadas fuera del dominio geográfico, velocidades negativas
ni desacuerdos entre las dos representaciones temporales. Esto **no** demuestra
ausencia de saltos GPS o mediciones físicas incorrectas. El campo de altura
va de -918 a 66.211 metros, otro motivo para no asumir calidad física por
validez de tipos. `position_type` contiene -1 y 0; su semántica sigue pendiente.

En los 9.522.585 intervalos positivos en orden de origen, la mediana es 3 s,
el percentil 99 es 5 s y el 99,9 es 59 s (rango más cercano, sin interpolación
de percentiles). Los intervalos más frecuentes son 3 s (5.488.545),
1 s (2.295.755) y 5 s (1.516.684). El máximo es 73.662 s, más de 20 horas,
en un grupo sin inversiones temporales. No es correcto atribuir un único
intervalo de muestreo al dataset ni convertir estos percentiles en umbrales
de rechazo sin análisis adicional. Son estadísticas descriptivas retrospectivas.

La velocidad máxima corresponde a regata `4fd73880-c2ac-0139-7cb4-10bf48d758ce`,
competidor `d42f6a50-bd31-0139-5904-10bf48d758ce`. Los rumbos negativos aparecen
en cuatro regatas y abarcan hasta -358,9°. Se preservan para normalizarlos en
un bloque posterior; no se interpretan como un error del sensor.

El conteo de telemetría coincide para cada regata con `selected_races.csv`,
y todos los grupos observados tienen correspondencia en `boats.csv`.
Estas dos comprobaciones se realizaron sobre el informe completo y las tablas
de metadatos, por separado del módulo.

Identificación de la versión procesada:

- Manifiesto: `generated_at = 2026-10-13T20:54:17.175Z`.
- SHA-256 de `telemetry.csv.gz`:
  `874902a13c5f36ccdd8948eb62550c95a5f3d16b144602ba980158bca160f917`.
- SHA-256 del módulo ejecutado:
  `b879a4f060b1f532fcd2975682f649458c958c367d11ef20904a8bff5044b47d`.
- Los demás hashes y el manifiesto completo están en `diagnostic.json`.

Los 22 tests pasan: incluyen conflictos A/B/B, duplicados no consecutivos,
faltantes, valores no finitos, límites de coordenadas, rumbos con signo,
timestamps sin zona o inconsistentes, intervalos grandes, aislamiento entre
barcos y regatas, lectura BOM, entradas inmutables, reproducibilidad y negativa
a sobrescribir salidas. Ruff pasa sobre `sail_data` y `tests`.

También se ejecutaron los comandos globales de CI: `ruff check .` encontró un
problema preexistente de imports en `scripts/tractrac_dataset/deduplicate_telemetry.py`;
`ruff format --check .` pide formatear ese archivo y `validate_raw_dataset.py`.
Esos scripts existentes no se modificaron. Por lo tanto, no se afirma que la
verificación global de CI esté verde. El código nuevo no tiene fallas de Ruff.

## Evidencia preliminar de metadatos

Inspección directa de las tablas disponibles, separada del módulo de telemetría:

- 100 regatas, 6.298 barcos-regata, 146 clases-regata, 524 filas de recorrido
  y 30.493 pasos por controles. Las referencias a regata existen en estas tablas.
- No hay claves duplicadas en barcos; todos sus `class_id` existen en la misma
  regata. Todos los pasos refieren a barcos seleccionados y controles presentes
  en el recorrido. Esto no valida aún orden, geometría ni asignación de piernas.
- Hay 23 pares `(race_id, control_id)` repetidos en recorridos y 289 filas de
  recorrido con varios `positioned_item_ids`. No usar control como clave de
  pierna ni reducir todos los controles a un punto.
- Faltan 2.956 nacionalidades y 226 estados en barcos. En clases faltan 142
  nombres técnicos y 142 códigos, aunque `class_name` está completo. No confundir
  estos faltantes con ausencia de identidad del competidor.
- `boat_short_name` es una etiqueta de fuente, no un campo contractual de número
  de vela. No renombrarlo a número de vela sin validar su contenido.
- Las 100 largadas están presentes y coinciden con `raceStartTime` de los
  `config.json` locales. Son largadas declaradas; no verificamos la señal real.
  No reemplazar una largada ausente con `tracking_start_utc` en la futura silver.
- La primera posición física inspeccionada corresponde a un elemento utilizado
  por Start y Finish. Su `control_id` en posiciones es Finish: no alcanza con
  unir únicamente por ese campo. Falta auditar todas las asociaciones de items.
- El manifiesto declara 30.501 pasos: sobran 8 respecto del CSV, distribuidos en
  7 regatas según `selected_races.csv`. La causa aún no está establecida.

Esta inspección de relaciones es exploratoria; no se presenta como una
validación automatizada completa ni se usa todavía para producir features.

## Pendientes de los próximos bloques

1. Contrastar velocidad reportada con distancia/tiempo GPS, analizar distribuciones
   y ejemplos de saltos; acordar criterios físicos y de continuidad con el entrenador.
2. Auditar posiciones físicas, asociaciones, secuencias y tiempos de pasos;
   evaluar cobertura real de los 30 segundos de prelargada por barco.
3. Producir silver con valores originales, normalizaciones, flags y registros
   rechazados trazables. Recorte inclusivo desde largada menos 30 segundos,
   sin sustituir largadas ausentes, interpolar ni suavizar automáticamente.
4. Incorporar features cinemáticas y luego recorrido, definiendo fórmula,
   unidad, validez y disponibilidad temporal antes de implementar cada bloque.

No se han fijado umbrales de velocidad, saltos o huecos. No se normalizaron aún
unidades/rumbos ni se asignaron fases, piernas o maniobras. El diagnóstico
retrospectivo usa toda la regata; no constituye una variable disponible en vivo.
