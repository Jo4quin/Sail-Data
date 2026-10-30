# Normalización: unidades y referencia de cancha

## Implementado en este bloque

`normalize_units` en `sail_data/normalization.py` agrega columnas al final de la
limpieza. Conserva originales, identificadores, flags y referencias de reconstrucción.
No rechaza filas ni decide si una velocidad es absurda. Este bloque introdujo
`silver-partial-3-units`; la versión activa agrega geometría y es
`silver-partial-6-estimated-marks`. Las salidas anteriores se conservan.

| Columna | Regla |
| --- | --- |
| `timestamp_utc_normalized` | UTC ISO 8601 con milisegundos, derivado del entero `timestamp_ms`, sin pasar por segundos en punto flotante |
| `delta_t_s` | `delta_t_ms / 1000`; también conserva intervalos grandes para hacer visibles los huecos |
| `speed_mps`, `speed_knots` | `speed_kmh_clean / 3.6` y `/ 1.852` |
| `gps_speed_mps`, `gps_speed_knots` | Las mismas conversiones desde `gps_speed_kmh`, manteniendo separadas ambas fuentes |
| `course_deg_normalized` | Rumbo reportado finito módulo 360, rango `[0, 360)` |
| `course_normalization_status` | `observed`, `wrapped`, `missing` o `invalid` |

Ejemplos: 18,52 km/h son 10 nudos; −1° equivale a 359°. Un rumbo faltante
permanece faltante, no se transforma en norte (0°). Cero de velocidad es válido.
Los campos derivados de velocidad heredan `speed_quality`, referencias y uso de
datos futuros de la velocidad tratada; los GPS heredan los flags GPS existentes.
Convertir una velocidad reportada errónea también convierte su error: estas
columnas no certifican que la medición sea correcta.

Los timestamps o velocidades preparados que violen el contrato del pipeline
producen un error explícito. Los rumbos originales ilegibles o no finitos generan
un nulo y un motivo, conservando la fila. La ausencia de rumbo no impide convertir
las demás columnas. El reporte cuenta filas normalizadas y cada estado de rumbo
por barco/regata e incluye factores de conversión y hash del nuevo módulo.

Ya existían features: segundos desde largada, pierna y próximo control, segundos
en la pierna, distancia entre posiciones, velocidad y rumbo derivados de GPS.
Este bloque agrega representaciones uniformes. El bloque posterior ya implementa
[posición relativa a la cancha](course_geometry.md). No se entrena un modelo.

## Posición respecto de cada pierna

Implementado en `course_geometry.py`. Una vez definidos origen A y destino B en
un plano local en metros, para una posición P y longitud L = |B−A|:

- Avance relativo: proyección de P−A sobre el eje A→B dividida por L.
  Equivale a `dot(P−A, B−A) / L²`: 0 en el origen, 1 a la altura del destino.
- Separación lateral relativa: distancia lateral firmada al eje dividida por L.
  Signo adoptado: positiva a la izquierda mirando de A hacia B.
- Distancia al destino / L, conservando también la distancia en metros.

Así, avanzar 300 m en una pierna de 600 m equivale a avanzar 600 m en una de
1.200 m: ambos dan 0,5 de avance proyectado. No es fracción de distancia navegada
ni probabilidad de llegada. Conservar valores negativos y mayores a 1 permite
representar prelargada o posiciones más allá del destino. Un tramo sin geometría
válida o de longitud cero no debe recibir una escala inventada.

La implementación resuelve controles de varios elementos (líneas o puertas),
visitas repetidas y posiciones de boyas en el tiempo. `control_passings`
da instantes de paso, no basta para definir toda esa geometría. El entrenador
acordó usar el punto medio de línea/puerta para definir el eje de la pierna,
conservando ambos extremos para medir distancia al segmento. Esta decisión ya
está implementada; ver [reglas temporales y calidad](course_geometry.md).

## Velocidad, rumbo y tiempos relativos: decisiones pendientes

- Conservar velocidad física en nudos y m/s. Una velocidad relativa a una
  referencia del mismo tramo/momento podría ser otra feature, sin usarla como
  detector de errores. Falta elegir referencia, cobertura y tratamiento del cero;
  dividir por longitud de pierna mide avance en longitudes/segundo, no elimina
  diferencias de viento ni implica igual rendimiento.
- Rumbo respecto del eje de la pierna permitiría comparar orientaciones de
  canchas. Requiere la geometría anterior. No equivale a ángulo respecto del
  viento: no tenemos todavía una referencia de viento validada.
- Tiempo desde largada y tiempo en pierna ya están en segundos. Dividir por la
  duración final usa información futura; no se añade automáticamente.
- Identificadores, pierna y flags son categorías/referencias, no magnitudes para
  escalar. Para un eventual modelo, ajustar escaladores estadísticos solo con
  entrenamiento y aplicarlos luego a validación/prueba; queda fuera de este bloque.

La política pedida para una velocidad absurda es usar desplazamiento GPS válido
o reconstrucción temporal con apoyos válidos hasta 10 s. Ya se recalculan los
intervalos afectados por un salto GPS corregido. Queda pendiente definir el
detector para velocidades reportadas absurdas con coordenadas coherentes;
no se reinstala el criterio de flota ni se reemplaza todo lo superior a P95.

## Ejecución histórica de unidades (step05)

Desde la raíz, con el entorno instalado como indica el README:

```powershell
.\.venv\Scripts\python.exe -m sail_data.pipeline output/dataset/tractrac_raw_optimist_history output/silver/step05-units-subset --max-races 2
```

La salida debe ser nueva. Consultar las columnas anteriores en `telemetry.csv.gz`
y `normalization_rows` y `course:*` en `report.json`. Los originales rechazados
siguen en `excluded.csv.gz`. Las salidas pesadas quedan fuera de Git.

Ejecución local del 2026-10-28 con el comando anterior: dos regatas completas,
173.619 filas de entrada, 137.636 conservadas y normalizadas, 35.983 excluidas
por el recorte de prelargada ya existente. No hay rechazos nuevos por normalización.
Los 137.636 rumbos de este subconjunto tienen estado `observed`; los casos con
signo, límites, faltantes y valores inválidos se verificaron mediante tests.
Hay 137.214 velocidades GPS disponibles; las otras 422 permanecen nulas.

Se compararon las 137.636 filas con `step04-gps-subset-final`: todas las columnas
anteriores son idénticas, el archivo de exclusiones es idéntico y los hashes de
bronze coinciden. También se verificaron el rango del rumbo y la conversión
inversa de nudos a km/h en cada fila. La ejecución comprueba además que las
fuentes no cambien entre inicio y fin.

Validación local: 95 tests aprobados, Ruff sin errores en `sail_data` y `tests`,
y formato correcto. Los tests nuevos entran en la configuración existente de CI;
no se ejecutó CI remota. No se regeneró el histórico completo con este esquema;
Para el bloque siguiente y su auditoría histórica, consultar
[geometría de cancha](course_geometry.md).
