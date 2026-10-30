# Diagnóstico de boyas y referencias estimadas por pasos

Fecha: 2026-10-28. Se investigaron los fallos de geometría de `step06` sin
reescribir bronze ni reutilizar código del repositorio anterior.

Este documento conserva el diagnóstico y los resultados de `step07`. La
[integración posterior de referencias en las features](estimated_marks.md) ya
está implementada para marcas puntuales; las restricciones a líneas/puertas
siguen vigentes.

## Causa confirmada: dos formas de identificar una posición de control

El CSV histórico llama `positioned_item_id` al primer valor de cada mensaje
decodificado de posiciones de controles. En realidad hay dos representaciones:

- Identificador del elemento físico: coincide con un `positioned_item_ids` del recorrido.
- Identificador del control acompañado de un índice de extremo, 0 o 1, en
  `decoder_aux_value`. En una puerta, los dos extremos comparten control e instante.

La extracción `scripts/tractrac_dataset/build_raw_dataset.mjs`, alrededor de la
línea 388, nombraba siempre ese primer valor como elemento. El índice geométrico
de Sail Data heredó ese supuesto y no usaba el auxiliar. Así se confundían dos
extremos válidos con posiciones conflictivas de una sola boya, y los identificadores
de controles no se encontraban entre los elementos del recorrido.

Se comprobó con los `config.json` y `decoded.json` originales conservados en caché.
Además, el worker descargado contiene `addControlPosition(control, mark1, 0)` y
`addControlPosition(control, mark2, 1)`, que llegan a la misma estructura de mensajes.
Los hashes de estas evidencias están en
`output/diagnostics/step07-buoy-review/root_cause_evidence.json`.

Caso reproducido: regata `53f3bc10-6fff-013d-b828-342e996a9920`.
El control Start `08947cf0-6d90-013d-a303-342e996a9920` aparece en la telemetría,
pero su recorrido enumera los elementos `7a0c2630-...` y `7a41f9b0-...`.
El índice 0/1 permite relacionarlos sin usar nombres o proximidad espacial.
Las 7.062 filas de controles de esa regata se resuelven de esa manera.

## Corrección implementada

`resolve_control_identities` interpreta ambas representaciones antes de construir
el índice temporal. Conserva los campos crudos y agrega el identificador resuelto,
el modo y referencias de `routes.csv`. Solo acepta correspondencias exactas de
la misma regata y un extremo válido. Un mapeo ambiguo, desconocido o con índice
ilegible permanece explícitamente sin resolver. Las visitas repetidas idénticas
al mismo control no crean ambigüedad.

`build_control_tracks` utiliza ese identificador resuelto. Los conteos incluyen
`identity:item_id`, `identity:control_id_and_endpoint` y problemas de identidad.
El pipeline usa el esquema `silver-partial-5-control-identities`; no cambia el CSV
original ni elimina conflictos reales entre mediciones del mismo extremo.

La prueba de regresión reproduce dos extremos de un control en el mismo instante,
los resuelve, construye el índice y calcula la geometría. También se comprobó el
caso real que antes no encontraba los elementos. No se modificó el extractor
histórico ni su caché: el significado corregido se aplica en el procesamiento.

## Otra causa: el instante elegido para representar la cancha

Corregir identificadores no garantiza que cualquier coordenada posterior del
tracker represente la marca por la que pasó el barco. En la regata
`6258aa40-7b55-013f-6a2f-04421a259aad`, a las 13:12:10 UTC los trackers de las
marcas 1 y 2 están separados unos 29,20 m. Sin embargo, los pasos de 53 barcos
se concentran alrededor de dos referencias separadas unos 541,75 m.

| Evidencia | Marca 1 | Marca 2 |
| --- | ---: | ---: |
| Barcos con posición en el paso | 53 | 53 |
| Radio que contiene 90 % de los pasos alrededor de la mediana | 6,19 m | 8,85 m |
| P90 de distancia de barcos reservados a una referencia calculada con los otros | 5,89 m | 7,83 m |
| Mediana del cambio absoluto de rumbo en torno al paso | 44,54° | 31,32° |

Esto respalda una buena aproximación de la zona de paso. No demuestra por sí solo
si el tracker se trasladó con una boya, estaba en una embarcación de apoyo o hubo
otro error de origen. No se ha validado esa causa física. Los radios anteriores
son dispersión de los barcos, **no error de posición de una boya medida de forma
independiente**. Los propios pasos de TracTrac podrían haberse calculado utilizando
GPS/controles; no se presupone independencia estadística.

El gráfico local `output/diagnostics/step07-buoy-review/comparacion-boyas.html`
muestra las posiciones de pasos, las medianas y los trackers en ese instante.

## Cómo se estima una referencia

Se implementaron dos funciones separadas:

1. `sample_control_passages`: obtiene la posición de cada barco en su paso
   registrado, con dato exacto o interpolación entre apoyos de hasta 10 s en total.
   No extrapola. Usa coordenadas tratadas de silver, conserva referencias a
   telemetría/pasos y marca ausencia de apoyos o pasos duplicados. Calcula, cuando
   hay apoyos, el cambio de rumbo entre los desplazamientos de los 15 s anteriores
   y posteriores al paso. Un cambio de rumbo en cualquier otro sitio no identifica
   automáticamente una boya: puede ser una virada o trasluchada dentro de la pierna.
