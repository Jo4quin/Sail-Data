# Revisión de velocidad y saltos GPS

Fecha: 2026-10-28. Esquema `silver-partial-2-gps`. Estado: regla inicial evaluable,
sin probabilidades calibradas de error ni etiquetas de maniobras.

## Cambio de criterio

Por decisión del entrenador se retira del pipeline la mediana de flota más un
margen. Una velocidad alta puede ser una aceleración real, una ola o un cambio de
condiciones; no se modifica por diferir de los demás barcos.

La unidad de análisis ahora es la trayectoria ordenada de **un barco en una
regata**, después del corte de prelargada. No depende de que la pierna esté
disponible, aunque utiliza cambios de pierna conocidos como protección frente
a maniobras en controles. No se etiqueta una virada a partir de un giro.

El módulo `gps.py` contiene dos funciones:

- `distance_and_bearing`: distancia por haversine y rumbo inicial sobre una esfera
  de radio 6.371.008,8 m. Es una aproximación esférica de coordenadas WGS84, no una
  solución geodésica exacta del elipsoide. Distancia cero produce rumbo no disponible.
- `review_gps`: calcula cinemática original, selecciona candidatos, reconoce un
  patrón aislado de salida y regreso, reconstruye el punto y recalcula cinemática.

## Selección y regla de reconstrucción

1. Calcular `distancia / tiempo` entre posiciones válidas con separación positiva
   de hasta 10 s. No atravesar coordenadas faltantes/invalidas ni huecos mayores.
2. Calcular cuantiles empíricos por rango más cercano de las velocidades GPS y
   reportadas del barco-regata. El cuantil candidato predeterminado es P95.
3. Seleccionar una posición si su velocidad reportada, la velocidad GPS entrante
   o la saliente supera su respectivo cuantil. **Seleccionar no equivale a corregir.**
   La unión de esos criterios puede seleccionar más del 5 % de las posiciones.
4. Exigir al menos 20 intervalos GPS válidos y un cuantil GPS positivo para
   habilitar una reparación. El mínimo es una condición técnica inicial, no
   una garantía de estabilidad estadística. Muestras pequeñas pueden ocultar
   el salto dentro de su propio P95; se prefiere no corregir en esos casos.
5. Examinar cinco puntos originales: A, B, **C**, D, E. Para reconstruir C se
   deben cumplir simultáneamente estas condiciones:
   - Todos los puntos son válidos y sus intervalos no superan 10 s.
   - Los apoyos B y D están separados como máximo 10 s en total.
   - B→C y C→D superan `max(P95_GPS, Q3 + 3 × (Q3 - Q1))`.
   - La velocidad neta B→D y las de A→B y D→E no superan P95_GPS.
   - `distancia(B,D) / (distancia(B,C) + distancia(C,D)) <= 0,1`.
   - No hay un cambio conocido de pierna en esos cinco puntos.
6. Si hay propuestas de reparación a una o dos posiciones de distancia,
   marcar ambigüedad y conservarlas. No usar resultados reparados como nuevos
   apoyos de detección; no hay correcciones recursivas.

