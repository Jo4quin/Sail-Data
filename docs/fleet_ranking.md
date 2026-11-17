# Flujo de viento, tipo de pierna y puestos

Fecha: 2026-11-03. Primer paso integrado para una flota preparada.

`process_fleet_rankings` en `sail_data.pipeline` recibe registros de una misma
flota/regata/recorrido, ordena sus instantes y conecta el viento temporal con la
clasificación y los puestos. Devuelve las filas enriquecidas en su orden original
y un informe de viento/piernas por instante. No requiere indicar el tipo de cada
fila ni proporcionar manualmente el viento de cada instante.

`rank_fleet_snapshot` en `sail_data.fleet_ranking` realiza ese flujo para un único
instante. Acepta barcos en distintas piernas y conserva estado entre llamadas.
Los puestos se calculan **por pierna**, no como un puesto general de regata.

## Referencia inicial y actualización

El llamador debe declarar `reference_upwind_leg`, el índice de una ceñida
confirmada para esa regata. En el caso de Melilla revisado por el entrenador es
0. No se supone automáticamente que todas las primeras piernas del histórico
sean ceñidas. Si todavía no hay observaciones de la referencia inicial, no se
declara otra pierna como ceñida usando su propio eje: el viento queda sin iniciar.

Una vez iniciado:

1. Clasificar provisionalmente las piernas observadas contra el AVG disponible
   del instante anterior para elegir las que pueden aportar rumbo de ceñida.
   Sin AVG, usar la referencia provisional inicial ya existente.
2. Actualizar sus estimadores temporales con estado independiente por pierna.
   Una nueva ceñida empieza con su eje provisional hasta calibrar ambas bordadas.
3. Si hay varias ceñidas, elegir una referencia común para la flota: primero
   bisectriz actual y luego eje
   provisional. Entre fuentes del mismo tipo, preferir más barcos de soporte;
   ante empate, menor índice de pierna. No promediar direcciones de distintas
   zonas sin una política explícita de viento local.
4. Si no hay actualización utilizable, conservar el último viento común con
   `held_previous`, soporte nuevo cero y antigüedad creciente. Puede ocurrir
   mientras todos navegan en reach/popa o faltan rumbos GPS utilizables.
5. Con el AVG de la ceñida elegida, clasificar cada pierna y llamar al cálculo de
   puesto correspondiente. Los escalones usan INS, no AVG. Si la nueva ceñida
   aún no tiene AVG, conservar el de la anterior; sin ningún promedio disponible,
   usar el eje provisional. No entran rumbos de reach/popa al estimador.

Las clasificaciones iniciales de selección y las finales no se realimentan
iterativamente dentro del mismo instante. Una pierna puede cambiar de tipo
cuando cambia el promedio estimado. No se implementó histéresis ni un vencimiento
automático del viento conservado. El origen, fecha y edad quedan explícitos.

Solo los rumbos de piernas seleccionadas como ceñida alimentan el estimador.
El estimador no busca snapshots futuros. Si recibe entradas sincronizadas, estas
pueden usar la siguiente observación para interpolar: sus referencias y fechas
de disponibilidad quedan en los apoyos del viento. Por eso este flujo completo
es retrospectivo, igual que la preparación de piernas, GPS y boyas.

## Uso del paso del pipeline

```python
from sail_data.pipeline import process_fleet_rankings

rows_with_ranks, timeline = process_fleet_rankings(
    prepared_fleet_rows,
    comparison_group="flota-confirmada",
    reference_upwind_leg=0,
    upwind_max_deg=60,
    downwind_min_deg=120,
)
```

La selección de flota corresponde al llamador, por ejemplo con las identidades
de `boats.csv`, evitando mezclar clases que no compitan juntas. Las filas deben
tener tipos decodificados y los campos de geometría/GPS de la silver preparada.
Se usan timestamps originales exactos: no se crean filas ni se interpola en
este paso. Barcos con timestamps distintos no comparten snapshot.
Para sincronizar antes de este paso, usar `synchronize_fleet` como se describe
en [sincronización temporal](synchronization.md).

Para trabajar incrementalmente, usar `rank_fleet_snapshot` y pasar su `state`
como `previous_state` al siguiente instante de la misma flota/regata/recorrido.
Se rechazan tiempos repetidos o anteriores, mezcla de contexto y dos posiciones
del mismo competidor en un instante, incluso si declaran piernas diferentes.
Los registros sin pierna o geometría utilizable se conservan sin puesto, con motivo.
Los estados previos a AVG se rechazan: se debe reproducir la flota desde el inicio
para construir la historia de bisectrices.

Las filas reciben los campos del clasificador y del ranking. Además:

- `ins_wind_from_deg`: viento instantáneo, retenido o provisional del flujo temporal.
- `avg_wind_from_deg`: promedio circular de referencia, nulo antes del primero.
- `avg_wind_status`: `updated`, `held_previous`, `held_ambiguous_average` o
  `unavailable`. El estado retenido no representa una observación nueva.
