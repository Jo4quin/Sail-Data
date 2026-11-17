# Contratos entre procesamiento y frontend

> Actualización 10/11/2026: el flujo vigente de Melilla, sus métricas y comandos
> están en [Integración de puestos](INTEGRACION_PUESTOS.md). Este documento
> conserva el alcance y las decisiones de la POC anterior.

Versión: sesión v1, 29/10/2026. Especifica las interfaces de la POC implementada,
sus unidades, restricciones y reglas de compatibilidad. El esquema interno del
almacenamiento puede evolucionar mediante el adaptador.

## C1. Pipeline → adaptador

Productor: pipeline de la rama integrada (o snapshot histórico `c5cf97c`).
Consumidor: `scripts/export_silver.py`. La versión ejecutada se obtiene como
snapshot de Git: `HEAD` por defecto, o el commit indicado con `--backend-ref`.
Consultar [la guía de integración](INTEGRACION_SILVER_ACTUAL.md).

| Entrada | Obligación |
| --- | --- |
| `silver/report.json` | `schema_version` igual a `silver-partial-2-gps` o `silver-partial-6-estimated-marks`; SHA-256 de salida `telemetry.csv.gz`, hashes de `races.csv` y `manifest.json` originales |
| `silver/telemetry.csv.gz` | IDs regata/barco, `timestamp_ms`, coordenadas limpias; velocidad/rumbo/segmento/pierna/calidad y referencias cuando disponibles |
| Dataset: `races.csv`, `boats.csv`, `classes.csv`, `manifest.json` | IDs coherentes y claves de metadatos sin duplicados |
| Dataset: `routes.csv`, `control_positions.csv.gz` | Opcionales para análisis/geometría provisional; si faltan no se inventan controles ni resultados |

El adaptador valida hashes, claves, tiempos y coordenadas. Duplicados temporales,
metadatos incongruentes o esquema incompatible producen error. Coordenadas limpias
ausentes se omiten y cortan el trazo; nunca se restaura un GPS original invalidado.
Ausencia de geometría degrada la salida de análisis, no fabrica resultados.
Cuando el informe incluye hashes de recorridos, posiciones de controles y pasos,
también se verifican antes de exportar. Admitir la silver nueva no implica
visualizar sus referencias estimadas ni integrar viento, puestos o ganancia
relativa del backend: el enriquecimiento sigue siendo `gps-descriptive-1`.

## C2. Adaptador → sesión del navegador

Productor: `export_session` y enriquecimiento provisional. Consumidor:
`src/domain.js::validateSession`, utilizado tanto por API como por importación.
Formato UTF-8 JSON, raíz `{ "schemaVersion": 1, "races": [...] }`.

| Objeto/campo | Tipo, unidad y significado |
| --- | --- |
| `schemaVersion` | Entero literal `1`; una versión distinta se rechaza |
| `races` | Entre 1 y 100 regatas; para esta POC se preparan dos |
| `race.id` | String no vacío, único en sesión; ID original para datos reales |
| `race.name`, `event`, `date`, `className` | Etiquetas; el validador provee valores por defecto y trunca texto |
| `race.startUtc` | ISO UTC del primer registro conservado; cero común para todos los barcos |
| `race.raceStartUtc` | Largada declarada, puede diferir del cero del replay |
| `race.origin` | Latitud/longitud que usa el exportador para proyectar; se conserva en JSON y verificación, no en objeto normalizado de UI |
| `race.source.kind` | `local` o `demo`; el cargador de API solo acepta `local` |
| `source.schema`, `processingMode`, `backendCommit` | Esquema silver, modo retrospectivo y commit ejecutado (si se pudo verificar) |
| `source.silverSha256`, `bronzeTelemetrySha256` | Procedencia de los datos; no son una certificación de precisión |
| `source.samplingSeconds`, `datasetRaceCount` | Muestreo para visualización y tamaño del catálogo de origen |
| `race.boats` | Entre 1 y 200 barcos; ID único dentro de cada regata |
| `boat.id`, `name`, `sail` | ID de participación y etiquetas; color asignado por la interfaz |
| `boat.points` | Lista no vacía, orden estrictamente creciente por `t`; máximo global de 300.000 posiciones |
| `point.t` | Número, segundos desde `startUtc`, entre 0 y 86.400 |
| `point.timestampMs` | Milisegundos Unix de silver, conservados por el exportador |
| `point.x`, `y` | Números finitos, metros de proyección local; x hacia este, y hacia norte; valor absoluto ≤10⁷ |
| `point.speedKnots` | Número no negativo o null, `speed_kmh_clean / 1.852` |
| `point.courseDeg` | Número o null, grados desde norte, normalizado por UI a [0,360) |
| `point.leg` | Entero ≥0 o null, solo pierna asignada por backend; UI muestra índices desde 1 |
| `point.segmentId`, `breakBefore` | Segmento y corte del trazo; no unir discontinuidades |
| `point.quality`, `speedQuality` | Códigos de calidad; no probabilidades |
| `point.sourceRecord`, `silverRecord` | Registros CSV con cabecera = 1, no líneas físicas ni índices del array |
| `point.gainM`, `gainPeers`, `gainAt` | Metros relativos en 60 s, cantidad de barcos en cohorte y cierre de ventana en segundos |
| `point.turnCandidate`, `turnAngleDeg` | Candidato de giro y magnitud del cambio de rumbo; no maniobra confirmada |

