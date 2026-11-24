# Revisión técnica de 12 casos de viento

Fecha: 23/11/2026. Revisión técnica completada con los cuadros del replay, su
calibración conservada y los pasos originales. Son ejemplos elegidos para
diagnóstico, no una muestra para estimar precisión. No se afirma una validación
instrumental ni una confirmación visual del recorrido en TracTrac. Todos los IDs,
instantes y hashes están en [la evidencia](evidencia-viento.json) y el
[contexto de esta revisión](revision-viento-contexto.json).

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

## Resultado de la revisión

Se examinaron hasta tres cuadros anteriores y posteriores a cada caso, la
cantidad de barcos por pierna y la calibración almacenada. Los tipos de pierna
son salidas del modelo, no etiquetas independientes. En esta tabla P1 equivale
a `leg_index=0` y P4 a `leg_index=3`. La resolución de pantalla sigue siendo
5 o 10 s en estos casos; una calibración almacenada puede señalar una actualización
en un segundo intermedio sin que exista un cuadro de pantalla de ese segundo.

| Caso | Evidencia observada | Conclusión técnica |
| --- | --- | --- |
| 1 | Está 30 s antes de la señal de largada, sin barcos asignados | Ausencia inicial explicada; no es pérdida de una estimación que ya estuviera disponible |
| 2 | Coincide con la señal; hay un barco asignado y aún no hay bisectriz | Eje provisional coherente con la regla vigente |
| 3 | A los 10 s de la señal aporta 11+1 barcos; diez segundos después, 25+5 | Apoyo inicial asimétrico que luego crece. Un barco en una bordada está permitido, pero no acredita precisión |
| 4 | Solo quedan cuatro barcos asignados a P1; la calibración de 14:30:54 usa 2+1 y da 24,18°. El cuadro anterior mostraba 55,74°; AVG apenas cambia de 47,70° a 47,66° | El cambio se produjo en una bisectriz con poco apoyo y después se conservó. No fue causado por la retención ni demuestra un borneo real |
| 5 | No hay barcos asignados; el último cuadro con alguno fue 14:58:25, 5 min 40 s antes. Se conserva una calibración de 14:48:01 | La edad de 964 s incluye el final del registro útil; no son 964 s sin actualizar en ceñida |
| 6 | Pasa de 82 barcos en P3 a 81 en P3 y uno en P4. INS pasa de 57,32° conservado a eje de P4 271,12°; AVG queda 280,53°. La calibración anterior había usado 1+1 | El salto de 146,21° combina cambio de referencia y un valor previo con apoyo muy escaso. No se interpreta como giro físico del viento |
| 7 | Pasa de 84 barcos en P3 a 83 en P3 y uno en P4. INS pasa de 324,34° conservado a eje de P4 61,70°; AVG sigue 47,95°. La calibración previa usó 1+2 | Misma situación de transición; el valor antiguo y el eje nuevo no tienen la misma procedencia |
| 8 | La referencia pasa de P4, conservada en 314,22° tras una calibración 4+1, a bisectriz nueva de P1, 48,30°, con 1+1 | El salto de 94,08° incluye selección entre dos ceñidas coexistentes. Antes de cambiar el estimador hay que revisar los pasos de esta regata; ver hallazgo siguiente |
| 9 | Cinco segundos después de largar: 12+1; a los 10 s, 16+3; a los 15 s, 22+9 | Apoyo inicial escaso en una bordada. No hay evidencia independiente para calificar el ángulo como correcto o incorrecto |
| 10 | Veinte segundos después de la señal ya aparecen ocho barcos en P4, además de 32 en P1. Antes se había calibrado P4 a las 12:19:13, dos segundos antes de la señal | Anomalía temporal concreta de los pasos/asignación. No permite interpretar este caso como una ceñida limpia |
| 11 | Quedan 11 barcos en P1 y 41 en reach; la bisectriz usa 10+1. INS pasa de 205,35° a 215,10° y luego 200,07°; AVG permanece cerca de 206,16° | Variación con poco apoyo en la bordada menor al salir la flota de ceñida; no prueba error angular ni borneo |
| 12 | Diez segundos después de largar: 11+1; diez segundos después, 38+5; luego 34+13 | Apoyo temprano que crece. La continuidad observada no es una validación instrumental |

### Hallazgo prioritario: pasos previos a la señal en Melilla Race 4

La señal del dataset está en **12:19:15 UTC**. Los ocho barcos que figuran en P4
en el caso 10 tienen su paso de secuencia 3 entre **12:09:38,398 y 12:17:33 UTC**,
antes de esa señal. Se comprobó que esos tiempos están en `control_passings.csv`:
no los inventó la visualización. Las 16 filas de inicio/fin de esos intervalos,
con número de registro, quedan en la evidencia adjunta.

Por ejemplo, los registros 13567/13568 del barco
`ae0e10c0-786c-013f-5bd5-04421a259aad` sitúan el intervalo de P4 entre 12:13:20
y 12:36:02,323. La asignación retrospectiva lo mantiene activo al largar. En el
caso 8 siguen coexistiendo P1 y P4; una parte del salto observado proviene de
alternar qué ceñida aporta la referencia.

Esto identifica una discrepancia entre señal, pasos y uso de la evidencia; **no
establece por sí solo cuál horario del proveedor está mal** ni autoriza borrar
pasos o mover la largada. El siguiente trabajo acotado es contrastar esa regata
con la fuente y definir qué registros son válidos antes de ajustar el viento.
Puede investigarlo Julia sin pedir que Joaquín rehaga el estimador.

Se intentó consultar el 23/11 el [JSON de parámetros de TracTrac](https://em.liveserver1.tractrac.com/events/4be70370-60e1-013f-698f-04421a259aad/races/d184d6c0-786c-013f-5d33-04421a259aad.json)
identificado por `params_url` en la extracción. Respondió HTTP 401; por lo tanto
el contraste externo no se da por realizado. La discrepancia descrita arriba
está comprobada dentro del dataset conservado, no contra la versión actual del
visor o los resultados oficiales.

### Qué queda concluido y qué no

- La ausencia inicial, el eje provisional y la retención final de los casos
  1, 2 y 5 tienen una explicación compatible con los datos y las reglas actuales.
- Los casos con apoyo 1+N quedan identificados, pero no se cambió el mínimo de
  barcos, la selección de ceñidas, el cálculo de bisectriz ni el promedio AVG.
- Los tres mayores saltos señalados no deben contarse directamente como borneos:
  dos cambian al eje de la siguiente ceñida y otro alterna ceñidas de referencia.
- Race 4 necesita revisar sus pasos y señal antes de evaluar una mejora del
  estimador con esos tramos. No se corrigieron timestamps automáticamente.
- La confianza/precisión física sigue sin validar por falta de referencia
  independiente. La auditoría técnica está hecha y no queda a la espera de que
  Joaquín revise nuevamente todos los casos. Tampoco demuestra que un promedio
  de cinco segundos resolvería estas situaciones.

## Reproducir la revisión

Desde la raíz, sobre la biblioteca del benchmark conservada sin cambios:

```sh
python deployment/review_wind_cases.py \
  --library tmp/benchmark-history-1/library-output \
  --cases docs/entrega3/evidencia-viento.json \
  --output tmp/otra-revision-viento
```

El comando verifica catálogo, reporte, sesiones y evidencia antes/después de leer;
rechaza una salida existente o dentro de las fuentes. Escribe contexto y
asignaciones en una carpeta nueva; no regenera ni modifica el análisis. El resumen
versionado conserva hashes del resultado completo y los campos usados en las
conclusiones. No equivale a una revisión visual independiente del proveedor.
