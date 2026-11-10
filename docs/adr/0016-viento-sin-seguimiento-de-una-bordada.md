# ADR 0016: conservar el viento cuando falta una bordada

Fecha: 2026-11-06. Estado: adoptado por decisión del entrenador.
Sustituye el seguimiento por diferencia angular del ADR 0012.

## Contexto y alternativas

En la versión sincronizada de Race 6 de Melilla, nueve de once transiciones de
tipo coincidían con viento actualizado por uno o dos barcos. La revisión de
posiciones y pasos mostró que quedaban pocos barcos en esa ceñida, no simplemente
que faltaran timestamps. A +15:09 había diez barcos en la segunda ceñida, todos
en una bordada; otros 43 todavía estaban en la popa anterior y cuatro en el reach.

- Seguir una bordada mediante su offset calibrado permite actualizar sin la
  opuesta, pero puede interpretar sus maniobras como cambios del viento. El
  entrenador decidió retirar este comportamiento, incluso con diez barcos.
- Volver al eje cada vez que falta una bordada sustituiría una estimación previa
  por geometría aunque la ausencia fuera breve. No es la regla elegida aquí.
- Conservar el último viento, con antigüedad explícita, es la alternativa elegida.

## Decisión

Se elimina la rama `single_tack_offset` de `update_upwind_wind`. Una bisectriz
utilizable sigue actualizando el viento; sin ambas bordadas se devuelve
`held_previous`, cero barcos de apoyo nuevo y la fecha de la última actualización.
La antigüedad aumenta durante segundos consecutivos sin bisectriz. Los grupos y
exclusiones actuales se mantienen como diagnóstico, no como apoyos nuevos.

Antes de obtener la primera bisectriz de una ceñida se mantiene el eje provisional
ya existente. Cuando reaparecen ambas bordadas utilizables se vuelve a estimar.
No se cambia el mínimo de un barco por bordada ni los otros controles de calidad.
Los offsets anteriores quedan como trazabilidad del estado, pero no se usan para
desplazar el viento con una sola bordada. La prioridad de flota queda bisectriz
actual, luego eje; sin candidato se conserva el viento común anterior.

No se reintroduce la referencia fija de selección que el entrenador pidió
revertir. Tampoco se promedian rumbos en tres segundos ni se fijan etiquetas.
Para evaluar esta política deben reproducirse los instantes desde el inicio;
los resultados históricos y estados generados con el modo anterior no son una
corrida de esta versión.

## Verificación

Los tests nuevos reprodujeron primero el comportamiento anterior: con uno o diez
barcos en una bordada el viento cambiaba de 150° a 130°. Ahora conserva 150°, con
edad y sin nuevos apoyos; al volver ambos rumbos actualiza mediante bisectriz.
Se ajustaron los tests del contrato anterior, incluidos cruce por norte, cambio
de lado, orden de registros, conservación del estado, recalibración y puestos.

La repetición completa usó las mismas 181.673 filas sincronizadas de Melilla,
con 101.877 posiciones clasificables y secuencia validada por el entrenador:
ceñida–reach–popa–ceñida–popa–reach.

| Métrica | Anterior | Sin seguimiento de una bordada |
| --- | ---: | ---: |
| Cambios de tipo | 11 | 4 |
| Posiciones clasificadas con tipo incorrecto | 8.888 | 106 |
| Porcentaje de posiciones clasificadas con tipo incorrecto | 8,724 % | 0,104 % |

Quedan dos episodios de reach clasificado como popa, cada uno con entrada y
retorno a su tipo: +15:12 a +15:16 (cuatro segundos, 16 posiciones) y +27:00 a
+27:03 (tres segundos, 90 posiciones). En ambos se usó una bisectriz: el primero
con once barcos al comenzar y el segundo con dos. Eliminar el seguimiento por
una bordada no elimina todos los errores.

Evidencia local, excluida de Git:
`output/diagnostics/wind-hold-single-tack-melilla/report.json` y `timeline.json`.
Incluye parámetros, hashes de fuente/código y todas las transiciones. Comparador:
`tmp/debug-leg-switch/compare_hold_single_tack.py`. No se regeneró silver ni se
ejecutaron las 99 regatas; esta prueba no mide exactitud contra viento instrumental.

## Límites y siguiente decisión pendiente

Conservar una estimación puede omitir un cambio real del viento mientras falta
la otra bordada. Se informa antigüedad sin inventar un plazo de vencimiento.

El entrenador propuso volver al eje geométrico cuando una proporción de la flota
ya haya pasado la marca final de la ceñida. Ese corte todavía no se implementa:
están pendientes el porcentaje o el ensayo de 70/80/90 %, y la elección entre
largada–primer barlovento o el eje de cada ceñida para las piernas posteriores.
