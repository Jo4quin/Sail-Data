# ADR 0017: AVG wind para etiquetar piernas, INS wind para escalones

Fecha: 2026-11-08. Estado: adoptado por decisión del entrenador.

## Contexto y alternativas

Después de retirar el seguimiento de una sola bordada, el piloto de Melilla
conservaba dos episodios breves de reach etiquetado como popa. Ambas entradas al
error provenían de bisectrices: una con once barcos y otra con dos. La referencia
instantánea cruzaba el límite de 120° durante cuatro y tres segundos.

El entrenador pidió conservar dos referencias y usar AVG para etiquetar. Se
descarta estimar viento desde los barcos en popa.

- INS para etiquetas: conserva sensibilidad a cada bisectriz, pero también a sus
  fluctuaciones breves. Era el comportamiento anterior.
- Fijar todos los tipos desde el primer instante: podría ocultar una primera
  clasificación incorrecta. No se elige ni se reintroduce la selección fija
  ensayada y revertida anteriormente.
- Promedio final de toda la ceñida: usaría observaciones posteriores al instante
  clasificado. Se elige un promedio acumulado solo hasta el instante procesado.
- Promedio aritmético de grados: falla en el cruce norte, por ejemplo 359° y 1°.
  Se elige el promedio circular mediante suma de vectores unitarios.

## Decisión

`update_upwind_wind` conserva INS con la política del ADR 0016 y acumula AVG
separadamente para cada flota/regata/recorrido/ceñida. Cada bisectriz utilizable
aporta una vez por timestamp, sin ponderar por cantidad de barcos. El eje
provisional y los valores retenidos no son muestras del promedio. En la grilla
de un segundo esto da igual peso a cada segundo con bisectriz; sin grilla es
un promedio de muestras, no un promedio ponderado por duración.

El acumulador mantiene sumas seno/coseno, cantidad de muestras y fechas inicial
y final. Si no tiene muestras o su vector medio se cancela numéricamente
(módulo < `1e-12`), no asigna una dirección arbitraria. El segundo caso se marca
`ambiguous_direction`. Las fuentes de cada bisectriz siguen en los informes
temporales; no se guarda una copia completa de todo el historial dentro del estado.

`rank_fleet_snapshot` conserva la selección y prioridad entre referencias:
bisectriz actual, luego eje, con desempate por soporte e índice. La selección de
ceñidas del siguiente instante usa el AVG previo, coherente con las etiquetas.
Se usa el promedio de la ceñida seleccionada, no una mezcla de varias ceñidas.

Las etiquetas se calculan con ese AVG. Al comenzar otra ceñida, su promedio
empieza vacío: hasta disponer de uno utilizable se conserva el anterior. Reach
y popa no actualizan ninguno de los estimadores. Antes del primer AVG se usa el
eje provisional, con fuente explícita. Un promedio ambiguo conserva la última
referencia utilizable e informa `held_ambiguous_average` y su antigüedad.

La proyección para los puestos de ceñida usa INS. Los campos
`ins_wind_from_deg`, `avg_wind_from_deg` y `avg_wind_status` exponen ambas
referencias. `leg_type_wind_*` documenta la que se usó al clasificar, mientras
`rank_wind_from_deg` documenta la de los escalones. El campo histórico
`wind.wind_from_deg` sigue significando INS. Estados anteriores sin historia del
promedio se rechazan y deben reconstruirse reproduciendo desde el comienzo.

## Verificación

Los tests cubren cruce 359°/1°, una contribución por timestamp aunque cambie la
cantidad de barcos, exclusión del eje y de valores retenidos, cancelación angular,
separación entre INS para puestos y AVG para etiquetas, persistencia en reach,
promedios independientes entre ceñidas y rechazo de estados antiguos. También
verifican que una excursión de INS no habilite un reach si AVG aún lo clasifica
como reach. La identidad de flota/pierna y el orden temporal mantienen sus tests.

Se repitió Race 6 de Melilla sobre las mismas 181.673 filas sincronizadas y
101.877 posiciones clasificables. Referencia del entrenador:
ceñida–reach–popa–ceñida–popa–reach.

| Métrica | INS para etiquetas (ADR 0016) | AVG para etiquetas |
| --- | ---: | ---: |
| Cambios de clasificación durante las piernas | 4 | 0 |
| Posiciones con tipo incorrecto | 106 | 0 |
| Porcentaje incorrecto | 0,104 % | 0 % |

Evidencia local ignorada por Git:
`output/diagnostics/wind-average-labels-melilla/report.json` y `timeline.json`;
comparador `tmp/debug-leg-switch/compare_average_labels.py`. Los informes
registran hashes de datos/código, parámetros, fuentes y ambas referencias.

## Límites

Este resultado valida las etiquetas de una regata contra la revisión del
entrenador, no el viento contra un instrumento ni los puestos oficiales. AVG
puede reaccionar tarde a un borneo sostenido y las primeras muestras pueden
estar sesgadas. No garantiza etiquetas inmutables ni rompe por completo la
dependencia entre la selección de ceñidas y la estimación de viento.

Por decisión del entrenador se deja fuera, por ahora, el corte del 70/80/90 %
u otro porcentaje. Se acumulan bisectrices válidas mientras la ceñida aporta al
estimador; se reevaluará su necesidad al revisar otras regatas. Tampoco se
modifican boyas, sincronización, datos bronze, ni se agrega estimación en popa.
La API de procesamiento devuelve los campos; la exportación CLI de silver aún
no integra estas etapas. No se ejecutaron las 99 regatas.
