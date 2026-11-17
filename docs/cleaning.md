# Primer bloque de limpieza: tiempo y velocidad

Estado: funciones reutilizables implementadas e integradas en una silver parcial.
**Actualización:** la regla de mediana de flota quedó fuera del pipeline activo
por decisión del entrenador. `flag_fleet_speeds` se conserva como experimento
anterior, pero no se llama en la ejecución actual. Ver [revisión GPS](gps.md).
Consultar [pipeline.md](pipeline.md) para ejecutar la integración y conocer sus
resultados actuales. Las secciones de ensayos de este documento describen los
experimentos anteriores a esa integración.
Reglas acordadas con el entrenador en esta conversación. No se modificó bronze.
Las decisiones nuevas de reconstrucción sustituyen la restricción inicial de
no interpolar automáticamente, únicamente en los casos aquí especificados.

## Funciones

`prepare_trajectory(records)` recibe los registros de un único barco en una
regata con `source_record` (encabezado CSV = 1). Conserva los campos de origen,
ordena por timestamp entero y agrega:

- `timestamp_ms`: Unix en ms como entero; el campo original queda intacto.
- `delta_t_ms`: diferencia respecto de la observación previa ordenada; la
  primera no tiene intervalo. Es descriptivo, no implica continuidad útil.
- `segment_id`: aumenta cuando la separación supera 10.000 ms.
- `interval_usable`: indica si el intervalo existe y no supera 10.000 ms.
- `speed_kmh_parsed` y `speed_input_issue`: velocidad numérica finita y no
  negativa, o `None` con motivo `missing`/`invalid`.

Devuelve las filas, el mayor intervalo, parámetros y `exclusion_reason`.
Si el mayor hueco **ordenado** es estrictamente mayor a 72.000.000 ms (20 h),
la participación completa queda excluida por `gap_over_20h`. No afecta otras
regatas del mismo competidor y no borra archivos. El consumidor debe separar
esa participación antes de comparar flotas o reconstruir. Se conservan sus
filas para trazabilidad. Timestamp ilegible, clave duplicada o identidades
mezcladas producen un error explícito; no se elige una posición silenciosamente.

`flag_fleet_speeds(records, delta_fraction=0.5, minimum_boats=3)` recibe filas
preparadas de participaciones no excluidas. Requiere una asignación confiable de
`route_id` y `leg_index` por observación. `leg_index` es el índice entero no
negativo del control de origen de la pierna en la secuencia del recorrido;
no es `control_id`, una etiqueta genérica como ceñida/popa ni la secuencia de
un paso sin validar su correspondencia con el recorrido.

Compara exclusivamente la misma `(race_id, route_id, leg_index, timestamp_ms)`:

`límite_kmh = mediana(velocidades originales válidas del grupo) × (1 + delta)`

Marca `speed_suspect` si la velocidad es estrictamente mayor que el límite.
Una igualdad al límite no se marca; se usa tolerancia relativa `1e-12` solo
para el redondeo binario numérico. El grupo incluye al barco evaluado. No se
usan velocidades reconstruidas, ventanas temporales ni barcos de otras piernas.
El mínimo de tres barcos es una condición técnica configurable; no garantiza
por sí sola que la mediana represente bien las condiciones locales.

Estados de `speed_detector_status`:

- `evaluated`: grupo con al menos tres velocidades y mediana positiva.
- `unknown_leg`: recorrido o pierna no disponible/confiable; no comparar.
- `insufficient_boats`: no hay al menos tres mediciones válidas simultáneas.
- `zero_median`: mediana cero; no se adopta un umbral absoluto alternativo.

Los estados no evaluables no significan que la velocidad sea correcta.
Se conserva la observación sin marcarla por este detector. Prelargada, llegada
y pasos ambiguos necesitan tratamiento explícito al asignar piernas; no se
debe inventar una pierna para habilitar esta comparación. El 50 % es experimental.

`reconstruct_speeds(records)` recibe un único barco-regata ordenado y no excluido:

- Mantiene velocidades originales válidas que no fueron marcadas sospechosas.
- Para faltantes, inválidas o sospechosas, busca mediciones originales válidas
  a ambos lados. Interpola linealmente respecto del tiempo:
  `v(t) = v0 + (v1 - v0) × (t - t0) / (t1 - t0)`.
- El límite se aplica a la **separación completa entre ambos apoyos**, no a
  diez segundos por lado. Hasta 5 s: `linear`; más de 5 y hasta 10 s inclusive:
  `linear_extended`. Si supera 10 s: `unavailable_gap` y valor `None`.
