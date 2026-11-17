# Tipo de pierna respecto del viento

Fecha: 2026-11-03. Primer bloque en `sail_data/leg_types.py`.

`classify_leg_geometry` recibe las posiciones de los elementos del control de
origen y destino y una dirección de viento ya estimada. Devuelve el tipo de
pierna, el eje, el ángulo relativo, los parámetros y un estado de disponibilidad.
No identifica la pierna que está navegando cada barco: esa asignación ya se
obtiene de los pasos por controles. Aquí se agrega su tipo de navegación.

## Regla aprobada para probar

Se proyectan los controles al mismo plano local en metros usado por las features
de cancha y los puestos. En líneas/portones se usan sus puntos medios. El eje
va del origen al destino, con norte=0° y sentido horario. El viento indica
**desde dónde viene**. Se toma la diferencia angular menor, entre 0° y 180°:

| Ángulo | `leg_type` |
| --- | --- |
| Hasta 60° inclusive | `upwind` (ceñida) |
| Mayor a 60° y menor a 120° | `reach` |
| Desde 120° inclusive | `downwind` (popa) |

60° y 120° son valores iniciales aprobados por el entrenador, configurables y
pendientes de validación náutica. El tipo se basa en el eje común de la pierna,
no en el rumbo instantáneo de cada barco: virar o trasluchar no cambia ese eje.
Un cambio del viento sí puede modificar la clasificación. No hay histéresis
alrededor de los límites ni detección específica de desmarques en este bloque.

## Uso

```python
from sail_data.leg_types import classify_leg_geometry

classification = classify_leg_geometry(
    row["geometry_origin_points"],
    row["geometry_destination_points"],
    wind_from_deg=wind_report["wind_from_deg"],
    upwind_max_deg=60,
    downwind_min_deg=120,
)
```

El llamador debe seleccionar viento de la misma regata/flota, registrar su
fuente y momento, y no confundir una estimación futura con información disponible
al clasificar. Esta función geométrica no elige el viento ni consulta estados
de otras piernas. No usar el propio eje como viento para luego tomar el resultado
`upwind` como confirmación independiente: eso sería circular. La ceñida inicial
de referencia aún debe declararse o validarse antes de utilizar su estimador.

Se devuelven `leg_type`, `leg_type_status`, `leg_axis_deg`,
`leg_wind_angle_deg`, `leg_type_wind_from_deg`, `leg_type_parameters` y
`leg_type_method=axis_relative_to_wind`. No se modifican las entradas.
Geometría inválida, eje de longitud cero o viento faltante/inválido producen
tipo nulo con motivo; umbrales inconsistentes producen `ValueError`.

## Verificación

Los tests cubren límites inclusivos, dirección FROM, ángulos circulares,
antimeridiano, puntos medios de portones, valores inválidos y configuración.
CI los descubre con la configuración existente, sin dependencias nuevas.

Se ensayó el recorrido de Race 6 del VI Trofeo Club Marítimo Melilla a las
14:20:36 UTC del 16/08/2026. Se usaron las posiciones reportadas de controles,
con antigüedad máxima de 10 segundos, y el viento estimado de 51,89° obtenido
de la primera pierna declarada de ceñida en el piloto temporal.

| Pierna | Ángulo con el viento | Tipo calculado |
| --- | ---: | --- |
| Start → Mark 1 | 10,21° | Ceñida |
| Mark 1 → Mark 2 | 104,30° | Reach |
| Mark 2 → Mark 3 | 176,06° | Popa |
| Mark 3 → Mark 2 | 3,94° | Ceñida |
| Mark 2 → Mark 3 | 176,06° | Popa |
| Mark 3 → Finish | 101,88° | Reach |

El entrenador confirmó visualmente esta secuencia el 03/11/2026. Esto valida el
caso revisado **en ese instante**; no supone que el viento seguirá igual cuando
los barcos alcancen cada tramo ni valida toda la serie temporal. No es validación
contra viento medido ni un recorrido oficialmente etiquetado. El informe local
`output/diagnostics/leg-types-snapshot/report.json` conserva controles, referencias,
ángulos, parámetros, hashes y procedencia del viento. La fuente de controles es
la versión activa de 99 regatas; el viento proviene del piloto de la silver
anterior de dos regatas, declarado expresamente en su informe.

La clasificación ya está conectada al viento temporal y los puestos mediante
`process_fleet_rankings`, un paso explícito de `sail_data.pipeline`. Ver [flujo,
ensayo completo y límites](fleet_ranking.md). La [grilla de un segundo](synchronization.md)
está implementada como paso previo explícito. Sigue pendiente declarar referencias
iniciales para el histórico, corregir las clasificaciones inestables y conectar
la exportación automática. La revisión posterior del entrenador confirmó la
secuencia estable de tipos para toda la regata de Melilla; no valida la serie
de viento calculada ni los cambios de etiqueta dentro de las piernas.
