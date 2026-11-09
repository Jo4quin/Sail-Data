# ADR 0013: tipo de pierna por eje relativo al viento

Actualización 06/11/2026: se retira la fuente de una bordada calibrada según el
[ADR 0016](0016-viento-sin-seguimiento-de-una-bordada.md). La prioridad vigente es
bisectriz actual y luego eje provisional; sin candidato, conservar el viento.

Actualización 08/11/2026: el [ADR 0017](0017-promedio-de-viento-para-etiquetar-piernas.md)
usa AVG para clasificar y seleccionar las ceñidas del siguiente instante, mientras
INS sigue definiendo los escalones de ceñida. El resto registra la política inicial.

Fecha: 2026-11-03. Estado: adoptado como clasificador geométrico experimental.

## Contexto y alternativas

Los puestos necesitan elegir entre escalones, avance sobre el eje y distancia
al control. La asignación de pierna mediante pasos por controles no determina
si se navega en ceñida, reach o popa.

- Reconocer primero familias completas de recorridos exige plantillas y variantes.
  Se difiere: el entrenador priorizó derivar tipos con el viento estimado en ceñida.
- Clasificar por el rumbo individual cambiaría la etiqueta durante maniobras.
  Se elige el eje común entre centros de controles, consistente con la geometría.
- Forzar etiquetas cuando falta viento/geometría ocultaría incertidumbre. Se
  conserva tipo nulo con motivo. El eje no se usa para autoconfirmar una ceñida.

## Decisión

Una función geométrica independiente clasifica el ángulo menor entre el eje de
la pierna y el viento FROM recibido. El entrenador aprobó probar ceñida hasta
60°, reach entre 60° y 120°, y popa desde 120°, con límites configurables.
El cálculo reutiliza la misma convención de plano local y puntos medios que
el resto del procesamiento. Registra ángulo, viento y umbrales junto al tipo.

La conexión temporal se ofrece en `rank_fleet_snapshot` y el paso de pipeline
`process_fleet_rankings`. Una ceñida inicial confirmada evita inferencia circular.
Las siguientes ceñidas candidatas se identifican con el viento anterior; sus
estimaciones actuales alimentan la clasificación final. Se usa una referencia
común por flota: bisectriz antes que bordada calibrada, antes que eje; se desempata
por soporte y luego por índice. Esta política determinista evita promediar
arbitrariamente estimaciones potencialmente distintas de varias zonas.

Sin actualización se conserva el valor anterior con antigüedad explícita. Los
puestos permanecen separados por pierna y se retienen filas no clasificables.
Se eligió un paso de pipeline explícito para verificar el flujo antes de cambiar
el esquema de exportación y la sincronización temporal a la vez.

## Consecuencias

Se prueba el flujo de clasificación y puestos sin mezclarlo aún con sincronización ni exportación.
El llamador debe registrar la procedencia del viento y seleccionar la referencia
temporal adecuada. Una ceñida de referencia declarada sigue siendo necesaria
para iniciar el estimador: el clasificador no resuelve esa identificación.
No determina familias de recorridos, desmarques, maniobras ni cambios de control.
Los casos próximos a los límites pueden cambiar de etiqueta con pequeñas
variaciones del viento; no se agregó histéresis ni precisión ficticia.
