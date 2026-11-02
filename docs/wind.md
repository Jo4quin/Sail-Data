# Viento estimado por bisectriz de bordadas

Fecha: 2026-11-01. Estado: estimador experimental conectado a puestos de ceñida.

## Qué está implementado

- `estimate_upwind_wind` en `sail_data/wind.py`: estima una dirección común
  **desde donde viene** el viento a partir de dos rumbos representativos.
- `rank_upwind_snapshot` en `sail_data/ranking.py`: obtiene el eje de las marcas,
  llama al estimador y usa el viento calculado para producir puestos y brechas.
  Devuelve `{"wind": informe_compartido, "rows": filas_con_puestos}`.

No requiere que el usuario introduzca una dirección de viento. Sí requiere
declarar que los registros corresponden a una pierna de ceñida. Se mantiene
el contrato de una flota seleccionada, regata, recorrido, pierna e instante
exacto, con una observación por barco y geometría efectiva común.

## Algoritmo

1. El eje entre centros de los controles proporciona una orientación aproximada
   hacia barlovento. Solo se utiliza para separar dos grupos candidatos, nunca
   como valor sustituto del viento. La integración conserva las referencias de
   esa geometría en `wind.axis_reference`.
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
| `min_boats_per_tack` | 3 | Evitar que un único barco determine una de las bordadas. |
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

Si falta una bordada, soporte, separación o eje utilizable, `wind_from_deg` queda
nulo y `status` explica por qué. Los puestos de ceñida quedan sin calcular;
la función no inventa viento ni conserva un valor antiguo indefinidamente.
Un barco apartado como soporte del viento puede recibir puesto si su posición
es utilizable: son criterios diferentes.

## Uso

```python
from sail_data.ranking import rank_upwind_snapshot

result = rank_upwind_snapshot(snapshot, comparison_group="flota-seleccionada")
wind = result["wind"]       # dirección estimada, soporte y motivos
ranked = result["rows"]     # puestos y brechas usando esa dirección
```

Además de las entradas de [puestos](ranking.md), los registros deben conservar
`gps_course_deg`, `gps_speed_mps`, `interval_usable` y
`gps_uses_reconstructed_positions` con los tipos preparados por el pipeline.
Las filas incluyen `rank_wind_source`, `rank_wind_status` y
`rank_wind_support_boats`; el informe detallado se devuelve una sola vez.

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

Las corrientes, el abatimiento, las maniobras, la asimetría de navegación y un
eje de marcas incorrecto pueden sesgar la estimación. El recorte de rumbos no es
un detector de maniobras. Todavía no hay sincronización por ventanas temporales,
persistencia entre instantes ni viento local. Las funciones no consultan datos
posteriores, pero las posiciones y marcas preparadas pueden tener procedencia
retrospectiva; debe revisarse antes de usar el resultado como entrada predictiva.
No se integró este estimador en la exportación de silver de las 99 regatas.
