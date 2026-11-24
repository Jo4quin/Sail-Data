# Punto 3: rendimiento y respaldo del viento

Se conserva la política náutica de Joaquín. Las herramientas de este punto leen
sus resultados o ejecutan los comandos existentes; no ajustan viento, tipos de
pierna, rivales, ganancias ni maniobras. El diagnóstico y la recuperación del
servicio ya están en [OPERACION.md](../../deployment/OPERACION.md).

## Criterios del PRD y alcance de esta comprobación

| Requisito no funcional original | Evidencia y límite |
| --- | --- |
| Reproducibilidad | Entradas, código y artefactos identificados por SHA-256. La repetición de las dos regatas de corrección produjo los mismos análisis. El benchmark del histórico es una ejecución nueva, no una repetición que pruebe determinismo de todo el catálogo. |
| Trazabilidad | Los verificadores contrastan cada cuadro exportado con la evidencia del backend. La auditoría del viento conserva generación, hashes, regata e instante de cada ejemplo. |
| Comparabilidad | Se mantienen las definiciones de puestos por pierna y ganancia frente a rivales fijos; no se cambia su cálculo para hacer pasar una prueba. |
| Incertidumbre explícita del viento | Se describen fuente, apoyo por bordada, dispersión y antigüedad. Su relación con error físico sigue sin validar. |
| Explicabilidad | Los casos permiten volver a la evidencia del cálculo. La explicación del modelo definitivo y la comparación de acciones siguen en el punto 4. |
| Rendimiento en computadora convencional | Se mide preparación completa del histórico sin cachés previas. El PRD no fija un máximo numérico de segundos o RAM: se informa el resultado y el equipo, sin inventar un umbral de aprobación. |
| Modularidad | Los diagnósticos están fuera del estimador y no modifican sus interfaces. El predictor publicado en el PR #17 se integra en preparación, API y replay; no se modifica su lógica. |

No se marca todo el punto 3 como terminado mientras falten validar el viento y
la calidad predictiva en campeonatos nuevos. El serving y el monitoreo del
predictor publicado se conectan con la operación en [deployment](../../deployment/README.md).

## Medición reproducible del histórico

Desde la raíz, con Python 3.12+, Node 24 y una copia del dataset original:

```sh
python deployment/benchmark_history.py \
  --dataset /ruta/tractrac_raw_optimist_history \
  --output tmp/benchmark-historico \
  --workers 2
```

La salida debe ser nueva y estar fuera del dataset. Se crea una biblioteca de
prueba independiente: no se modifica `frontend/.local` ni se reutilizan sus
cachés. Se ejecutan GPS/piernas, viento/puestos/ganancias, maniobras y ambos
verificadores. La selección de regatas y los motivos de falta de análisis son
los del pipeline vigente. No se excluye una regata solo porque sea lenta o falle
su geometría inicial.

`benchmark-report.json` conserva commit, estado limpio al arrancar, hashes,
runtimes, comandos, códigos de salida y tiempos por etapa. Cada etapa tiene su
propio `.log`. Si falla, se conserva un informe `failed` con las etapas ya medidas;
no se informa éxito por haber generado algunos archivos. Para una medición nueva
se usa otra salida, sin mezclar tiempo en frío con una reanudación desde caché.

La memoria se muestrea cada 0,5 s con `ps` en macOS/Linux. Se suma RSS del proceso
de la etapa y sus descendientes, incluidos los workers, excluyendo el coordinador
del benchmark y otros procesos del equipo. El máximo observado puede omitir picos
breves y contar páginas compartidas más de una vez: **no es memoria privada ni
un máximo instantáneo garantizado**. Tampoco incluye la memoria no residente,
por ejemplo páginas intercambiadas a disco. Los errores del muestreo se registran. Los
tiempos incluyen la supervisión y el intervalo de sondeo al finalizar; excluyen
instalación, descarga, build del frontend, navegador y entrenamiento/serving ML.
El equipo puede tener otras aplicaciones abiertas: no es un laboratorio aislado.
Windows puede ejecutar el producto; este medidor de RSS usa `ps` y no acredita
rendimiento nativo en Windows.