El límite `Q3 + 3 × IQR` corresponde a la valla superior exterior descrita por
[NIST](https://itl.nist.gov/div898/handbook/eda/section3/boxplot.htm). Se usa aquí
como filtro adicional de valores extremos, **no como una prueba de error GPS**.
La combinación con retorno, contexto y límite temporal es una decisión propia
del proyecto. El 0,1 es un umbral geométrico inicial configurable: el desplazamiento
neto entre apoyos debe ser como máximo el 10 % del recorrido del desvío.
No proviene del repositorio viejo ni está calibrado todavía con etiquetas reales.

## Qué se modifica y qué se conserva

Cuando C cumple la regla, se interpola su posición entre B y D proporcionalmente
al tiempo. En longitud se toma el arco corto al cruzar ±180°. Los originales
`latitude` y `longitude` quedan intactos; las coordenadas tratadas se escriben en
`latitude_clean` y `longitude_clean` y los apoyos quedan referenciados.

Se recalculan ambos intervalos afectados: B→C y C→D. Su velocidad tratada es la
derivada de las coordenadas reconstruidas, con `speed_quality=gps_recomputed`.
Se conserva la velocidad original, aunque fuera distinta. No se promedian
velocidades de otros barcos ni se usa el valor de la muestra defectuosa como apoyo.

Si la trayectoria es coherente y no cumple el patrón, se conserva la velocidad
reportada. Esto incluye aceleraciones fuertes hacia adelante y movimientos
sostenidos. **No significa que toda velocidad conservada sea físicamente válida**:
la velocidad reportada puede tener otro tipo de error independiente del GPS.

No se corrigen automáticamente puntos cerca de límites temporales, cambios de
pierna conocidos, secuencias de varios puntos ruidosos, coordenadas faltantes ni
casos ambiguos. Una maniobra extraordinaria puede parecerse a un salto aislado:
esta heurística requiere revisión y no demuestra por sí sola que el movimiento
fuera imposible. Las pruebas verifican patrones conocidos, no todos los posibles.

## Columnas y disponibilidad

| Columnas | Significado |
| --- | --- |
| `gps_distance_m_raw`, `gps_speed_kmh_raw`, `gps_course_deg_raw` | Cinemática desde coordenadas originales; usa el punto previo |
| `gps_distance_m`, `gps_speed_kmh`, `gps_course_deg` | Cinemática después de la reconstrucción; nula si el intervalo no es utilizable |
| `gps_reported_minus_derived_kmh` | Reportada menos GPS original; evidencia de discrepancia, sin umbral automático |
| `gps_speed_threshold_kmh`, `reported_speed_threshold_kmh` | Cuantiles empleados para seleccionar candidatos |
| `gps_extreme_fence_kmh` | Umbral adicional para las dos velocidades del desvío |
| `gps_candidate`, `gps_review_status`, `gps_return_ratio` | Selección, resultado/motivo y evidencia geométrica |
| `latitude_clean`, `longitude_clean`, `gps_position_quality` | Coordenadas tratadas y procedencia |
| `gps_position_reference_records` | Registros originales que sustentan la posición |
| `gps_uses_reconstructed_positions` | El intervalo utiliza una coordenada estimada |

La revisión es retrospectiva: usa cuantiles del barco-regata completo y puntos
posteriores. Los intervalos con corrección de coordenadas se identifican también
con `speed_uses_future_data=True`. No son features disponibles en vivo. Se conserva
la información original para poder separar un dataset causal en un trabajo posterior.

## Ejecución

```powershell
.\.venv\Scripts\python.exe -m sail_data.pipeline output/dataset/tractrac_raw_optimist_history output/silver/gps-nuevo --max-races 2 --gps-percentile 0.95 --gps-return-ratio 0.1
```

La opción anterior `--delta-fraction` ya no existe. Las salidas de `step03-history`
pertenecen al experimento anterior de flota y no se sobrescriben ni deben mezclarse
con este esquema. El diagnóstico general, exclusiones temporales y asignación de
piernas siguen vigentes; las columnas de comparación con la flota dejan de exportarse.

## Verificación y resultados

Pasan **78 tests** y Ruff sobre `sail_data` y `tests`. Los tests nuevos cubren salto
aislado y ambos intervalos recalculados, desplazamiento rápido coherente, giro real
a velocidad ordinaria, velocidad reportada discordante sin salto, límites
temporales, coordenadas inválidas, antimeridiano, reposo y protección de cambios
de pierna. No son una validación exhaustiva de maniobras reales.

Se exportaron dos regatas completas con el código final a
`output/silver/step04-gps-subset-final`: 173.619 filas de origen, 35.983 excluidas
por la ventana temporal y 137.636 conservadas. Se seleccionaron 12.550 candidatas
y no se reconstruyó ninguna posición ni velocidad: ninguna cumplió todas las
condiciones. Hay 137.214 intervalos con cinemática GPS disponible; los demás son
primeros puntos o discontinuidades, no velocidades cero.

Después se ejecutó `process_race` sobre las 100 regatas, con el arnés local
`tmp/gps_audit.py`, sin exportar otra copia de la telemetría completa. El informe
está en `output/diagnostics/step04-gps-history/report.json`, con hashes, parámetros
y conteos por barco/regata. Duró 399,59 s, aproximadamente 6 min 40 s.
Se verificaron los hashes de entradas antes y después; los originales no cambiaron.

| Resultado del histórico | Cantidad |
| --- | ---: |
| Filas de origen examinadas | 9.528.955 |
| Filas conservadas tras las reglas temporales | 7.787.073 |
| Intervalos con cinemática GPS disponible | 7.771.571 |
| Posiciones seleccionadas para revisión | 672.363 |
| Posiciones que cumplen la regla de salto aislado | 4 |
| Intervalos de velocidad recalculados en el ensayo | 8 |
| Velocidades originales mantenidas | 7.787.065 |

Los estados restantes distinguen falta de evidencia, contexto insuficiente,
discontinuidades, apoyos demasiado separados o transición de pierna. No se
etiquetan como velocidades correctas por descarte. Los criterios conservadores
pueden dejar errores sin corregir; no se relajaron para producir más reparaciones.

### Caso de salida y regreso grande

Regata `4e319200-c2bc-0139-8578-10bf48d758ce`, competidor
`e703dae0-bd31-0139-5a33-10bf48d758ce`, registro de origen **4645627**.

| Punto | UTC del 09/07/2021 | Latitud | Longitud | Velocidad reportada, km/h |
| --- | --- | ---: | ---: | ---: |
| B, registro 4652806 | 13:09:43 | 45.843593 | 10.847655 | 7,8 |
| C, registro 4645627 | 13:09:46 | 45.842132 | 10.846911 | 20,6 |
| D, registro 4652807 | 13:09:49 | 45.843718 | 10.847685 | 9,5 |

La posición central queda a **179,32 m** de la interpolación B→D. El intervalo
GPS entrante da **206,85 km/h**; el regreso deja un desplazamiento neto de solo
3,93 % del desvío. Con la reconstrucción, el intervalo queda en **8,46 km/h**.
Se verificaron directamente en bronze los tres registros. Sus números no siguen
el orden temporal: por eso se ordena antes de calcular, preservando la referencia.

### Tres casos pequeños para revisar

Los otros tres puntos son de la regata
`6e95ad60-5033-013e-50a7-04421a259aad`: registros 737162, 734063 y 735740.
Sus distancias a la interpolación son **2,38 m, 2,01 m y 1,59 m**. Cumplen la
regla, pero no son errores físicos confirmados: a esa escala pueden intervenir
ruido del receptor y movimiento real. El ensayo propone coordenadas tratadas y
guarda sus apoyos; no se publicó una silver completa nueva como dataset validado.

Queda pendiente revisarlos con criterio del entrenador y decidir si se dejan
solo marcados o se agrega una condición de magnitud. No se introdujo un mínimo
arbitrario de metros para hacer desaparecer esos casos.

### Velocidad reportada extrema sin salto GPS

Se inspeccionó también el registro **8547591**, regata
`4fd73880-c2ac-0139-7cb4-10bf48d758ce`, competidor
`d42f6a50-bd31-0139-5904-10bf48d758ce`, 2021-07-09 12:42:13 UTC.
La fuente informa **1.243,8 km/h**, mientras que el desplazamiento desde la
posición anterior da **6,32 km/h**. Las posiciones vecinas avanzan continuamente
y no cumplen el patrón de salto y regreso. Se conservan las posiciones y la
discrepancia, sin inventar una corrección de coordenadas.

Este caso impide asumir que toda velocidad absurda proviene de un salto GPS.
No se determinó cómo obtiene la fuente esa velocidad ni la causa del desacuerdo.
La revisión no valida los 1.243,8 km/h; expone el contraste para definir otro
tratamiento de velocidades reportadas discordantes, sin volver a la flota.

Pendiente: exportar la versión nueva para el histórico completo una vez revisados
los casos y criterios. Se mantienen las salidas antiguas y nuevas en carpetas
separadas, excluidas de Git. Sin commits ni pushes de este bloque.
