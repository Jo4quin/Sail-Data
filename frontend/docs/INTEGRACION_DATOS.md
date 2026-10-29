# Conexión de la POC con telemetría real

Estado: 29/10/2026. Esta integración vive en `frontend/`; no cambia el backend.

## Flujo y procedencia

```mermaid
flowchart LR
    A[Dataset TracTrac local] --> B[Pipeline de Joaco]
    B --> C[Silver CSV GZ e informe con hashes]
    C --> D[Adaptador del frontend]
    A -->|Metadatos de regatas y barcos| D
    D --> E[Sesión JSON local]
    E --> F[GET /api/session]
    F --> G[Replay y comparación]
```

Backend usado: `c5cf97cd9ee46fd5b7e0d2a5c66d3d36184b8a39`, disponible en
la referencia local `origin/feat/preprocesamiento-datos`. `connect_data.py`
extrae sus archivos `sail_data/` con Git a `.local/backend/<commit>/` y ejecuta
`python -m sail_data.pipeline`. No hace checkout ni modifica los módulos.
El pipeline verifica hashes de la fuente antes y después de procesar.

El dataset completo está fuera del repositorio, como explica el README de ese
commit. No se necesita acceso adicional a Git para procesar la copia existente
en esta Mac. Para compartir una entrega reproducible sigue faltando acordar una
ubicación/versionado del paquete de datos y la base final de código.

| Etapa de las dos regatas | Registros |
| --- | ---: |
| Entrada al pipeline | 173.619 |
| Excluidos antes de la ventana de prelargada | 35.983 |
| Conservados en silver | 137.636 |
| Omitidos por muestreo de visualización | 54.622 |
| Posiciones enviadas al navegador | 83.014 |

Son Race 6 (68 barcos) y Junior R9 (56 barcos). El JSON con análisis y controles pesa aproximadamente
21,8 MiB (límite de importación: 32 MiB). Por decisión de Julia se mantiene este subconjunto para la POC.
El resto del histórico no está conectado. Ganancias, giros candidatos y controles
se calculan en `frontend/scripts/analytics.py`, sin modificar la silver de Joaco.

## Contrato de intercambio

Entrada del adaptador: `telemetry.csv.gz` y `report.json` de una salida completa
`silver-partial-2-gps`, más `races.csv`, `boats.csv`, `classes.csv` y
`manifest.json` del dataset correspondiente. Se verifica el hash de silver y
la coincidencia de `races.csv`/`manifest.json` con el informe. Los hashes de
barcos y clases también se registran en `connection.json`.

Salida: JSON `{ "schemaVersion": 1, "races": [...] }`. Cada regata incluye
metadatos, fuente, origen de proyección, barcos y posiciones.

| Campo | Regla |
| --- | --- |
| `race.id`, `boat.id` | `race_id` y `competitor_id` originales |
| `startUtc` | Primer timestamp conservado de la regata, común a todos sus barcos |
| `raceStartUtc` | Largada declarada en los metadatos, independiente del tiempo cero |
| `point.t` | Segundos desde `startUtc`, sin reiniciar el reloj por barco |
| `point.timestampMs` | Timestamp absoluto de silver |
| `point.x/y` | Proyección local de `latitude_clean/longitude_clean`, en metros; norte arriba |
| `point.speedKnots` | `speed_kmh_clean / 1.852`; `0` se conserva, ausencia es `null` |
| `point.courseDeg` | `gps_course_deg`, normalizado a [0,360); ausencia es `null` |
| `point.leg` | Índice desde cero, solo cuando `leg_status == assigned` |
| `point.quality`, `speedQuality` | Marcas del procesamiento, no un puntaje inventado |
| `point.sourceRecord` | Referencia al registro del CSV original según el backend |
| `point.silverRecord` | Número de registro CSV en silver, contando cabecera como 1 |
| `point.segmentId`, `breakBefore` | Cortes de trayectoria y discontinuidades conservados |
| `source` | Esquema, modo retrospectivo, commit, hashes, fecha del dataset y muestreo |
| `gainM`, `gainPeers`, `gainAt` | Ganancia descriptiva, tamaño de cohorte y tiempo de cierre de la ventana |
| `turnCandidate`, `turnAngleDeg` | Candidato de cambio de rumbo GPS y ángulo observado |
| `controls` | IDs de controles y elementos posicionados, posiciones temporales, extremos de línea y registros fuente |
| `windEstimates` | Ejes experimentales por pierna/tiempo, dispersión, soporte y motivos de abstención; `directionValidated: false` |
| `analysis` | Versión y parámetros de la definición descriptiva |
| `wind`, `marks` | Se conservan para compatibilidad con la demo; el dato real usa `windEstimates` y `controls` |