- Si solo hay apoyo de un lado (inicio o final), usa su valor hasta 10 s de
  distancia: `nearest_edge` o `nearest_edge_extended`, según supere 5 s.
  No se aplica ese recurso unilateral dentro de un hueco con dos apoyos lejanos.
- Sin ningún apoyo: `unavailable_no_anchor`. Los valores reconstruidos nunca
  se convierten en apoyos para extender artificialmente un tramo.

Agrega `speed_kmh_clean`, `speed_quality`, `speed_reference_records` y
`speed_uses_future_data`. Preserva `speed_kmh` y el motivo original. Interpolar
usa información posterior; copiar desde el futuro en el inicio también. Estas
variables no deben presentarse como disponibles en vivo. Aún no se detectan
viradas: una reconstrucción puede ocultar una caída de velocidad real.

No se generan nuevas filas en una grilla temporal, no se reconstruyen todavía
coordenadas ni se interpolan ángulos. Esta función es solo para velocidad.
Un intervalo largo no invalida automáticamente cada dato a sus extremos: corta
las features que dependan de continuidad. Para ML, un `None` representa una
feature no disponible y debe acompañarse de su máscara/motivo; no equivale a
velocidad cero ni obliga a eliminar la fila para todas las demás features.

## Uso de las funciones

No requieren dependencias de ejecución adicionales. La futura integración debe:

1. Adjuntar referencias de origen y preparar cada barco-regata.
2. Separar participaciones excluidas y conservar sus motivos.
3. Conservar desde largada declarada menos 30 segundos, inclusive. No sustituir
   una largada faltante. Reiniciar el intervalo de la primera fila conservada.
4. Asignar recorrido/pierna a cada instante con las relaciones validadas.
5. Comparar las velocidades simultáneas entre barcos en la misma pierna.
6. Reconstruir por barco-regata y exportar valores originales, flags y referencias.

La asignación de piernas y la exportación parcial están implementadas en
`sail_data.legs` y `sail_data.pipeline`. Las normalizaciones restantes,
coordenadas y features de navegación siguen pendientes.

## Verificación y ensayos realizados

Los 44 tests (22 del diagnóstico y 22 de este bloque) pasan con Python 3.15.2.
Se comprobó también Ruff sobre `sail_data` y `tests`. CI sigue configurado para
Python 3.12; los problemas previos de formato/imports de los scripts de extracción
se mantienen sin cambios. No se ejecutó CI remoto ni se hicieron commits/pushes.

Se ejecutó un arnés local no versionado en `tmp/cleaning-trial/run_trial.py`,
primero sobre 2 regatas y luego sobre las 100, sin exportar un dataset silver.
La corrida completa examinó 9.528.955 posiciones en 140,33 s. Los SHA-256 del
CSV comprimido, metadatos de regatas y manifiesto coincidieron antes/después.

La regla temporal identificó cuatro participaciones en la regata
`65111e90-0933-013c-b41e-342e996a9920`, que suman 4.814 registros:

| competitor_id | Filas | Mayor hueco ordenado, segundos |
| --- | ---: | ---: |
| ba3b7550-0629-013c-6d43-342e996a9920 | 1.226 | 73.656 |
| ba4c8510-0629-013c-6d4c-342e996a9920 | 1.211 | 73.658 |
| b91163c0-0629-013c-6cb3-342e996a9920 | 1.150 | 73.658 |
| b92cd650-0629-013c-6cbf-342e996a9920 | 1.227 | 73.662 |

Durante ese ensayo se corrigió el criterio del detector: debe comparar solo
barcos en la misma pierna. Los ensayos iniciales mezclaban piernas, y uno fue
anterior a corregir la igualdad del umbral ante redondeo numérico. Sus informes
`step02-subset`, `step02-history` y `step02-subset-final` llevan el estado
`superseded_speed_results_do_not_use`. Sus tasas de sospechosos/reconstruidos no
deben usarse para validar ni adoptar el 50 %. La regla temporal no cambió.

Después de la corrección, se ejecutaron las funciones actuales sobre las primeras
dos regatas: 173.619 entradas, 35.983 anteriores al corte de prelargada y 137.636
posiciones candidatas. Todas quedaron como `unknown_leg` para el detector, porque
bronze no contiene asignación de piernas. **Cero evaluadas no significa cero
errores.** Esta corrida verifica que no se comparan barcos sin conocer su pierna.
Informe local: `output/cleaning/step02-same-leg-subset/trial_report.json`.

No se repitió el histórico completo con el detector corregido: falta asignar
piernas. Los tests sintéticos verifican su separación entre regatas, recorridos,
piernas repetidas y timestamps, además de los límites temporales, conflictos,
datos faltantes, extremos y preservación de originales.
