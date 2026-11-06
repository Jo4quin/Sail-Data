# Sincronización a un segundo

Implementación: `sail_data.synchronization.synchronize_positions` y
`sail_data.pipeline.synchronize_fleet`. Solo usan la biblioteca estándar;
instalación y checks son los del README. Las reglas y alternativas están en el
[ADR 0015](adr/0015-sincronizacion-temporal.md).

## Uso

El llamador selecciona una flota de una misma regata y recorrido. La entrada son
las filas preparadas con tipos decodificados, antes de agregar puestos. Usar las
referencias de controles devueltas por `process_race`, sin volver a estimarlas.

```python
from sail_data.course_geometry import build_control_tracks, resolve_control_identities
from sail_data.pipeline import synchronize_fleet, process_fleet_rankings

# route y control_positions incluyen source_record del CSV original.
resolved, _ = resolve_control_identities(control_positions, route)
tracks = build_control_tracks(resolved, race_id)
synchronized, synchronization_report = synchronize_fleet(
    prepared_fleet_rows,
    route,
    tracks,
    race_start_ms=race_start_ms,
    control_references=race_report["control_references"],
)
ranked, wind_timeline = process_fleet_rankings(
    synchronized,
    comparison_group=fleet_id,
    reference_upwind_leg=0,  # Debe estar confirmada para esta regata.
)
```

El segundo paso sigue siendo experimental: sincronizar no valida automáticamente
el viento ni los puestos. `python -m sail_data.pipeline` conserva la salida base;
no añade este paso por defecto. Los registros sintéticos tienen `timestamp_ms`
como tiempo canónico; no llevan un `timestamp_unix_ms` ni `source_record` original
inventado. Las columnas de velocidad reportada quedan nulas en filas nuevas.

Tests del bloque:

```powershell
.\.venv\Scripts\python.exe -m pytest tests/test_synchronization.py
```

## Piloto completo de Melilla

Se ejecutó Race 6 del VI Trofeo Club Marítimo Melilla, 16/08/2026, con la flota
Optimist de 68 barcos. Entrada: `output/silver/step09-start-reference-race`, con
la corrección de largada. Salida local ignorada por Git:
`output/diagnostics/synchronization-melilla-v2`.

- `telemetry.csv.gz`: grilla con geometría recalculada, antes del ranking.
- `report.json`: conteos, comparación de viento/clasificaciones, parámetros,
  referencias a la entrada y hashes de archivos y código.

No se sobrescribió bronze ni la silver anterior. Se verificó que las 49.260
posiciones originales se conservan exactamente en la grilla.

| Resultado | Cantidad |
| --- | ---: |
| Observaciones conservadas | 49.260 |
| Posiciones interpoladas | 67.686 |
| Filas explícitas sin posición | 64.727 |
| Filas totales de grilla | 181.673 |
| Posiciones con geometría calculable | 101.877 |
| Intervalos con velocidad/rumbo GPS calculable | 101.529 |

Los faltantes son 584 segundos-barco en pasos por boya, 29.475 sin pierna
confirmada y 34.668 en huecos mayores a 10 segundos. Incluyen intervalos fuera
de las piernas asignadas; no representan 64.727 segundos perdidos de navegación
activa ni nuevas eliminaciones de observaciones.

En la comparación se mantuvieron los mismos parámetros de viento y clasificación:

| Indicador | Timestamps originales | Grilla de un segundo |
| --- | ---: | ---: |
| Mediana de barcos usados en instantes con bisectriz | 16 | 47 |
| Instantes con bisectriz | 601 | 1.295 |
| Cambios de tipo, sumados por pierna | 98 | 11 |
| Primer desacuerdo con el recorrido revisado por el entrenador | 10:14 desde largada | 13:26 desde largada |

A las 14:29:30 UTC (10:15 desde largada), la corrida anterior usaba un barco
con bordada calibrada y estimaba 138,22°. La sincronizada usa bisectriz con
12 barcos y estima 30,32°; mantiene la primera pierna como ceñida y la segunda
como reach. En 14:42:34 mantiene correctamente ceñida, popa y reach para las
últimas tres piernas, con viento estimado de 53,38° apoyado por 21 barcos.

Son mejoras de cobertura y consistencia, no mediciones de exactitud del viento.
Tras revisar la regata, el entrenador confirmó la secuencia estable
**ceñida → reach → popa → ceñida → popa → reach**. Esta revisión amplía la
validación anterior, que solo cubría el instante del piloto. Los once cambios
de etiqueta calculados dentro de las piernas son inconsistentes con esa
referencia; no se justifican como cambios reales del tipo de tramo. Esta
validación no aporta una dirección de viento medida para cada instante.

El entrenador también confirmó que la marca de largada se movió realmente
después de la salida. El fallo era usar su posición posterior como origen del
recorrido ya iniciado, no el movimiento registrado por el GPS (ADR 0014).

Persiste el riesgo de interpretar maniobras como cambios de viento.
No se modificó esa lógica ni se entrenó un modelo. La corrida
completa de 99 regatas y la exportación automática de esta etapa quedan pendientes.