`0` es una observación válida; ausencia es `null` o campo opcional no incluido.
Los campos obligatorios de estructura, posición e IDs no admiten ausencia.
El exportador/importador limita archivos a 32 MiB. La ruta HTTP actual no impone
ese límite de bytes por sí misma: sirve el archivo previamente exportado.

El exportador exige una procedencia más estricta que el validador de UI. El
validador normaliza/descarta campos desconocidos, pero no comprueba por sí solo
hashes, UTC, todas las relaciones entre metadatos ni la calidad científica.
Por eso una importación aceptada **no acredita trazabilidad**: hay que ejecutar
`verify_connection.py` sobre el conjunto real de entrega.

### Controles, eje y momentos

- `race.controls[]`: `id`, `label`, `type` (`start`, `finish`, `mark`),
  `positions[]` con `t`, `x`, `y` y hasta dos `endpoints`. El exportador añade
  `itemIds`/referencias fuente que la UI no necesita retener. La UI toma como
  máximo 30 controles y 20.000 posiciones por control; no usar truncamiento
  como estrategia de exportación. Los tiempos deben ser crecientes.
- `race.windEstimates[]`: `t`, `leg`, `axisDeg` en [0,180) o null,
  `spreadDeg`, `boatCount`, `sampleCount`, `reason`. La UI fuerza siempre
  `directionValidated: false` y estado experimental/insuficiente. No existe aún
  contrato para dirección validada: se deberá versionar/acordar al incorporarla.
- `race.analysis.version = gps-descriptive-1`: identifica las definiciones
  provisionales descritas en [integración](INTEGRACION_DATOS.md).
- Los momentos no llegan como una tabla oficial: `findMoments` selecciona
  extremos de ganancia y candidatos de giro de los puntos. Una futura interfaz
  de eventos confirmados deberá definir ID, tipo, intervalo, evidencia y versión.
- `marks` y `wind` son legado de demo; para datos reales se usan controles
  temporales y `windEstimates`. No introducir una dirección real en `wind`.

Replay: última observación ≤ instante solicitado, hasta 10 s de edad. Controles:
último frame de exportación hasta 5 s de edad; su fuente puede tener hasta 30 s.
Eje: última estimación de la misma pierna hasta 30 s de edad. No adelantar muestras.

### Ejemplo mínimo ejecutable

[session-contract.demo.json](examples/session-contract.demo.json) es un ejemplo
**sintético y explícitamente marcado como demo**, sin datos personales ni métricas
fabricadas presentadas como reales. Sirve para entender ceros, null y reloj común;
no reemplaza la evidencia de las dos regatas. Puede importarse desde la interfaz.

Validación desde `frontend/`:

```bash
node --input-type=module -e "import fs from 'node:fs'; import {validateSession} from './src/domain.js'; const s=validateSession(JSON.parse(fs.readFileSync('docs/examples/session-contract.demo.json','utf8'))); console.log(s.races.length, 'regata de contrato válida');"
```

## C3. Servidor → navegador

| Operación | Resultado actual |
| --- | --- |
| `GET /api/session` | 200 y sesión JSON, `Cache-Control: no-store`; lee `.local/session.json` |
| `HEAD /api/session` | En éxito, 200 sin cuerpo; mismo acceso de lectura |
| Sesión no preparada | 404, `{ "error": "session_not_connected" }` |
| Error al leer sesión | 500, `{ "error": "session_unavailable" }` |
| Método distinto de GET/HEAD | 405, cabecera `Allow: GET, HEAD` |
| Acceso estático a directorios privados | 403; no usar rutas de `.local/`, `scripts/`, `tests/`, `docs/`, `node_modules/` |

Una sesión JSON inválida puede obtener HTTP 200 si fue alterada a mano: el cliente
la rechaza en parseo/validación. El servidor no revalida los cálculos al servirla.
No hay POST de carga, endpoint de procesamiento, autenticación, paginación ni
contrato REST público. Importar un archivo es una acción local en memoria.

## Compatibilidad y evolución

Mantener IDs, unidades, semántica de tiempo y nulls. Cambios aditivos opcionales
pueden conservar v1 si los consumidores los toleran; cambios de significado,
unidades o campos obligatorios requieren versión nueva y adaptación explícita.
Cambiar la definición de ganancia requiere versión de análisis y pruebas, aunque
el JSON tenga la misma forma. No usar una ganancia de otra definición bajo la
etiqueta actual de 60 s/mediana.

La integración de una nueva versión del procesamiento requiere comprobar C1,
la definición de indicadores y la salida C2 con las pruebas del consumidor.
El almacenamiento interno permanece detrás del adaptador, sin acceso desde la UI.
