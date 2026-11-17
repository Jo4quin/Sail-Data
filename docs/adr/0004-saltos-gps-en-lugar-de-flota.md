# ADR 0004: sustituir comparación de flota por revisión de GPS

Fecha: 2026-10-28. Estado: adoptado como criterio de trabajo, umbrales experimentales.

## Motivo

La regla porcentual de flota marcó casos con velocidades casi nulas y diferencias
posiblemente reales. El entrenador pide revisar los saltos de coordenadas y
conservar velocidades altas coherentes con el desplazamiento del propio barco.
Sustituye la parte de detección de velocidades de ADR 0002 y su dependencia de
una pierna para poder comparar; la asignación de piernas sigue siendo una feature.

## Alternativas

- Eliminar o reemplazar todo lo superior a P95 convertiría velocidad alta en error
  por definición y dañaría aceleraciones reales.
- Asumir una distribución normal o entrenar un detector añadiría supuestos o
  etiquetas todavía inexistentes. No se entrena un modelo en este bloque.
- Seleccionar candidatos por cuantil y exigir además un patrón de desvío extremo
  y regreso permite una regla geométrica explícita, aunque no elimina toda ambigüedad.

## Decisión y límites

Elegimos la tercera alternativa, con las fórmulas y parámetros de [gps.md](../gps.md).
Se mantiene original y corregido por separado y se recalculan los dos intervalos
adyacentes a un punto reconstruido. Se excluyen de la corrección contextos
discontinuos, transiciones de pierna conocidas y patrones de varios puntos dudosos.

Los cuantiles no representan probabilidades de fallo del sensor. Las correcciones
son retrospectivas y deben revisarse con evidencia real. Reportada y derivada de
GPS no se consideran mediciones independientes. Que las coordenadas sean coherentes
no garantiza que la velocidad reportada lo sea: se conserva su discrepancia como
columna, sin alterar coordenadas sanas para forzar la coincidencia.

`flag_fleet_speeds` queda identificado como experimento anterior y fuera del pipeline.
Las salidas previas se preservan como antecedentes, sin sobreescritura ni mezcla de
versiones. No se heredan umbrales del repositorio antiguo.
