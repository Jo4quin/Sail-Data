# ADR 0007: resolver identidades de controles y estimar zonas de paso

Fecha: 2026-10-28. Estado: adoptado para identidades; estimaciones separadas para revisión.
La integración posterior autorizada por el usuario se registra en
[ADR 0008](0008-seleccion-de-marcas-estimadas.md).

## Evidencia y problema

El campo histórico `positioned_item_id` mezcla identificadores de elementos y de
controles. En el segundo caso `decoder_aux_value` distingue extremos 0/1. Ignorarlo
creó falsas ausencias y conflictos. Configuraciones y mensajes decodificados
originales permiten resolverlos de forma exacta; no hace falta inferirlos del GPS.
Esto corrige el supuesto de identidad de ADR 0006.

También hay referencias de trackers que varían mucho mientras los pasos de barcos
se concentran en otra zona. No se ha establecido la causa física de esos movimientos.

## Alternativas y decisión

- Emparejar boyas por nombre o distancia permitiría coincidencias incorrectas.
  Se usan UUID exactos y el índice de extremo, conservando campos originales,
  referencias y motivos de identidad no resuelta. Los duplicados se evalúan después.
- Volver a escribir bronze perdería el antecedente de extracción. Se resuelve
  la interpretación en Sail Data y se conserva el histórico original.
- Detectar cualquier giro de un barco como boya confundiría maniobras dentro de
  una pierna con rodeos de controles. Se usan pasos identificados como anclas y
  cambios de rumbo alrededor de ellos como contraste descriptivo adicional.
- Un promedio de todas las posiciones de barcos es sensible a valores extremos.
  Se propone una mediana por control/secuencia, con una observación por barco,
  dispersión y comprobación sobre barcos reservados. No se transforma esa
  dispersión en una supuesta precisión GPS o probabilidad de acierto.
- Sustituir ya todos los controles por la estimación perdería extremos de líneas
  y mezclaría evidencia observada e inferida. Las aproximaciones se exportan en
  un informe separado, como candidatas con trazabilidad. La geometría existente
  sigue usando posiciones reportadas con la identidad corregida.

## Consecuencias

Se añade una función de resolución antes del índice temporal y un módulo de
muestreo/estimación con un comando de revisión que reutiliza silver. No se añaden
dependencias de ejecución ni se entrenan modelos. Se mantienen las reglas previas
de GPS del barco, unidades, piernas y exclusiones. La revisión es retrospectiva.

Una zona de paso de puerta no permite identificar por sí sola los extremos ni
su centro físico. Aplicar estimaciones a las features requiere una política
posterior que distinga marcas puntuales, líneas/puertas, dispersión y cambios
de cancha. Ver [evidencia, resultados y uso](../buoy_review.md).