- `leg_type_wind_source`: origen del viento usado para clasificar.
- `leg_type_wind_reference_leg`: pierna que aportó la referencia común.
- `leg_type_wind_timestamp_ms`: instante de la última actualización usada.
- `leg_type_wind_age_s`: antigüedad de esa actualización al clasificar la fila.

El informe por instante contiene el viento, sus apoyos, las piernas candidatas y
los tipos calculados. No se debe tratar un valor conservado como medición nueva.
`wind.average` contiene el acumulador de la ceñida usada por INS, mientras que
`wind.average_reference` identifica el AVG que efectivamente se usa para las
etiquetas, con pierna, cantidad de muestras y fechas. Pueden corresponder a
ceñidas distintas durante la transición. `wind.wind_from_deg` conserva su
significado de INS por compatibilidad. Los campos `leg_type_wind_*` describen la
referencia de clasificación, que ahora puede ser `circular_mean_bisectors`;
`rank_wind_from_deg` sigue describiendo el viento usado para los escalones.

## Ensayo de una regata completa

Los conteos de esta sección corresponden al estimador anterior al cambio del
06/11/2026: incluía actualización con una sola bordada. Ese modo fue retirado;
ver el [ADR 0016](adr/0016-viento-sin-seguimiento-de-una-bordada.md).

Se procesó la clase Optimist seleccionada de Race 6 del VI Trofeo Club Marítimo
Melilla del 16/08/2026, usando la silver existente de dos regatas y la ceñida
inicial 0 confirmada por el entrenador. Se preservaron registros y orden.

- 49.260 filas de entrada y salida, distribuidas en 2.725 timestamps.
- 34.191 puestos calculados: 17.680 filas clasificadas como ceñida, 5.879 como
  reach y 10.632 como popa.
- 15.069 filas sin pierna asignada conservaron ese motivo y quedaron sin puesto.
- El viento tuvo 1.024 instantes de bisectriz, 272 de una bordada calibrada,
  27 de eje provisional, 1.373 de valor conservado y 29 sin referencia inicial.
- Las referencias de ceñida usadas fueron las piernas 0 y 3. En instantes con
  alguna pierna asignada, hubo 809 con viento conservado; su antigüedad máxima
  fue 734 segundos. Los demás instantes conservados incluyen períodos sin
  barcos con pierna asignada.

El entrenador validó visualmente la secuencia del recorrido en el instante del
piloto anterior; **no validó toda esta serie temporal**. La clasificación varió
durante esta corrida: por ejemplo, 901 filas de la primera pierna se clasificaron
como reach y la última pierna tuvo etiquetas de reach, popa y 6 de ceñida. Esto
requiere revisar cómo responde el viento estimado antes de considerar todos esos
puestos como labels confiables. El flujo funciona; no demuestra exactitud física.

Evidencia local: `output/diagnostics/fleet-ranking-race/report.json`, con conteos,
transiciones, parámetros y hashes de fuente/código. No se exportó una nueva silver.
Los tests cubren selección por tipo, aislamiento entre piernas, cambio de fuente,
conservación de filas, antigüedad, entrada desordenada y rechazo de conflictos.

## Qué falta para la salida completa

Actualización 2026-11-05: se corrigió la referencia de largada que se desplazaba
después de la señal; ver [ADR 0014](adr/0014-referencia-de-largada.md). El caso
inicial se corrige, pero repetir toda la regata sigue produciendo clasificaciones
inestables. La selección de piernas para estimar viento y el tipo calculado
dependen entre sí a través del estado temporal. Hace falta separar esas decisiones
antes de validar puestos; los conteos anteriores describen la corrida previa.

Actualización de sincronización: el paso previo a un segundo está implementado
y probado en Melilla. Los cambios de tipo bajaron de 98 a 11 sumados por pierna,
pero siguen sin estar validados todos los puestos. Ver el informe del
[piloto sincronizado](synchronization.md).

Revisión posterior del entrenador: confirmó para toda esta regata la secuencia
estable ceñida–reach–popa–ceñida–popa–reach. Los once cambios restantes contradicen
esa referencia y deben tratarse como errores de clasificación del piloto, no
como cambios de tipo de tramo observados. También confirmó el movimiento real
de la marca de largada después de la salida; la corrección conserva su posición
en la señal como referencia del recorrido, sin modificar su trayectoria original.

El paso está disponible dentro del módulo de pipeline, pero el comando
`python -m sail_data.pipeline` todavía mantiene su esquema silver actual y no
lo ejecuta/exporta automáticamente. Falta integrar la sincronización en esa
exportación, seleccionar flotas y referencias iniciales para cada regata e integrar
la exportación junto con los labels de 30 segundos. El histórico de 99 regatas
todavía no se ejecutó con esas etapas.


Actualización de integración local (10/11/2026): Julia confirmó que las 99
regatas activas empiezan en ceñida. El adaptador del frontend incorpora una
[ejecución explícita del histórico](../frontend/docs/ANALISIS_HISTORICO.md) con
referencias registradas por regata, sincronización y evidencia de los resultados.
El CLI silver original mantiene su contrato. Esta confirmación inicial no valida
la estabilidad de las clasificaciones posteriores ni la exactitud del viento.
