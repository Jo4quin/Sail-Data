# Aplicación de referencias estimadas a marcas puntuales

Fecha: 2026-10-29. Esquema: `silver-partial-6-estimated-marks`.

Este bloque integra las aproximaciones de `control_estimation.py` en las features
de cancha. Las coordenadas, velocidades y pasos originales del barco se conservan.
Se recalculan longitud del eje, avance, separación lateral y distancias usando
la referencia seleccionada para cada control de origen y destino.

## Regla inicial, explícita y experimental

`qualify_control_references` considera una referencia elegible únicamente si:

1. Es una marca de un solo elemento, no una línea ni una puerta.
2. Hay al menos cinco barcos con posiciones utilizables en sus pasos.
3. El radio P90 de los pasos alrededor de la referencia es <=20 m.
4. El P90 de distancia de los barcos reservados también es <=20 m.
5. La distancia entre los centros medianos de la primera y última mitad temporal
   de los pasos es <=20 m. Con cantidad impar, el paso central no pertenece a
   ninguna de las mitades. Este control evita aceptar algunos grupos que se
   desplazan con el tiempo aunque su dispersión global parezca pequeña.

Los límites son inclusivos. Coordenadas o indicadores ilegibles/no finitos no
son elegibles. El parámetro `--control-reference-radius-m` cambia el límite de
radio y desplazamiento temporal (20 m por defecto), y también el mínimo de
discrepancia explicado abajo. El mínimo de soporte es cinco barcos.

El límite inicial se basa en la revisión de `step07`: de 232 referencias de
marcas puntuales, 219 cumplían ambos P90 <=20 m y 193 ambos P90 <=10 m, antes de
aplicar la comprobación temporal nueva. No es un límite universal para Optimist,
ni una garantía de precisión, ni un umbral usado para eliminar posiciones.

Para cada posición del barco, se consulta primero el control reportado con la
regla temporal existente (última medición anterior/exacta, antigüedad <=10 s).
Si existe una referencia elegible de esa regata, recorrido y **visita/secuencia**:

- Si la posición reportada no está disponible o es inválida/conflictiva, se usa
  la estimación y se conserva el motivo original.
- Si está disponible, se sustituye solo cuando su distancia a la referencia es
  **mayor** que `max(límite_configurado, 3 × max(P90, P90_reservados))`.
- Si coincide con ese límite o está más cerca, se conserva la posición reportada.

El factor 3 es una heurística conservadora, no una probabilidad ni intervalo de
confianza. Impide reemplazar diferencias pequeñas propias del paso alrededor de
la marca. Con P90 de 6 y 8 m, por ejemplo, la discrepancia necesaria es >24 m.
Un campo faltante no se convierte en cero y un índice de visita nunca toma la
referencia de otra visita al mismo control.

Las líneas/puertas mantienen sus extremos reportados. Una nube de pasos por una
puerta no sustituye esos extremos, incluso si es compacta. Los controles sin una
estimación elegible siguen las reglas reportadas anteriores; no se inventa una
referencia para ampliar cobertura.

## Orden del procesamiento

1. Preparar cada barco: exclusiones, tiempos, piernas y revisión/reconstrucción GPS.
2. Normalizar unidades, conservando coordenadas tratadas y originales.
3. Reunir los barcos de la regata y muestrear sus pasos; las participaciones con
   errores de pasos se excluyen como soporte de estimaciones. Los barcos excluidos
   por las reglas previas tampoco aportan posiciones.
4. Estimar y calificar una referencia por control/secuencia.
5. Seleccionar controles reportados o estimados por fila y calcular la geometría.

No se calculan estimaciones con un barco aislado antes de disponer del resto de
la flota. No cambian la interpolación de velocidades ni la revisión de saltos GPS.
`process_race` devuelve las referencias y sus motivos de selección en el informe,
junto con los conteos anteriores. Las referencias se calculan una sola vez por
regata; sus listas de soporte no se repiten en millones de filas.

## Cómo distinguir lo utilizado de lo reportado

Las columnas existentes `geometry_origin_points` / `geometry_destination_points`
y sus estados describen ahora la geometría **utilizada**. Para cada lado hay:

| Sufijo de `geometry_origin_` / `geometry_destination_` | Significado |
| --- | --- |
| `source` | `reported`, `estimated_passages` o `unavailable` |
| `decision` | Motivo: reporte consistente, discrepancia, reporte ausente, sin referencia elegible o línea/puerta conservada |
| `reference_id` | Identificador de la candidata `race_id/route_id/sequence`, si existe, incluso cuando no se utiliza |
| `reference_distance_m` | Distancia entre la marca reportada y la referencia elegible, si ambas están disponibles |
| `reported_status`, `reported_points` | Estado y coordenadas originales del control consultado |
| `reported_source_records`, `reported_age_s` | Registros del CSV de controles y antigüedad de esa consulta original |

Si se usa una estimación, `source_records` de la geometría utilizada queda vacío
y su `age_s` nulo: no corresponde atribuirle una medición reciente del tracker.
Su soporte está en `report.json → races → control_references`, buscando
`reference_id`. Allí están posición, cantidad de barcos, radios, desplazamiento
temporal y referencias a `telemetry.csv.gz` y `control_passings.csv` de bronze.
Las posiciones reportadas y referencias previas no se pierden.

`geometry_uses_estimated_controls` indica si se usó alguna estimación en la fila.
Ese indicador no asegura que todos los otros requisitos geométricos sean válidos;
consultar además `geometry_status`. Una fila sin pierna mantiene sus features nulas.