2. `estimate_control_references`: agrupa por regata, recorrido y secuencia; cada
   barco aporta como máximo una posición. Con al menos cinco barcos propone la
   mediana de latitud y longitud (desenvolviendo ±180°), registra dispersión mediana
   y P90, cantidad de barcos, ventana temporal y cambios de rumbo. Visitas repetidas
   a una marca se mantienen separadas. El mínimo de cinco es un parámetro inicial
   de soporte, no un umbral de limpieza ni una probabilidad de acierto.

Para una comprobación adicional se ordenan los barcos por identificador, se
reserva uno de cada dos y se calcula la referencia con los restantes. Las
distancias de los reservados muestran si otros barcos pasan cerca, sin usar su
posición para ajustar esa referencia. No es una evaluación independiente contra
boyas conocidas ni un modelo predictivo.

Los resultados son `candidate_for_review` o `insufficient_boats`. Una nube amplia
puede indicar movimiento de la cancha, problemas de pasos o una línea/puerta
ancha. No se descartan automáticamente los barcos alejados para reducir el radio.

En una marca puntual, el centro de los pasos aproxima su zona. En una línea o
puerta, la mediana solo representa dónde pasó la flota: **no recupera sus extremos
ni necesariamente su punto medio**, porque los barcos pueden preferir un lado.
No se inventan esos extremos. La reconstrucción por cambios de rumbo sin pasos
registrados queda pendiente, al igual que una regla para aplicar automáticamente
las referencias estimadas en lugar de los trackers móviles.

## Ejecutar la revisión

El procesamiento normal ya resuelve las identidades. Para generar aproximaciones
separadas a partir de una salida silver completada:

```powershell
.\.venv\Scripts\python.exe -m sail_data.control_review output/dataset/tractrac_raw_optimist_history output/silver/step06-course-subset output/diagnostics/mi-revision-boyas
```

La carpeta de salida debe ser nueva, fuera de bronze y silver. `--min-boats 5`
permite configurar el soporte. El comando valida que rutas y pasos coincidan con
los hashes registrados por silver y que su telemetría coincida con el informe
completado. Lee por regata y escribe `report.json` con muestras, referencias,
dispersión, parámetros y hashes. Vuelve a verificar que las entradas no cambien.

La ejecución local del comando anterior en `step07-reference-subset` obtuvo
667 posiciones de paso y 4 sin apoyo temporal suficiente. No modificó las
trayectorias, velocidades ni las features geométricas ya exportadas.

La auditoría del histórico usa el auxiliar local `python -m tmp.buoy_audit` y
guarda resultados en `output/diagnostics/step07-buoy-review`. Reprocesa las
funciones del pipeline con la corrección de identidades, estima las zonas de paso
y compara cada paso con la boya o segmento reportado en ese instante. Conserva
informes por regata y un informe global; no exporta otra silver completa.

Código, reglas, tests y ADR van en el repositorio; datos, informes, gráfico,
auxiliares de diagnóstico y cachés permanecen fuera de Git. No se hicieron commits.

## Resultado global confirmado el 29/10/2026

La auditoría terminó sobre las 100 regatas y 9.528.955 posiciones de entrada,
en 1.074,44 s. Se conservaron los mismos 7.787.073 registros y todos los conteos
anteriores de limpieza. Los hashes de las fuentes coinciden con `step06` y los
del código ejecutado coinciden con los módulos al terminar esta revisión.

| Medida | Antes de resolver identidades | Después |
| --- | ---: | ---: |
| Posiciones con geometría calculable | 2.144.845 | 5.236.101 |
| Cobertura sobre 5.618.277 posiciones con pierna | 38,18 % | 93,20 % |
| Regatas con alguna geometría calculable | 51 | 95 |
| Claves conflictivas de posiciones de controles | 179.735 | 68 |

Se resolvieron 1.349.465 posiciones mediante control más extremo y 469.384 por
identidad directa del elemento. Permanecen 382.165 posiciones de competidores
con pierna pero sin geometría disponible y 11 con eje numéricamente cero. La
antigüedad de posiciones de controles es ahora la limitación predominante de
disponibilidad. Los movimientos de trackers y ejes casi nulos requieren otra
validación: el 93,20 % indica posibilidad de calcular, no exactitud certificada.

La estimación generó 516 referencias por control y visita, todas con al menos
cinco barcos. De las 232 correspondientes a marcas puntuales, 196 tienen P90 de
radio de pasos <=10 m y 219 <=20 m. La mediana de esos radios P90 es 5,06 m;
la mediana de P90 sobre barcos reservados es 5,35 m. Esas cifras describen
concentración/reproducibilidad de los pasos, no precisión física independiente.

Las referencias se exportaron además a
`output/diagnostics/step07-buoy-review/control_references.csv`, con ubicación,
dispersión, soporte, referencias y comparación con la geometría reportada.
Las 284 referencias de líneas/puertas se conservan como zonas de paso, no como
reconstrucciones de sus extremos. No se aplicaron automáticamente a silver.

Verificación final: 125 tests aprobados, Ruff y formato correctos en `sail_data`
y `tests`. Se ejecutó el comando de revisión sobre dos regatas y se auditaron
las funciones de procesamiento/estimación sobre las 100. No se exportó una nueva
silver completa ni se ejecutó CI remota. Las decisiones siguientes son cómo
usar estas referencias en la geometría de marcas puntuales y cómo validar o
reconstruir líneas/puertas cuando se mueven los trackers.
