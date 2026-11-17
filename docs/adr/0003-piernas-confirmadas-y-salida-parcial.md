# ADR 0003: piernas confirmadas y primera salida integrada

Fecha: 2026-10-28. Estado: adoptado para el procesamiento retrospectivo.

## Contexto y alternativas

La comparación de velocidades requiere conocer la pierna. Las tablas de origen
contienen un recorrido ordenado y pasos por controles por participante, con
faltantes y algunos horarios inconsistentes.

- Mantener indefinidamente la pierna del último paso permitiría más comparaciones,
  pero confundiría un paso no registrado con un barco todavía en esa pierna.
- Inferir la pierna desde proximidad GPS requeriría definir geometrías de líneas,
  posiciones temporales de marcas y tratamiento de pasos ambiguos.
- Usar solamente intervalos confirmados entre controles consecutivos conserva
  una regla explícita y trazable, con cobertura menor y dependencia del futuro.

## Decisión

Elegimos la tercera alternativa. Se asigna `[paso_origen, paso_destino)` y se
mantiene la secuencia del recorrido cuando una marca se repite. Una secuencia
de pasos temporalmente inconsistente deshabilita la asignación para ese barco
en esa regata, sin descartar su telemetría para otros usos.

La salida integrada conserva originales, valores tratados, referencias y flags
en CSV/gzip; las exclusiones se escriben en una tabla separada. JSONL duplicaría
los nombres de campo por fila; Parquet aportaría tipos y compresión columnar,
pero añadiría dependencias a un bloque que ya funciona con la biblioteca estándar.
CSV/gzip mantiene compatibilidad con bronze. Se documentan tipos, listas JSON y
celdas vacías para evitar confundir ausencia con cero. Se podrá revisar el formato
al estabilizar el esquema de features.

## Consecuencias

No se necesita estimar piernas mediante giros ni implementar viento/modelos.
Las etiquetas de pierna y las decisiones de limpieza que dependen de ellas
son retrospectivas. La validación con datos reales deberá medir por separado
posiciones sin pierna por límites temporales, faltantes y conflictos.
Se publica el alcance como `silver-partial-1`, sin afirmar que las velocidades
sin comparación estén verificadas ni que ya exista el conjunto completo de features.
