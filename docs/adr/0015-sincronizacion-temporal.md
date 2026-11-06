# ADR 0015: comparar barcos sobre una grilla común de un segundo

Fecha: 2026-11-05. Estado: adoptado para procesamiento histórico.

## Problema y alternativas

En la muestra de Melilla, 48.135 intervalos entre posiciones duran 3 segundos.
Los barcos reportan en segundos distintos. Comparar solo timestamps originales
idénticos dejaba afuera barcos con datos cercanos y hacía cambiar el conjunto
de observaciones del viento a cada instante.

- Mantener solo timestamps originales evita interpolación pero pierde cobertura.
- Arrastrar la última posición mantiene barcos detenidos artificialmente hasta
  el siguiente mensaje, afectando velocidades y separaciones.
- Redondear tiempos cambia el instante de observaciones y puede crear duplicados.
- Interpolar posiciones entre observaciones cercanas permite compararlas en el
  mismo instante y conservar referencias a ambos extremos. Es la opción elegida.

No se interpolan ángulos de rumbo ni se detectan maniobras en este bloque.

## Reglas

La grilla está alineada a segundos Unix enteros. Para cada barco empieza en el
primer segundo entero dentro de su intervalo observado y termina en el último.
No extrapola. La entrada preparada y bronze permanecen intactos; observaciones
fuera de grilla siguen disponibles allí y se contabilizan por separado.

Una observación válida que cae sobre la grilla conserva su posición exactamente.
Para un segundo intermedio se usan exclusivamente las observaciones adyacentes
originales, con separación total de hasta 10 segundos, ambas con posición válida,
en la misma pierna confirmada y el mismo segmento. No se saltan observaciones
inválidas para buscar otras más lejanas. La interpolación es lineal en latitud y
longitud local, desenvolviendo la longitud al cruzar ±180°. Es una aproximación
de movimiento uniforme en intervalos cortos, no una reconstrucción de maniobras.

El entrenador confirmó no reconstruir segundos entre observaciones a distintos
lados de un paso por boya. También quedan faltantes los intervalos sin pierna
confirmada, con coordenadas inválidas, cambio de segmento o separación excesiva.
Se emite una fila con motivo y posición nula; no se transforma ausencia en cero.

Rumbo y velocidad GPS se recalculan entre posiciones válidas de segundos
consecutivos de una misma pierna y segmento. No se atraviesa un hueco ni un paso
por boya. El primer punto después de una interrupción no tiene velocidad/rumbo
derivado. La velocidad cero es válida; una posición inmóvil no determina rumbo.
Las velocidades reportadas originales no se sustituyen por velocidad GPS;
las filas nuevas no inventan una velocidad reportada.

Las features geométricas se recalculan con controles disponibles al instante
común y las referencias estimadas durante la preparación original. Se mantiene
la política de largada del ADR 0014. No se estiman boyas nuevamente usando las
filas interpoladas ni se copian distancias de otro segundo.

## Trazabilidad y límites

`source_record` se conserva en observaciones y es nulo en filas nuevas.
`sync_source_records`, `sync_anchor_timestamps_ms` y `sync_anchor_gap_ms`
identifican los extremos. `sync_position_status` distingue observado, interpolado
y faltante; `sync_missing_reason` explica los faltantes.

`gps_position_reference_records` conserva las dependencias de posición, incluidas
las de reparaciones GPS anteriores. `sync_kinematic_source_records` reúne las
dependencias de ambos puntos usados para rumbo/velocidad. Los campos
`sync_*_available_at_ms` y `sync_*_uses_future_data` indican cuándo estuvo
disponible esa información; pueden ser nulos si faltan referencias temporales
de una reparación anterior. Un dato futuro respecto de un segundo puede ya ser
conocido en el siguiente: la disponibilidad se compara con cada timestamp.

Interpolación temporal y reparación GPS son distintas: el viento acepta la
primera entre observaciones válidas, pero mantiene la exclusión de intervalos
que usan posiciones reparadas. Los apoyos del viento conservan esta trazabilidad.

El resultado es retrospectivo. No se debe presentar como una inferencia en vivo
ni usar sus features como si toda la información hubiera estado disponible en
ese instante. Interpolar un intervalo con una virada puede aproximar su giro
por una recta; esta etapa no garantiza que el rumbo sea representativo del viento.

## Alcance

`synchronize_positions` hace el muestreo y `synchronize_fleet` lo conecta con la
geometría. La ejecución de viento/puestos sigue siendo una etapa explícita.
No se modifica automáticamente el exportador silver base ni se sincronizan las
99 regatas en este bloque. Ver [uso y resultado del piloto](../synchronization.md).
