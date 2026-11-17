# ADR 0012: seguimiento del viento en ceñida con una bordada calibrada

Actualización 06/11/2026: el [ADR 0016](0016-viento-sin-seguimiento-de-una-bordada.md)
sustituye la actualización por una bordada: ahora se conserva el viento anterior.
El resto de este documento registra la decisión histórica.

Fecha: 2026-11-03. Estado: adoptado para el estimador temporal y los puestos.

## Contexto

Al largar todos los barcos pueden estar en una amura; al comenzar una nueva
ceñida puede haber un solo barco en esa pierna. Exigir tres barcos en cada
bordada dejaba sin viento y sin puestos esos instantes. El entrenador definió
una aproximación provisional por geometría y una actualización temporal que
aprovecha el ángulo de ceñida aprendido mediante una bisectriz anterior.

## Alternativas

- Calcular un viento por toda la ceñida: descartado; mezcla instantes y no sigue
  las variaciones que el entrenador necesita representar.
- Dejar siempre el viento nulo sin ambas bordadas simultáneas: descartado para
  el flujo de puestos; se conserva como comportamiento del estimador estricto.
- Volver al eje de las marcas o congelar el último viento cuando queda una
  bordada válida: descartado una vez calibrado. Si esa bordada cambia su rumbo,
  se actualiza el viento conservando su diferencia angular firmada aprendida.
- Estimar libremente un ángulo de ceñida sin calibración: descartado. Antes de
  observar ambas bordadas se usa el eje de la pierna como aproximación explícita.

## Decisión

Agregar `update_upwind_wind` como función pura con estado explícito. Reutiliza
la selección y las medianas del estimador por instante; basta un barco válido
por bordada por defecto. Con ambas bordadas calcula la bisectriz, de igual peso
por lado, y calibra los ángulos relativos. Con una sola obtiene el nuevo viento
restando a su rumbo representativo el ángulo firmado aprendido. Cada nueva
bisectriz recalibra ambos lados.

Ejemplo aprobado: viento 150°, rumbo de una bordada 110° (diferencia −40°).
Si esa bordada pasa a 90°, se estima 130°, no 140° ni el viento antiguo.
La partición de bordadas sigue la última dirección estimada tras calibrar para
no quedar atada al eje inicial durante cambios graduales.

`rank_upwind_snapshot` consume esta función y acepta el estado del instante
anterior. El estado se aísla por flota, regata, recorrido y pierna, con timestamps
estrictamente crecientes; no hay almacenamiento global ni consulta de futuro.
Cada pierna nueva se inicializa independientemente. Se conservan fuentes,
soportes y edades, y se valida que un estado no pase de una flota/pierna a otra.

Si no hay rumbos utilizables o los grupos resultan ambiguos, se conserva el
último valor calibrado con `held_previous`, sin contar nuevos apoyos ni reiniciar
su antigüedad. No se inventa un plazo de vencimiento. Antes de calibrar, el eje
disponible sigue siendo la aproximación. Sin eje ni calibración se informa nulo.

## Consecuencias

Se pueden calcular puestos con una sola bordada sin presentar el eje provisional
como una bisectriz observada. La API estricta `estimate_upwind_wind` mantiene su
contrato y su mínimo histórico configurable de tres; el flujo temporal y el
wrapper de puestos usan uno. Siguen los controles GPS de validez, velocidad y
dispersión, que no son certificados de precisión física.

Seguir una bordada supone que los barcos mantienen su ángulo relativo de ceñida;
una maniobra colectiva o corriente puede sesgarlo. El rumbo GPS no mide la
orientación de proa. El estado retenido sin evidencia puede envejecer y su edad
debe ser visible al consumidor. No se clasifican automáticamente otras piernas,
no se agregan filas a una grilla de segundos ni se ejecuta el histórico completo
en este bloque.
