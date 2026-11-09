# Viento estimado por bisectriz de bordadas

Actualizado: 2026-11-06. Estado: estimador temporal conectado a puestos de ceñida.

## Qué está implementado

- `estimate_upwind_wind` en `sail_data/wind.py`: estima una dirección común
  **desde donde viene** el viento a partir de dos rumbos representativos. Es la
  función estricta por instante; no usa aproximaciones alternativas ni memoria.
- `update_upwind_wind`: agrega la política temporal acordada con el entrenador:
  eje provisional, bisectriz y conservación si no hay dos bordadas utilizables.
- `rank_upwind_snapshot` en `sail_data/ranking.py`: obtiene el eje de las marcas,
  llama al estimador temporal y usa su viento para producir puestos y brechas.
  Devuelve `{"wind": informe_compartido, "rows": filas_con_puestos}`.

No requiere que el usuario introduzca una dirección de viento. Sí requiere
declarar que los registros corresponden a una pierna de ceñida. Se mantiene
el contrato de una flota seleccionada, regata, recorrido, pierna e instante
exacto, con una observación por barco y geometría efectiva común.

## Política temporal vigente

1. Sin bisectriz previa, usar el eje desde el centro del origen hacia barlovento
   como aproximación provisional. Se necesita declarar que es una ceñida; no se
   aplica esa aproximación automáticamente a reaches o popas.
2. Con ambas bordadas utilizables, calcular la bisectriz con igual peso por
   bordada. **Un barco por bordada alcanza** por defecto. Guardar la diferencia
   angular firmada entre cada rumbo representativo y ese viento.
3. Si después solo hay una bordada utilizable, conservar el viento anterior,
   sin desplazarlo según el cambio relativo de sus rumbos. Esto se aplica tanto
   a un barco como a diez en la misma bordada. No se cuenta apoyo nuevo y la
   antigüedad sigue aumentando. Los offsets quedan como trazabilidad, no para
   actualizar el viento con una sola bordada.
4. Al reaparecer ambas bordadas, recalcular la bisectriz y las diferencias.

Ejemplo vigente: rumbos de 110° y 190° dan viento desde 150°. Si queda la primera
bordada y su rumbo pasa a 90°, el viento se mantiene en **150°**, con su edad.
Al volver ambas bordadas, por ejemplo con rumbos de 80° y 180°, la bisectriz sí
actualiza el viento a 130°. Se manejan ángulos circulares, incluido 359°/0°.
Esta decisión reemplaza el seguimiento por offset del ADR 0012; ver el
[ADR 0016](adr/0016-viento-sin-seguimiento-de-una-bordada.md).

Después de la primera bisectriz, las bordadas se separan alrededor de la última
dirección estimada, para poder seguir cambios graduales sin quedar anclados al
eje inicial de las marcas. La pertenencia se obtiene por el lado de esa dirección,
no por el número de vela. Un salto abrupto grande puede volver ambigua esa
interpretación; no hay detector de viradas o borneos implementado.

Si no queda ningún rumbo utilizable, o hay dos grupos que no superan los controles
de separación/soporte, se conserva el último viento calibrado y se marca
`held_previous`, sin presentarlo como una actualización con evidencia nueva.
No se fijó un vencimiento automático: se informa la antigüedad del último cambio
con evidencia (`wind_age_s`) y la de la última bisectriz (`calibration_age_s`).
Antes de la primera bisectriz, se sigue usando el eje disponible. Sin eje ni
calibración previa no se inventa un viento.

El estado pertenece a una flota, regata, recorrido y pierna. Se rechaza mezclar
esas identidades o retroceder/repetir el tiempo. Cada nueva ceñida empieza con
estado nuevo; no se transfiere todavía viento entre piernas para clasificarlas.
Una lista vacía no aporta un instante: no puede avanzar un estado previo.
Las funciones no modifican las observaciones ni el estado recibido.

## Cálculo de la bisectriz

1. El eje entre centros de los controles proporciona una orientación aproximada
   hacia barlovento. El cálculo estricto recibe un eje para separar dos grupos:
   el eje del recorrido inicialmente y la última dirección estimada después de
   calibrar. La integración conserva las referencias de las marcas en
   `wind.axis_reference`, el eje geométrico en `course_axis_deg` y el eje de
   separación efectivo en `partition_axis_deg`.
2. Cada `gps_course_deg` se expresa como diferencia angular en `[-180°, 180°)`
   respecto de ese eje. Se consideran rumbos que avanzan hacia el control:
   diferencias estrictamente entre -90° y 90°, excluyendo exactamente 0°.
   Se agrupan por signo, sin mezclar ambos lados en una media de toda la flota.
3. Se calcula la mediana de cada grupo de ángulos desenvueltos. Se apartan los
   rumbos fuera del límite de desviación y se recalcula hasta estabilizar el grupo.
   Los barcos apartados quedan identificados con motivo; no se borran del dataset.
4. Ambos grupos deben tener soporte suficiente y sus representantes deben estar
   separados más del doble del límite de desviación. Esto evita aceptar algunas
   nubes estrechas que simplemente cruzan el eje como si fueran dos bordadas.
5. Se toma la bisectriz de ambos representantes, con **igual peso por bordada**.
   Con rumbos 315° y 45° se obtiene 0°, incluso con nueve barcos en una bordada
   y tres en la otra. La salida está normalizada a `[0°, 360°)`.

Los offsets respecto del eje evitan promediar 359° y 1° como si fueran 180°.
La elección de la bisectriz supone una ceñida con ángulos aproximadamente
simétricos. No identifica automáticamente el tipo de tramo ni prueba que toda
nube separada corresponda a una bordada real.