Las coordenadas locales se usan para visualizar y medir un acercamiento aproximado
a una marca. No se calcula VMG ni efecto causal de una decisión. Los controles se
unen por `positioned_item_id` con `routes.csv`: el `control_id` del archivo de
posiciones puede reflejar el último uso de un elemento compartido entre largada
y llegada. Se conservan referencias al CSV original para verificar cada posición.

## Muestreo, filtros y reproducción

- Por cada barco se conserva la primera observación existente de cada intervalo
  de cinco segundos, más los cambios de pierna y segmento. No hay interpolación.
- Tiempos duplicados, metadatos faltantes o hashes inconsistentes producen error;
  nunca reemplazan una sesión válida por una salida parcial.
- El replay toma la última observación disponible, hasta diez segundos de edad;
  nunca adelanta al barco a un punto futuro. Los huecos y cambios de segmento
  cortan las líneas. Un rumbo ausente se dibuja como punto, no como flecha al norte.
- La vista inicial muestra piernas confirmadas cuando existen para el barco.
  `Todo el GPS` permite ver el registro completo, incluido lo posterior al último
  control. La duración del registro puede superar la duración de la regata.
- El encuadre se ajusta a los barcos seleccionados y al filtro. Las líneas
  punteadas muestran sus trayectorias completas para revisión retrospectiva;
  las continuas muestran el recorrido hasta el instante del replay.
- Medias, máximos y conteos describen las muestras cargadas para la vista. No
  equivalen necesariamente al agregado sobre todos los puntos originales.

La silver y sus piernas son retrospectivas. Que una velocidad sea observada
no convierte el conjunto en variables causales aptas para un predictor online.
La dirección/intensidad del viento, la validación de maniobras y el predictor
siguen pendientes. El eje y los candidatos de giro son exploratorios.

## Definición del análisis descriptivo

La ganancia se calcula cada 5 s para la ventana **[t−60, t]**. Para cada barco,
se mide la reducción de distancia a la próxima marca, fijada en su posición al
inicio de la ventana. Se resta la mediana de ese avance en una cohorte de al
menos tres barcos que permanecen en la misma pierna y segmento durante toda
la ventana. Se rechazan huecos >10 s, observaciones con más de 5 s de antigüedad,
piernas desconocidas, cambios de pierna y desplazamientos del control >30 m
entre extremos. La cifra puede asociarse a una muestra GPS hasta 5 s posterior;
`gainAt` conserva el tiempo exacto de cierre. No es ranking oficial ni predicción.

Para controles se usa la última posición conocida, con antigüedad máxima de
30 s; se omite una observación con salto instantáneo >6 m/s respecto de la
anterior. Las líneas con dos extremos necesitan ambos. Las posiciones se
exportan cada 5 s. Este filtro es conservador, no una validación física de boyas.

Los giros candidatos comparan la media circular de rumbos de [t−20,t−10] con
[t−5,t], al menos dos muestras en cada grupo, velocidad ≥1 kn y concentración
circular ≥0,95. Se muestran cambios entre 40° y 150°, separados por al menos
45 s. Se excluyen cambios de pierna y discontinuidades; no se afirma que sean
viradas o trasluchadas. El debrief conserva mayor ganancia, mayor pérdida y dos
giros destacados separados al menos 90 s.

El eje experimental agrupa los rumbos de una misma pierna en los últimos 120 s,
con actualización cada 30 s y velocidad ≥1 kn. Requiere ≥20 observaciones y
≥4 barcos, dos grupos separados entre 45° y 135°, al menos 20% de muestras y
dos barcos por grupo, y dispersión RMS ≤18°. Si no cumple, se abstiene. Usa la
bisectriz circular módulo 180°. La dispersión describe los rumbos, **no un
intervalo de confianza del viento**. No hay validación externa ni velocidad del
viento; también pueden influir corriente, maniobras y decisiones de navegación.

