# Integración de puestos, viento y ganancias en Melilla

Fecha: 2026-11-10. Base backend: `a0a1523` (PR 8). Frontend recuperado de
`0889244`, sin sustituir el backend actual. Esta guía describe el flujo vigente;
los documentos de la POC anterior son antecedentes. La ampliación a las 99
regatas activas se describe en [el catálogo](CATALOGO_REGATAS.md).

## Flujo

`connect_backend.py` selecciona Melilla Race 6 y sus 68 Optimist. Ejecuta
`process_race` con referencia de largada corregida y `synchronize_fleet` a 1 s.
`backend_replay.py` llama a `rank_fleet_snapshot` en cada instante, con estado
nuevo desde el comienzo. No replica sus fórmulas ni fuerza tipos de pierna.

Cada 5 s se exporta un cuadro de visualización. Para cada pierna se compara ese
instante con el de 30 s antes usando `relative_gain_between_snapshots`: población
declarada 68, 20 % de rivales con mínimo 8, que en este caso da 14 rivales (más
empates si los hubiera). El tipo, viento y geometría iniciales se mantienen para
esa comparación. Un barco que cambió de pierna no recibe una ganancia de la anterior.

La ganancia llega al punto **final** de la ventana. No se resta el puesto entre
grupos de tamaños distintos. Si falta un rival o una posición utilizable, se
conserva el motivo y los resultados son nulos. No se inventan ceros.

Los cuadros se calculan antes del muestreo para pantalla. El viento se actualiza
cada segundo; AVG sigue siendo acumulado por ceñida. Sin bisectriz se conserva
INS conforme al PR 8. El experimento de ventanas de viento de 5 s sigue pendiente.

Las boyas dibujadas proceden de `geometry_origin_points` y
`geometry_destination_points` efectivas en los puestos. Solo se muestran controles
con geometría disponible en ese cuadro; no se completa el recorrido con otra
interpretación del tracker. Las visitas repetidas se identifican por secuencia.

## Contrato con el navegador

La sesión conserva `schemaVersion: 1` y agrega campos opcionales. El discriminador
`analysis.version = backend-fleet-30s-v1` selecciona textos y semántica nuevos.
La POC `gps-descriptive-1` y la demo conservan su interpretación de 60 s.

| Campos | Contenido |
| --- | --- |
| `legRank`, `rankComparedBoats`, `rankStatus`, `rankMethod` | Puesto estimado por pierna, población comparable y método/motivo. |
| `legType`, `gapToLeaderM` | Tipo de pierna y distancia respecto del primero comparable. |
| `gainM`, `positionsGained`, `gainPeers`, `gainStatus` | Resultado frente al grupo fijo o motivo de ausencia. |
| `gainStartMs`, `gainEndMs` | Ventana de 30 s; el final coincide con `timestampMs` del punto mostrado. |
| `sourceRecord`, `syncSourceRecords`, `quality` | Original o interpolado; referencias a los anclajes reales. |
| `backendWind` | Referencia común por cuadro: INS, AVG, fuente, apoyo nuevo y antigüedad. |
| `source.fleetSize` | Población declarada, independiente de barcos visibles o disponibles por instante. |

El navegador no calcula puestos ni ganancias. Una métrica no se arrastra más
allá de su cuadro de 5 s si no llega otro dato. No se interpolan puestos, ganancias
ni direcciones en el navegador. Cero y nulo siguen siendo valores distintos.
El gráfico y el mapa indican 30 s en esta sesión; el CSV conserva ese horizonte
y declara que el puesto corresponde a la pierna.

## Evidencia local

Fuente: copia histórica original de 100 regatas en Downloads. Solo se procesó
Melilla; no se reincorporó Memorial al dataset activo ni se modificó bronze.
Las referencias CSV corresponden a esa versión original, no a las filas
renumeradas de la selección de 99 regatas.

- 63.403 observaciones originales; 49.260 conservadas después de preparación.
- 181.673 filas en la grilla; las 68 participaciones intervienen en el procesamiento.
- 23.406 puntos exportados con posición disponible en cuadros comunes de 5 s.
- 65 barcos con al menos un punto en esos cuadros; tres sin punto exportable.
- 20.394 puntos con puesto estimado; 3.012 fuera de piernas asignadas.
- 14.616 ganancias calculadas; 2.098 sin cohorte completa al final; 1.592 sin
  suficientes rivales al inicio; 5.100 sin ventana comparable en la misma pierna.
- Fuentes de viento: 1.295 bisectrices, 1.365 valores conservados, 36 ejes
  provisionales y 29 instantes sin referencia. Coinciden con la referencia del PR 8.

La sesión pesa aproximadamente 13,4 MB y queda debajo del límite de 32 MiB.
`frontend/.local/backend-runs/<ejecución>/` conserva:

- `session.json`: archivo exacto servido para esa ejecución.
- `report.json`: hashes de datos y código local, commit base, parámetros,
  preparación, sincronización y conteos. El commit base no sustituye los hashes
  del código local todavía sin commitear.
- `evidence.jsonl.gz`: filas con puestos, informe de viento y comparaciones por
  rival en cada cuadro. Las comparaciones conservan la referencia inicial.

`python3 scripts/verify_connection.py` verifica los 23.406 puntos y las 14.616
ganancias contra esa evidencia, y comprueba hashes de fuente/sesión/evidencia.
No certifica exactitud contra puestos oficiales o viento instrumental.

## Pruebas y alcance de entrega

Verificación local con Python 3.11.2 y Node 24.15.0:

- 367 tests del backend; 18 tests Python del adaptador/conexión, incluidos tres
  casos nuevos de grupo fijo, ausencia de rivales y actualización entre cuadros.
- 7 tests del contrato y lógica JavaScript.
- Navegador: demo, errores, acceso local y sesión real conectada, incluidos
  comparación, procedencia, ausencias y ancho de 390 px. La prueba real de la
  sesión antigua se omite explícitamente al cargar la sesión nueva.
- Ruff y build. El workflow agrega el job Frontend con Python 3.12; su ejecución
  remota queda pendiente de subir los cambios. CI no contiene el dataset real.

Queda listo el flujo de datos reales hacia puestos por pierna y ganancias en
pantalla. Siguen pendientes el puesto general entre piernas, la validación con
Joaquín de episodios concretos, las métricas tácticas de las otras regatas, el
modelo predictivo y cualquier
despliegue remoto. No se presenta esta integración como cierre de esos trabajos.
