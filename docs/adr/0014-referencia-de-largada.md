# ADR 0014: conservar la referencia de largada

Fecha: 2026-11-05. Estado: adoptado para el origen de la primera pierna.

## Evidencia

En Race 6 de Melilla, el 16/08/2026, un extremo reportado de la largada se
desplaza aproximadamente 509 m entre el piloto de 14:20:36 UTC y el primer
cambio observado a reach, a las 14:28:14 UTC. El entrenador confirmó después
de revisar la regata que la marca de largada efectivamente se movió tras la
salida, algo habitual cuando esa marca deja de utilizarse. Este movimiento
no constituye por sí mismo un error de GPS ni corresponde corregirlo en bronze.
El código usaba esa nueva posición como origen de una ceñida ya iniciada:
el eje pasaba de aproximadamente 62° a 92°.

Repetir el instante con el mismo estado previo y los mismos barcos, cambiando
solo la geometría de origen por la disponible al largar, devuelve ceñida:
eje 60,98°, viento 31,14°, diferencia 29,84° en lugar de 61,05°.
Cambiar solamente la posición de Mark 1 no eliminaba el error. No hubo cambio
de pierna de referencia del viento en ese primer caso.

## Alternativas y decisión

- Seguir el tracker en cada instante permite que movimientos posteriores de
  la largada alteren el recorrido ya iniciado; se descarta para este origen.
- Usar una posición promedio de toda la regata mezcla el período de largada
  con desplazamientos posteriores; se descarta.
- Fijar el origen de la primera pierna en la señal de largada es la opción
  elegida. No fija el viento ni fuerza etiquetas para esconder discrepancias.

`add_course_features` acepta `race_start_ms`. Para el origen de la pierna 0,
desde ese instante, toma la última posición de cada extremo disponible en la
señal. Aplica el límite existente de antigüedad (10 s por defecto) respecto
de la señal, no respecto del instante posterior del competidor. Si falta un
extremo, hay conflicto o el dato ya era viejo al largar, conserva el motivo;
no sustituye por una posición futura ni por un extremo aislado.

El pipeline pasa la largada declarada en `races.csv`. Antes de esa señal se
mantiene la consulta temporal original. Otras piernas, destinos y visitas
posteriores al mismo control conservan su política existente.

`geometry_origin_source=reported_at_start` identifica el origen efectivo;
`geometry_origin_reference_timestamp_ms` guarda la señal. `geometry_origin_age_s`
es la antigüedad del dato al consultarlo en esa referencia. Los campos
`geometry_origin_reported_*` mantienen la consulta contemporánea sin sobrescribir
bronze. El esquema nuevo es `silver-partial-7-start-reference`.

## Verificación y límite

Se ejecutó el pipeline sobre una regata del histórico activo de 99, en una carpeta
nueva: `output/silver/step09-start-reference-race`. Retuvo 49.260 de 63.403 filas;
14.143 quedaron fuera por la ventana previa a la largada, sin rechazos nuevos
por esta corrección. Hay 10.907 filas con referencia fijada en la señal.

El caso original quedó corregido. La repetición completa de clasificación, con
2.725 instantes, sigue siendo experimental: las filas de la primera pierna
clasificadas como reach bajan de 901 a 301, pero otras piernas empeoran.
La selección dinámica de ceñidas y la estimación temporal se realimentan entre
instantes; esta corrección geométrica no resuelve esa inestabilidad. No usar
estos puestos como labels validados. No se ejecutó el histórico completo.

Evidencia local ignorada por Git: `tmp/debug-leg-switch/verification.json`
(conteos y hashes), captura original y scripts de reproducción en ese directorio
y `tmp/debug_leg_switch.py`. Tests cubren movimiento posterior, ausencia de datos
al largar, antigüedad, ausencia de consultas futuras y visitas posteriores.