La idea de usar la bisectriz de rumbos de ambas amuras tiene un antecedente en
[Multi-Sensor System for Analysis of Maneuver Performance in Olympic Sailing](https://doi.org/10.3390/app15158629).
Ese estudio usa secciones identificadas de navegación y una referencia de
viento; nuestro agrupamiento automático y sus umbrales son una heurística propia
que todavía requiere validación. No se transfiere su precisión a esta POC.

| Resultado | Race 6 | Junior R9 |
| --- | ---: | ---: |
| Ventanas barco/instante de ganancia calculadas | 15.974 | 24.954 |
| Muestras visualizadas con ganancia asociada | 15.865 | 24.875 |
| Giros GPS candidatos | 312 | 546 |
| Ventanas pierna/instante de eje aceptadas / evaluadas con muestras | 33 / 190 | 67 / 330 |
| Controles únicos en el recorrido | 5 | 5 |

Estos conteos no miden precisión. La diferencia entre ventanas calculadas y
muestras asociadas se debe al muestreo temporal y al filtrado de asociación.
El módulo y los CSV de controles tienen hashes registrados en `connection.json`.

## Persistencia y ejecución

`.local/` guarda el snapshot exacto del backend, la silver completa, el JSON de
sesión y el registro de conexión. Está ignorada por Git y excluida del build.
El servidor solo expone el JSON de sesión mediante `GET /api/session` y los
archivos estáticos del front. Directorios como `.local/`, `scripts/` y `docs/`
no se exponen por rutas estáticas. No se sube el dataset a ningún servicio.

Esta es una integración local mediante archivos persistidos y una ruta HTTP de
lectura. No es un servicio de entrenamiento ni de procesamiento por demanda.
El servidor no debe presentarse como despliegue cloud/producción.

## Verificación reproducible

Desde `frontend/`:

```bash
npm test
npm run test:data
python3 scripts/verify_connection.py
npm run test:browser
npm run build
```

`verify_connection.py` coteja todas las posiciones mostradas con sus registros
silver: IDs, referencias, timestamps, coordenadas, velocidad y piernas. También
verifica los hashes de los archivos originales. Las pruebas unitarias cubren
ceros, ausencias, reloj compartido, muestreo, cortes y archivos inconsistentes.
La prueba de Chrome abre el caso real, reproduce, compara, cambia de regata y
revisa el ancho móvil; otra comprueba la recuperación ante falta de datos.

En la revisión posterior pasaron 56 tests del backend de la rama de Julia y los
dos checks de GitHub para `dc8671e` (confirmados por captura). Eso no ejecuta la
suite del snapshot posterior GPS. El job Frontend se incorporó al workflow y Julia
confirmó los tres checks aprobados en `64d9e2a`. `test:browser:ci` excluye `@real`;
`test:browser:real` falla sin sesión preparada y verifica el replay real cuando
está disponible. El funcionamiento de estas pantallas no valida el viento.

Después se repitió el pipeline completo desde bronze en un clon temporal limpio
de `64d9e2a`, obteniendo una sesión idéntica byte a byte. Pasaron el cotejo completo
de fuentes y la prueba real de Chrome. Ver [procedimiento y evidencia](ARRANQUE_LIMPIO.md).
Se usaron el mismo dataset y la misma Mac; falta la distribución compartida y la
reproducción por el otro integrante.

Resultado local: 6 pruebas JavaScript, 11 del adaptador/análisis Python y 3 de
Chrome aprobadas; build correcto. Se cotejaron las 83.014 posiciones contra silver y
los hashes de bronze sin cambios; además, 10.494 referencias temporales de
controles coinciden con su CSV original. El snapshot del backend coincide con
el commit indicado. El usuario hizo pull durante el trabajo; se recuperó solo
el front desde la copia de GitHub Desktop, conservando los módulos actualizados. La vista previa temporal de pruebas en 5174 se cerró;
no se detuvo el servidor del usuario en 5173.