El informe agrega `control_reference_selection_totals`, referencias por regata y
conteos de fuente/decisión por barco y lado. `geometry_estimated_rows` cuenta filas
con al menos un control estimado; no se debe sumar origen y destino para obtener
ese número, porque una fila puede usar dos estimaciones.

## Límites que siguen vigentes

Todo este cálculo es retrospectivo: una referencia puede usar pasos posteriores
al instante de la fila y datos del propio barco evaluado. La comprobación con
barcos reservados ayuda a revisar la concentración, pero no vuelve independiente
la estimación final ni valida físicamente la ubicación de la boya. No se declara
apta para predicción en vivo ni se entrena un modelo.

Una nube compacta no prueba por sí sola que el paso o el recorrido estén bien
identificados. Movimientos de cancha minoritarios podrían no detectarse con estas
reglas. Las estimaciones aproximan zonas de paso, no centros de boyas con precisión
certificada. La selección puede cambiar entre filas: no se suavizan esos cambios
y no corresponde interpretar un salto de progreso como aceleración del barco.

No se reparan en este bloque líneas/puertas móviles, geometrías degeneradas sin
referencias elegibles, ni otras inconsistencias de pasos. Los avances mayores a
1 o negativos no se recortan, incluso después de sustituir una marca.

## Ejecutar y consultar

```powershell
.\.venv\Scripts\python.exe -m sail_data.pipeline output/dataset/tractrac_raw_optimist_history output/silver/mi-subconjunto-marcas --max-races 2 --control-reference-radius-m 20
```

Omitir `--max-races` para exportar todo el histórico. La carpeta debe ser nueva y
estar fuera de bronze. Las tablas e informe se escriben con el procedimiento
reproducible existente; se agrega el hash de `control_estimation.py` y los parámetros
de selección. No hay nuevas dependencias. Datos y resultados pesados siguen
excluidos de Git.

## Primera verificación real

Se exportaron dos regatas a `output/silver/step08-estimated-marks-subset`:
173.619 filas de entrada, 137.636 conservadas, 35.983 excluidas por las reglas
previas. Se calificaron siete referencias puntuales; las cinco de líneas/puertas
no se utilizaron para reemplazar extremos.

Se usó al menos una marca estimada en 2.269 filas, con 1.990 usos en el origen y
989 en el destino. Se recuperaron las 353 filas con pierna cuya geometría faltaba:
las 82.072 filas con pierna del subconjunto tienen ahora geometría calculable.

En el registro de competidor 122.966 de la regata `6258aa40-...`, el eje pasó de
29,197 m a 541,754 m y el avance de 3,898 a 1,124. El segundo valor sigue siendo
mayor que 1 y se conserva; cambiar la referencia no debe forzar un resultado
predeterminado ni certificar el resto de los datos.

Se compararon las 137.636 filas con `step06-course-subset`: todas las columnas
anteriores ajenas a geometría permanecen idénticas, y las nuevas columnas
`reported_*` conservan exactamente la geometría anterior en filas con pierna.
El archivo de exclusiones también es idéntico. Cada uso de estimación remite a
una referencia puntual elegible existente en el informe. La comprobación local
quedó registrada en `verification.json` junto a la salida.

La suite tiene 140 tests aprobados, incluidos reporte consistente, límite de
discrepancia, referencia dispersa, desplazamiento temporal, falta de posiciones,
puertas, visitas repetidas y exclusión de pasos inválidos del soporte. Ruff y
formato se verifican con la CI existente; no se ejecutó CI remota.

## Auditoría del histórico completo

Se ejecutó `python -m tmp.applied_controls_audit` sobre las 100 regatas con los
valores por defecto. El auxiliar local y el informe están excluidos de Git.
Resultado: `output/diagnostics/step08-estimated-marks-history/report.json`.
Duración: 606,31 s. El informe registra fuentes, hashes de código, parámetros,
referencias, selecciones, conteos por regata/barco y ejemplos. No exporta una
segunda tabla silver completa; el CLI anterior permite hacerlo.

| Medida | Resultado |
| --- | ---: |
| Referencias puntuales elegibles | 219 |
| Referencias rechazadas por dispersión | 13 |
| Referencias de líneas/puertas no aplicadas | 284 |
| Filas con al menos un control estimado | 280.691 |
| Filas con geometría calculable | 5.305.136 |
| Geometrías recuperadas frente a `step07` | 69.035 |
| Cobertura sobre filas con pierna asignada | 94,43 % (antes 93,20 %) |
| Regatas con alguna geometría calculable | 99 de 100 (antes 95) |

Hubo 164.564 usos estimados en origen y 131.864 en destino. De esos usos, 129.382
respondieron a discrepancias y 167.046 a controles no disponibles; una fila puede
tener ambos lados estimados, por lo que esos usos no equivalen a cantidad de filas.
La comprobación temporal no rechazó referencias adicionales en este histórico,
pero está cubierta por un caso de regresión con movimiento temporal.

Siguen sin geometría 313.130 filas con pierna, además de 11 con eje numéricamente
cero. Los valores extremos globales de longitud y ratios siguen presentes en
geometrías que este bloque no resuelve: el mínimo de eje es 0,09074 m y hay
separaciones laterales relativas de alrededor de ±22.330. No se afirma que toda
geometría `available` sea físicamente válida. La validación de extremos de puertas,
controles no elegibles y coherencia de pasos sigue pendiente.

Los 9.528.955 registros de entrada, 7.787.073 conservados, 1.741.882 excluidos y
todos los conteos previos ajenos a geometría coinciden con `step07`. Los hashes
de fuentes son iguales y se verificaron los del código ejecutado al terminar.
Se exportaron dos regatas y se auditaron las 100; queda pendiente la exportación
silver completa de esta versión. No se hicieron commits ni pushes.