## Controles iniciales y trazabilidad

| Parámetro | Valor inicial | Propósito |
| --- | ---: | --- |
| `min_boats_per_tack` | 1 en el seguimiento y el wrapper; 3 en la función estricta histórica | Permitir calibrar con un barco por bordada en el flujo vigente. |
| `max_heading_deviation_deg` | 20° | Apartar rumbos alejados del representante de su grupo; exige separación entre representantes >40°. |
| `min_speed_mps` | 0,5 m/s (aprox. 0,97 kn) | Reducir el uso de direcciones GPS de barcos casi detenidos. El límite es inclusivo; velocidad cero siempre se excluye. |

Son parámetros **experimentales y configurables**, no límites universales ni
umbrales validados por el entrenador. En el piloto, un barco estaba a 0,43 m/s
y el resto entre 0,76 y 1,67 m/s; los dos representantes quedaron separados
unos 101°. Estos resultados describen un caso, no calibran toda la muestra.
Los umbrales solo controlan el soporte del estimador, no limpian trayectorias.

Se usa el rumbo derivado de posiciones GPS, no el rumbo reportado como fallback.
Se requieren intervalo utilizable, rumbo y velocidad finitos y posiciones no
reconstruidas. El informe conserva contexto, parámetros, representantes, soporte,
desviaciones y barcos apartados, con sus registros de origen cuando están presentes.
No se publica una probabilidad de acierto.

En la función estricta, si falta una bordada, soporte, separación o eje utilizable,
`wind_from_deg` queda nulo y `status` explica por qué. El seguimiento temporal
aplica entonces la política anterior, preservando el motivo en `snapshot_status`.
`source` distingue `course_axis`, `estimated_tack_bisector`, `held_previous` y
`unavailable`; `single_tack_offset` solo aparece en resultados históricos.
`used_boats` cuenta apoyos de la actualización
actual, cero para eje o valor conservado. `state.calibration` guarda los rumbos,
diferencias, instante y barcos de la última bisectriz, sin encadenar estados
completos anteriores.
Un barco apartado como soporte del viento puede recibir puesto si su posición
es utilizable: son criterios diferentes.

## Uso

```python
from sail_data.ranking import rank_upwind_snapshot

state = None
for snapshot in snapshots_ordenados_de_una_misma_cenida:
    result = rank_upwind_snapshot(
        snapshot,
        comparison_group="flota-seleccionada",
        previous_wind_state=state,
    )
    wind = result["wind"]  # dirección, fuente, soporte y antigüedad
    ranked = result["rows"]  # puestos y brechas usando esa dirección
    state = wind["state"]
```

Además de las entradas de [puestos](ranking.md), los registros deben conservar
`gps_course_deg`, `gps_speed_mps`, `interval_usable` y
`gps_uses_reconstructed_positions` con los tipos preparados por el pipeline.
Las filas incluyen `rank_wind_source`, `rank_wind_status`,
`rank_wind_support_boats`, `rank_wind_age_s` y `rank_wind_calibration_age_s`.
El informe detallado se devuelve una sola vez por instante. Sin pasar el estado,
cada llamada empieza desde cero y no puede conservar una bisectriz anterior.

## Verificación real y límites

Se ejecutó el flujo GPS → viento estimado → puestos sobre 27 barcos de la primera
pierna de Race 6 del VI Trofeo Club Marítimo Melilla, a las 14:20:36 UTC del
16/08/2026, declarando ceñida para este ensayo. Fuente: la silver existente de dos
regatas, previa a la exclusión de Memorial, con hash de salida verificado.

- Eje de marcas: **62,10°**; no se copió como viento.
- Representantes: **1,23°** (9 barcos) y **102,56°** (15 barcos).
- Bisectriz estimada: **51,89°**.
- Dos rumbos atípicos y un barco bajo el mínimo de velocidad no aportaron soporte.
- Se calcularon puestos para los **27 barcos** usando el viento estimado.

Evidencia local: `output/diagnostics/wind-bisector-snapshot/report.json`, con
resultados, integrantes, parámetros y hashes de la silver y del código.
Esto verifica el cálculo con GPS real, **no valida la dirección contra viento
medido ni los puestos contra resultados oficiales**.

Piloto temporal del 03/11/2026: se recorrieron 31 timestamps originales entre
14:20:36 y 14:21:06 UTC de esa misma regata/pierna, con 607 observaciones. Los
31 instantes tuvieron ambas bordadas; el viento pasó de 51,89° a 56,82° y se
calcularon 607 puestos. Se utilizó el mínimo vigente de un barco por bordada.
Informe: `output/diagnostics/wind-temporal-snapshot/report.json`, con hashes,
parámetros, estimaciones y soporte. No hubo interpolación ni grilla nueva.
Este piloto histórico no validó el modo de una sola bordada con viento medido.
Ese modo fue retirado el 06/11/2026 por decisión del entrenador.

Las corrientes, el abatimiento, las maniobras, la asimetría de navegación y un
eje de marcas incorrecto pueden sesgar la estimación. El recorte de rumbos no es
un detector de maniobras. Conservar el viento al faltar una bordada evita seguir
su cambio de rumbo, pero puede omitir un cambio real del viento durante ese lapso.
Se usa rumbo sobre el fondo derivado de GPS, no orientación medida de la proa.
Todavía no hay sincronización por ventanas temporales ni viento local. Las funciones no consultan datos
posteriores, pero las posiciones y marcas preparadas pueden tener procedencia
retrospectiva; debe revisarse antes de usar el resultado como entrada predictiva.
No se integró este estimador en la exportación de silver de las 99 regatas.
