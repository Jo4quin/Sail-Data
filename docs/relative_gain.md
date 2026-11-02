# Ganancia relativa entre dos instantes

Fecha: 2026-11-02. Implementación acotada en `sail_data/relative_gain.py`.

`relative_gain_between_snapshots` agrega labels a las filas del instante inicial.
Mide cuánto ganó o perdió cada barco frente a un grupo fijo de rivales durante
un intervalo. No predice resultados ni atribuye causalmente la ganancia a una
decisión táctica. No modifica bronze, silver ni las listas recibidas.

## Medida de separación

Se reutiliza `rank_score_m` de [puestos](ranking.md); mayor valor significa más
avance según el criterio del tramo. La separación firmada de B respecto de A
es `score_B - score_A`: positiva si B está adelante, negativa si está atrás.
No se mide la distancia directa entre los dos GPS.

| Tramo | Referencia de avance |
| --- | --- |
| Ceñida | Escalones perpendiculares al viento inicial; separación entre proyecciones. |
| Reach | Proyección sobre el eje común inicial de la pierna. |
| Popa a una boya | Negativo de la distancia a esa boya; referencias circulares. |
| Popa a un portón | Negativo de la distancia al segmento finito entre las dos boyas. Frente a la abertura, las referencias son rectas paralelas al portón; por fuera de los extremos son arcos centrados en cada boya, unidos tangencialmente a las rectas. |

Se conservan las coordenadas de controles y el viento del inicio para medir
ambos instantes. Así, un movimiento de una marca, una actualización de su
estimación o un nuevo viento estimado no generan por sí solos metros ganados.
Esto mide desplazamiento relativo en una referencia fija: **no mide la ventaja
que produce un borneo mientras los barcos permanecen quietos**. Es una decisión
explícita para esta primera versión, distinta del puesto recalculado en vivo.

La geometría y posición originales del final deben ser utilizables antes de
recalcular con la referencia inicial. No se rescata una posición inválida ni una
geometría final faltante sustituyendo sus flags por los del principio.

## Selección y fórmula

Se aprobó calcular N como el **20 % de los rivales de la flota**, con un mínimo
de **8**, sin máximo fijo. Ambos parámetros son configurables. Para M barcos:

`N = min(M - 1, max(min_neighbors, ceil(neighbor_fraction * (M - 1))))`

El único límite superior es la cantidad de rivales existentes; no se cuenta al
propio barco. Por ejemplo: M=6 → N=5; M=20 → N=8; M=50 → N=10; M=100 → N=20;
M=200 → N=40. Con un solo participante, N=0 y no hay label relativo.

`neighbor_count_for_fleet` aplica esta regla. `relative_gain_between_snapshots`
la utiliza automáticamente y exige `fleet_size`: cantidad declarada de
participantes de **esa flota en esa regata**, no el número de transmisiones GPS
ni de barcos disponibles en la pierna al inicio o al final. La selección de
participantes corresponde al llamador; una clase no garantiza por sí sola una
flota competitiva. No se infieren exclusiones a partir de códigos de estado
desconocidos. Se rechaza un tamaño menor a la unión de barcos observados.

1. El llamador selecciona una flota y dos instantes exactos de la misma regata,
   recorrido y pierna. Cada snapshot contiene una observación por barco.
2. Para cada barco se seleccionan N rivales utilizables con menor separación
   absoluta de avance **al inicio**, sin consultar el final. Pueden estar por
   delante o por detrás y lejos lateralmente; no representan necesariamente
   las mismas condiciones de viento local.
3. Los empates exactos en el límite incluyen a todos los empatados. Por eso la
   lista puede tener más de N rivales; no se elige arbitrariamente por UUID.
4. Se mantienen las identidades elegidas hasta el final. Se requiere al barco
   objetivo y a todos esos rivales; no se reemplazan por nuevos vecinos ni se
   reduce el grupo según la disponibilidad futura.
5. Para cada rival j se calcula:
   `ganancia_j = (score_B_final - score_j_final) - (score_B_inicial - score_j_inicial)`.
   El label `relative_gain_m` es la mediana de esas ganancias.
6. Se calcula también `positions_gained_in_cohort`: cantidad de rivales elegidos
   estrictamente por delante al inicio menos la cantidad al final. Es un cambio
   de puesto **dentro del grupo fijo**, no del puesto general de la regata.
   Los empates exactos siguen la regla de puestos `1, 1, 3`.

Ejemplo: si B gana 12, 6 y 4 m frente a sus tres rivales, el resultado es +6 m.
Puede obtener esa ganancia sin adelantar a ninguno. Una maniobra aislada de un
rival influye menos con la mediana, pero no se elimina toda influencia externa.
Con N=1 no hay esa protección y con N=2 la mediana es el promedio de ambos valores.

## Uso

Se usan las dependencias del README, sin paquetes nuevos. `inicio` y `final`
son registros preparados como los de `rank_leg_snapshot`, con números,
booleanos y listas ya decodificados; no los strings crudos de un CSV.

```python
from sail_data.ranking import rank_upwind_snapshot
from sail_data.relative_gain import relative_gain_between_snapshots

grupo = "flota-seleccionada"
viento = rank_upwind_snapshot(inicio, comparison_group=grupo)["wind"]
labels = relative_gain_between_snapshots(
    inicio,
    final,
    comparison_group=grupo,
    leg_type="upwind",
    fleet_size=68,         # Del padrón de esta flota/regata, no len(inicio).
    neighbor_fraction=0.2,
    min_neighbors=8,
    wind_from_deg=viento["wind_from_deg"],
)

# Para reach o downwind se cambia leg_type y se omite wind_from_deg.
```