## Resultado del histórico (22/11/2026)

La [evidencia versionada](../../deployment/evidence-history.json) registra una
corrida nueva del commit limpio `f608fda`, con Python 3.12.16 y Node 24.15.0 en
macOS ARM64, Apple M2 Pro de 10 núcleos lógicos y 16 GiB de RAM. Se usaron dos
workers de análisis. No se reutilizaron cachés de otras ejecuciones.

| Etapa | Tiempo | Máximo RSS observado del árbol de procesos |
| --- | ---: | ---: |
| GPS y piernas | 417,27 s | 3,00 GiB |
| Viento, puestos y ganancias | 1.823,25 s | 4,44 GiB |
| Maniobras | 564,89 s | 3,33 GiB |
| Verificación de contratos | 12,16 s | 0,97 GiB |
| Contraste con evidencia del backend | 157,56 s | 0,58 GiB |
| Total de etapas medidas | **2.975,13 s — 49 min 35 s** | **4,44 GiB, máximo entre etapas** |

Se publicaron 99 regatas de 22 campeonatos: 89 con análisis y 10 con GPS y motivo
de falta de geometría inicial. El catálogo contiene 2.007.789 puntos; se
contrastaron los 1.772.993 puntos de las regatas analizadas, 1.309.385 ganancias y
36.746 cuadros de viento con su evidencia. Los contratos y hashes pasaron para
las 99 sesiones y sus análisis de maniobras. Hay 109.109 detecciones y 18.522
pasos registrados: son resultados del detector, no confirmaciones humanas.
La sesión más grande mide 18.830.888 bytes, por debajo del límite existente de
32 MiB. Los motivos de las diez regatas pendientes se conservan en el informe.

Es evidencia de ejecución en una computadora convencional, no un compromiso de
latencia en cualquier equipo. Había otras aplicaciones abiertas; una comprobación
intermedia registró presión de memoria y swap a nivel del sistema. No se atribuye
todo ese consumo al benchmark. Los registros más largos llegan a 8.981 s de GPS;
el cálculo incluye sus datos y los períodos conservados, sin recortarlos para
mejorar el resultado. Para limitar procesos simultáneos se dispone de `--workers 1`;
no se midió aquí una comparación controlada entre uno y dos workers.

No se repite automáticamente este ensayo pesado en cada CI. El CI prueba las
herramientas con casos pequeños, y el informe identifica la ejecución real.
El rendimiento de entrenamiento/serving ML se verificará con el trabajo del punto 4.

## Qué significa el respaldo observable del viento

La medida propuesta es una **descripción de evidencia**, no un porcentaje de
acierto ni una etiqueta validada de confianza alta/baja:

| Componente | Interpretación |
| --- | --- |
| Fuente | Bisectriz nueva, valor anterior conservado, eje provisional o sin referencia. |
| Barcos de apoyo nuevo | Barcos aceptados por el estimador en ese instante. Cero para un valor conservado o provisional. |
| Menor soporte entre las dos bordadas | Permite ver casos como 9 barcos de un lado y 1 del otro, aunque el total sea 10. Solo se calcula para bisectrices nuevas. |
| Mayor desviación dentro de una bordada | Dispersión de los rumbos aceptados respecto de su representante, ya calculada por el backend. No mide el error respecto del viento real. |
| Antigüedad | Segundos desde la última actualización con evidencia, según el backend. Un reach puede conservar correctamente un valor antiguo. |

Un barco por bordada es válido para la política actual. La auditoría lo señala
para revisión, sin rechazarlo ni aumentar ese umbral. Cuando se conserva el viento,
los integrantes guardados en su estado son evidencia histórica: no suman apoyo
nuevo. No se vuelve a introducir seguimiento con una sola bordada, actualización
en reach/popa ni promedio temporal de 5 s.
Una bordada con un solo barco tiene desviación cero por construcción; eso no
significa que el viento sea preciso. Por eso se conserva también su cantidad de barcos.

