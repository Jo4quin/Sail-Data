# Casos de viento para revisar con Joaquín

Fecha: 23/11/2026. Son ejemplos elegidos para revisar el método, no una muestra
para estimar precisión. La referencia independiente y la revisión humana siguen
pendientes. Todos los IDs, instantes y hashes están en [la evidencia](evidencia-viento.json).

La auditoría verificó 89 regatas y conservó las diez con GPS y motivo de falta
de análisis. No encontró inconsistencias entre fuente, apoyo nuevo y antigüedad.
En los 22.091 cuadros exportados con bisectriz nueva, 1.255 tenían un solo barco
en la bordada más pequeña. Eso está permitido por la política vigente; no prueba
que el viento sea incorrecto. El total no es un porcentaje de precisión.

## Ejemplos

Los ángulos indican de dónde viene el viento. Apoyo nuevo y menor bordada solo
describen una bisectriz nueva. Los intervalos de pantalla varían entre regatas.

| # | Campeonato / regata | Instante UTC | Fuente | INS | Apoyo nuevo / menor bordada | Edad | Motivo |
| --- | --- | --- | --- | ---: | ---: | ---: | --- |
| 1 | VI Trofeo Club Marítimo Melilla Ciudad del Deporte clase Optimist / Race 6 | 2026-08-16T14:18:45Z | unavailable | — | 0 / — | — | Sin referencia inicial |
| 2 | VI Trofeo Club Marítimo Melilla Ciudad del Deporte clase Optimist / Race 6 | 2026-08-16T14:19:15Z | course_axis | 61.2° | 0 / — | 0 s | Eje provisional |
| 3 | VI Trofeo Club Marítimo Melilla Ciudad del Deporte clase Optimist / Race 6 | 2026-08-16T14:19:25Z | estimated_tack_bisector | 49.3° | 12 / 1 | 0 s | Menor soporte |
| 4 | VI Trofeo Club Marítimo Melilla Ciudad del Deporte clase Optimist / Race 6 | 2026-08-16T14:30:55Z | held_previous | 24.2° | 0 / — | 1 s | Mayor cambio entre cuadros (31.6° en 10 s) |
| 5 | VI Trofeo Club Marítimo Melilla Ciudad del Deporte clase Optimist / Race 6 | 2026-08-16T15:04:05Z | held_previous | 57.0° | 0 / — | 964 s | Valor más antiguo |
| 6 | 2023 OPTIMIST JAPAN CHAMPIONSHIP / Race2 | 2023-11-19T01:17:00Z | course_axis | 271.1° | 0 / — | 0 s | Mayor cambio entre cuadros (146.2° en 10 s) |
| 7 | 2022 OPTIMIST JAPAN CHAMPIONSHIP / Day4 Race 8 | 2022-11-27T03:42:30Z | course_axis | 61.7° | 0 / — | 0 s | Mayor cambio entre cuadros (97.4° en 10 s) |
| 8 | VI Trofeo Club Marítimo Melilla Ciudad del Deporte clase Optimist / Race 4 | 2026-08-16T12:35:05Z | estimated_tack_bisector | 48.3° | 2 / 1 | 0 s | Mayor cambio entre cuadros (94.1° en 10 s) |
| 9 | VI Trofeo Club Marítimo Melilla Ciudad del Deporte clase Optimist / Race 5 | 2026-08-16T13:24:22Z | estimated_tack_bisector | 42.5° | 13 / 1 | 0 s | Menor soporte |
| 10 | VI Trofeo Club Marítimo Melilla Ciudad del Deporte clase Optimist / Race 4 | 2026-08-16T12:19:35Z | estimated_tack_bisector | 33.3° | 27 / 1 | 0 s | Menor soporte |
| 11 | Irish National Optimist Championships 2026 / Junior R7 | 2026-08-16T10:33:00Z | estimated_tack_bisector | 215.1° | 11 / 1 | 0 s | Menor soporte |
| 12 | Irish National Optimist Championships 2026 / Senior R10 | 2026-08-16T12:30:10Z | estimated_tack_bisector | 213.0° | 12 / 1 | 0 s | Menor soporte |

## Cómo interpretarlos

- En Melilla, el valor más antiguo aparece con cero barcos con pierna asignada.
  No debe interpretarse como ese mismo tiempo sin actualizar durante una ceñida.
- Un cambio entre cuadros puede terminar con fuente `held_previous`: hubo una
  bisectriz entre los dos cuadros y luego se conservó. No significa que retener
  el viento lo haga cambiar. Revisar el intervalo y la antigüedad juntos.
- Una bordada con un solo barco tiene dispersión cero por construcción; no es
  prueba de alta confianza.
- La repetición completa de Melilla produjo 101.877 filas clasificadas con cero
  discrepancias frente al recorrido confirmado y cero cambios internos de tipo.
  Eso valida coherencia de etiquetas en un caso ya conocido, no exactitud angular.

Para la revisión, anotar el contexto real, si el tipo de pierna es correcto y si
hay una dirección independiente con hora y fuente. Si no hay grados observados,
dejar la referencia vacía. El protocolo está en [punto 3](no-funcionales.md).
