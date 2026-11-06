# Puestos explícitos dentro de una pierna

Fecha: 2026-11-01. Primera implementación en `sail_data/ranking.py`.

`rank_leg_snapshot` calcula puestos estimados y brechas para una fotografía de
barcos de una flota, regata, recorrido, pierna e instante exacto. La fórmula es
`puesto = 1 + cantidad de barcos comparables estrictamente por delante`.
Conserva las filas originales y su orden; no modifica bronze ni silver.

## Reglas acordadas

| `leg_type` | Medida de orden (`rank_score_m`, mayor es mejor) |
| --- | --- |
| `upwind` | Proyección hacia la dirección **desde donde viene** el viento recibido, medida desde el centro del control de origen. |
| `reach` | Avance sobre el eje común entre los centros de origen y destino. El rumbo individual no orienta la comparación. |
| `downwind` | Negativo de la distancia al próximo control. Para una boya es un punto; para una puerta es el segmento finito entre sus extremos, no su centro ni una recta infinita. |

Las proyecciones usan el mismo plano local esférico que las features de cancha,
anclado en el primer elemento del origen. El centro de una línea es el punto
medio de sus extremos en ese plano. Las distancias se expresan en metros.
Las brechas son diferencias de la medida elegida, no distancias directas entre
cascos ni tiempos de llegada.

Empates **exactos** comparten puesto: `1, 1, 3`. No se desempata por UUID ni por
orden del CSV. No se definió todavía una tolerancia de empate basada en precisión
GPS. Un único barco utilizable tiene puesto 1 **entre un solo observado**.

## Uso y contrato

```python
from sail_data.ranking import rank_leg_snapshot

# snapshot: lista de registros preparados y seleccionados de UNA flota/pierna,
# con timestamp_ms y leg_index enteros, coordenadas tratadas numéricas y
# geometry_origin_points / geometry_destination_points como listas, no texto JSON.
ranked = rank_leg_snapshot(
    snapshot,
    comparison_group="flota-seleccionada",
    leg_type="reach",
)

# Para ceñida con dirección explícita: leg_type="upwind", wind_from_deg=<dirección>.
# Para popa: leg_type="downwind"; no requiere viento.
```

También está implementado el flujo automático por bisectriz para ceñida:

```python
from sail_data.ranking import rank_upwind_snapshot

result = rank_upwind_snapshot(snapshot, comparison_group="flota-seleccionada")
wind_report, ranked = result["wind"], result["rows"]
```

Esta función obtiene el eje de las marcas y actualiza el viento para calcular
puestos. Al inicio permite el eje provisional; con ambas bordadas usa la bisectriz;
si después queda una sola, conserva su ángulo relativo calibrado y sigue su rumbo.
Pasar `previous_wind_state=result_anterior["wind"]["state"]` entre instantes de
la misma flota/regata/pierna. Ver [reglas, parámetros y resultados](wind.md).
El origen y la antigüedad del viento quedan registrados en cada fila; sin estado
previo la llamada no tiene memoria de una bisectriz anterior.

La selección de integrantes de la flota corresponde al llamador; un `class_id`
es una posible agrupación, no una garantía de que represente la flota competitiva.
`comparison_group` registra qué grupo se seleccionó. Cada registro requiere
`race_id`, `route_id`, `leg_index`, `leg_status="assigned"`, `timestamp_ms`,
`competitor_id`, `latitude_clean`, `longitude_clean` y los campos de geometría.
Debe haber una sola observación por competidor. Duplicados, mezcla de contexto
o referencias de controles diferentes entre barcos producen un error explícito.

Filas con geometría no disponible o coordenadas inválidas quedan en la salida
sin puesto y con un motivo. Si falta el viento en ceñida, `rank_status` indica
`missing_wind`; no se usa el eje de la cancha como sustituto silencioso.

| Campo agregado | Significado |
| --- | --- |
| `leg_rank` | Puesto estimado dentro del subconjunto comparable, o nulo. |
| `rank_score_m` | Medida continua utilizada para ordenar. |
| `rank_gap_to_leader_m` | Diferencia con la mejor medida del subconjunto; cero para los líderes. |
| `rank_gap_to_next_ahead_m` | Diferencia con el escalón estrictamente siguiente; nulo si nadie está adelante. No identifica un rival fijo entre instantes. |
| `rank_snapshot_boats` / `rank_compared_boats` | Cantidad recibida / cantidad que pudo ordenarse. |
| `rank_method`, `rank_comparison_group`, `rank_wind_from_deg` | Método, grupo declarado y viento proporcionado, si aplica. |
| `rank_status` | `ranked` o motivo de indisponibilidad. |

## Alcance de este bloque

La función está separada del pipeline. Las 102 columnas de la silver existente
no cambiaron y no se exportaron puestos para las 99 regatas. Primero deben
resolverse la selección explícita de tipos de pierna y la sincronización de la
flota. Aquí solo se comparan observaciones con el mismo timestamp: no se
interpolan ni se reutilizan registros anteriores. Esto puede reducir mucho
la cantidad observable cuando los trackers tienen relojes de muestreo distintos.

La estimación del viento por bisectriz está disponible en `rank_upwind_snapshot`.
No se implementan aún clasificación automática de tramos ni puesto global entre
piernas o llegadas. Los labels entre dos instantes están disponibles por separado
en [ganancia relativa](relative_gain.md), con rivales y referencia inicial fijos.
La geometría
`available` indica que se puede calcular, no que se validó físicamente; se
conservan todos los flags y referencias existentes. El viento recibido tampoco
es una medición certificada. Las fuentes retrospectivas conservan esa limitación
al usar estos puestos posteriormente para construir labels.

## Verificación

Los tests cubren los tres métodos, cambios de viento, antimeridiano, puertas,
empates, brechas que cambian sin cambiar el puesto, entradas inmutables, faltantes,
duplicados y rechazo de comparaciones entre contextos distintos.

Se verificó además un snapshot real de **27 barcos** del subconjunto silver
existente, todos de la misma clase, pierna e instante. Se ensayaron `reach` y
`downwind` como **escenarios alternativos**: se comprobó que el puesto coincidía
con contar los barcos estrictamente por delante y que ninguna fila se perdía.
No se infirió el tipo real de ese tramo ni se validó su clasificación náutica.
El informe local está en `output/diagnostics/explicit-ranks-snapshot/report.json`,
con hash del código y de la silver previa a la exclusión de la regata Memorial.

```powershell
.\.venv\Scripts\python.exe -m pytest tests/test_ranking.py
```

CI ya descubre estos tests mediante su configuración existente.