El tamaño de flota es obligatorio; porcentaje y mínimo tienen los defaults
aprobados (0,2 y 8). La duración se obtiene de los timestamps y queda registrada:
no se fija automáticamente en 30 segundos. El piloto anterior de tres rivales
queda como antecedente, no como configuración vigente.

## Salidas y trazabilidad

Cada fila conserva el registro inicial y sus referencias, junto con:

| Campo | Significado |
| --- | --- |
| `relative_gain_m` | Mediana de metros ganados; positivo mejora, negativo pérdida; nulo si no es calculable. |
| `positions_gained_in_cohort` | Puestos ganados frente a los rivales fijos; se mantiene separado de los metros. |
| `relative_gain_status` | `computed`, `unavailable_start`, `insufficient_start_neighbors` o `incomplete_end_cohort`. |
| `relative_gain_start_ms`, `relative_gain_end_ms`, `relative_gain_horizon_ms` | Inicio, fin y duración exactos. |
| `relative_gain_requested_neighbors`, `relative_gain_neighbor_ids` | N pedido y rivales realmente elegidos, incluidos empates. |
| `relative_gain_fleet_size`, `relative_gain_neighbor_fraction`, `relative_gain_min_neighbors` | Población declarada y parámetros usados para calcular N. |
| `relative_gain_comparisons` | Separaciones inicial/final, ganancia por rival y referencias a sus dos registros fuente. |
| `relative_gain_end_source_record` | Registro final del barco objetivo cuando el cálculo está completo. |
| `relative_gain_reference` | Política fija, instante, viento, método y geometría inicial con sus referencias disponibles. |
| `relative_gain_unavailable` | Barcos, instante y motivos que impidieron el cálculo. |

Sin viento en ceñida, el label queda nulo y se registra `missing_wind`. Con menos
de N vecinos iniciales no se reduce N automáticamente. Si desaparece un rival,
se conserva su identidad y se registra `missing_observation`.

Snapshots vacíos, duplicados, tiempos mezclados, tiempo final no posterior,
contextos distintos o geometría inconsistente entre barcos producen `ValueError`.
El llamador debe separar las piernas: si un rival ya no aparece en la pierna
inicial al final, se lo trata como ausente; no se comparan medidas de dos piernas.

Estos campos miran al futuro: **son labels y evidencia de construcción, no
features de entrada del modelo**. Las ventanas solapadas requieren particiones
por regata, y la procedencia retrospectiva de piernas/marcas debe revisarse
antes de utilizar features de esos mismos registros en entrenamiento.

## Verificación y alcance

Los tests cubren ganancias sin cambio de puesto, pérdidas, grupo fijo, empates,
faltantes, duplicados, discontinuidad temporal, viento y controles fijos,
desplazamientos laterales, círculos y la transición recta/arco de un portón.
También verifican el mínimo, el porcentaje, el redondeo hacia arriba, flotas
pequeñas, parámetros inválidos y que perder GPS no reduzca N automáticamente.
La configuración existente de CI los descubre sin cambiar el workflow.

```powershell
.\.venv\Scripts\python.exe -m pytest tests/test_relative_gain.py
```

Piloto sobre la silver existente de dos regatas: Race 6 del VI Trofeo Club Marítimo
Melilla, primera pierna declarada de ceñida, del 16/08/2026 a las 14:20:36–14:21:06
UTC. Se eligieron tres rivales por barco y se mantuvo el viento inicial estimado
de 51,89°. Hubo 27 observaciones en cada extremo, pero no exactamente los mismos
barcos: un barco inicial faltó en el instante final.

- 23 labels calculados, entre −7,38 y +6,00 m.
- 4 labels nulos por ese barco ausente: el suyo y los de tres que lo eligieron
  como rival. No se buscaron reemplazos.
- 4 barcos tuvieron ganancia positiva sin cambiar de puesto dentro de su grupo.

Informe local ignorado por Git:
`output/diagnostics/relative-gain-snapshot/report.json`. Registra parámetros,
contexto, hashes de código y fuente, viento y resultados por barco. La fuente
es la silver anterior a la exclusión de Memorial; no se regeneró ni alteró.
El piloto no valida los labels contra puestos oficiales ni viento medido.

Reejecución del mismo intervalo con la regla proporcional: `boats.csv` contiene
68 identidades de la regata/clase seleccionada; se declaró M=68, por lo que
N=14. El informe registra el hash del padrón y el criterio de selección. No se
interpretaron sus códigos de estado como exclusiones de participantes.

- 14 labels calculados, entre −8,49 y +5,13 m.
- 13 labels nulos por grupo final incompleto, frente a 4 en el piloto de N=3.
- Se mantuvieron 27 observaciones por extremo; no se redujo N a partir de ellas.

Informe separado: `output/diagnostics/relative-gain-proportional-snapshot/report.json`.
El aumento de faltantes muestra el costo de exigir todos los rivales al final;
no se relajó esa regla ni se sobrescribió el informe del piloto anterior.

No se exportaron labels para las 99 regatas. Siguen pendientes la sincronización
temporal, la elección del horizonte y validación de cobertura, la integración de salida
y la validación visual. No se definió una ponderación entre metros y puestos ni
se entrenó un modelo.
