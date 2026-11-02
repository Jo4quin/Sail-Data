# ADR 0010: viento por bisectriz de rumbos representativos

Fecha: 2026-11-01. Estado: adoptado como estimador experimental para ceñida.

## Contexto

El puesto por escalones necesita una dirección de viento. El entrenador aprobó
estimar esa dirección mediante la bisectriz de dos bordadas, en lugar de usar
directamente el eje entre boyas o un promedio de toda la flota.

## Alternativas

- **Media de todos los rumbos:** cambia con el número de barcos por amura y no
  respeta la ponderación igual de ambas bordadas. Una media aritmética de grados
  también falla al cruzar 0°/360°.
- **Clustering circular automático sin referencia:** permitiría buscar grupos
  sin un eje inicial, pero fuerza decisiones adicionales sobre número de grupos,
  inicialización y rechazo de una sola nube. Se difiere para no ampliar este bloque.
- **Separación por eje aproximado de una pierna declarada de ceñida y mediana
  robusta por lado:** elegida. Es determinista y permite auditar cada apoyo.
  Requiere que el eje separe razonablemente ambas bordadas; si no hay evidencia
  suficiente, informa indisponibilidad en vez de sustituir por el eje.

## Decisión

El estimador trabaja con un registro GPS por barco del mismo instante. Obtiene
representantes sobre ángulos desenvueltos respecto del eje, aparta desviaciones
grandes y combina los dos representantes con igual peso. Los controles iniciales
de tres apoyos por bordada, 20° de desviación y 0,5 m/s de velocidad mínima son
configurables, experimentales y quedan registrados en cada resultado.

La integración se ofrece como `rank_upwind_snapshot`, que devuelve informe de
viento y filas ordenadas. Se conserva `rank_leg_snapshot` para dirección explícita
y los otros tipos de pierna. El informe compartido evita repetir todos los
integrantes del soporte en cada fila. No se modifica aún el esquema silver.

## Consecuencias

Queda implementado el flujo desde rumbos GPS hasta puestos de ceñida para un
snapshot válido. No se necesita introducir manualmente un valor de viento.
El tipo de pierna y la flota siguen siendo explícitos. La ausencia de ambas
bordadas produce viento y puestos faltantes, con motivos trazables.

El resultado es una referencia estimada, no viento medido. Corrientes, maniobras,
asimetrías y errores del recorrido siguen siendo limitaciones. El piloto sobre
GPS real verifica viabilidad, no exactitud física. Los siguientes bloques deben
resolver sincronización y validar ejemplos con el entrenador antes de generar
labels de entrenamiento o aplicar reglas al histórico completo.