Este vector queda disponible en la auditoría. La interfaz ya muestra fuente,
cantidad de barcos de apoyo nuevo y antigüedad; no se agregaron probabilidades ni
se cambió el contrato del frontend. Para considerarlo una medida de confianza
validada hace falta comprobar cómo se relaciona con el error en datos independientes.

## Auditoría y casos para revisar con Joaquín

Después del benchmark:

```sh
python deployment/audit_wind.py \
  --library tmp/benchmark-historico/library-output \
  --output tmp/auditoria-viento
```

Produce `wind-audit.json` y `review-cases.csv` sin escribir en la biblioteca.
Comprueba hashes y distingue dos resoluciones:

- `sources_at_1s`: conteos de fuente en cada segundo, registrados por el backend.
- Distribuciones detalladas: cuadros exportados cada 5, 10, 15 o 30 s. **No son
  todas las actualizaciones de un segundo.** No se mezclan los tamaños de muestra.

Los ejemplos incluyen primera bisectriz, menor soporte, mayor salto y valor
conservado más antiguo. Son casos elegidos para diagnosticar problemas; no una
muestra imparcial para estimar precisión. El CSV permite anotar una dirección
independiente, su fuente y notas. Completarlo no cambia el estimador ni equivale
a una aprobación automática.

Para Melilla Race 6 se contrasta también la clasificación con el recorrido que
confirmó Joaquín: ceñida → reach → popa → ceñida → popa → reach. Es una comprobación
de coherencia sobre un caso conocido. No prueba exactitud angular ni generaliza
a las otras regatas. Para repetir además la comparación a resolución completa:

```sh
python -m sail_data.wind_baseline \
  /ruta/tractrac_raw_optimist_history tmp/referencia-melilla
```

Los tipos revisados puntúan la salida; no se fuerzan dentro del estimador.
Los saltos angulares se miden por el arco corto módulo 360°, con el viento
expresado **desde donde viene**. Una curva más suave tampoco prueba más exactitud.

## Revisión que todavía falta

Julia confirmó el 22/11/2026 que no tiene una medición independiente disponible.
El 23/11 se completó la [revisión técnica de los 12 casos](revision-viento.md):
se explicaron transiciones/retenciones y se detectaron pasos previos a la señal
en Melilla Race 4. La revisión ya no queda delegada a Joaquín. No se inventaron
valores de referencia ni se validó precisión física con los mismos datos GPS.

1. Revisar los ejemplos y su contexto: ceñida, virada, paso por boya, reach/popa,
   hueco de GPS o registro posterior a la llegada. Corroborar tipos de pierna
   ayuda a evaluar coherencia, pero no proporciona por sí solo viento verdadero.
2. Localizar una referencia independiente de los mismos rumbos GPS: dirección
   medida con horario UTC y ubicación, convención desde/hacia y norte de referencia.
   Si es una apreciación angular del entrenador, registrarla como tal con su
   incertidumbre. Una observación cualitativa no se convierte en grados inventados.
3. Antes de ajustar parámetros, acordar regatas e intervalos de evaluación,
   alineación temporal, faltantes y criterio de utilidad. Mantener un conjunto
   nuevo de regatas completas para evaluar cambios; Melilla ya fue usada al diseñar
   el método. Las metas numéricas del protocolo de octubre eran propuestas.
4. Medir error angular por regata y por fuente/respaldo, junto con cobertura y
   abstenciones. Reportar denominadores y tiempos conservados; no tratar segundos
   contiguos como observaciones independientes ni promediar solo casos favorables.
5. Acordar si el respaldo observado permite una medida de confianza útil y cómo
   mostrarla. Luego evaluar por separado el aporte del viento al predictor. Una
   mejora predictiva no demuestra por sí sola precisión física del viento.

Con la evidencia disponible se puede cerrar la medición de escala y la auditoría
técnica. La exactitud del viento, la validación de confianza y la evaluación
confirmatoria del modelo quedan explícitamente pendientes. El monitoreo del
replay no convierte su MAE operativo en una evaluación independiente.
