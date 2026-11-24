# Sail-Data

Proyecto de análisis táctico de regatas a partir de telemetría GPS.

## Reproducción de la POC desde un clon limpio

La [guía de arranque vigente](frontend/docs/ARRANQUE_LIMPIO.md) prepara y verifica
dos regatas reales completas desde un ZIP de entradas con SHA-256 versionado.
No requiere copiar `.local/`, sesiones ni cachés de otra instalación. El paquete
está incluido en `data/poc/`; el mismo formato admite las 99 regatas con un ZIP externo.
El comando `frontend/scripts/reproduce.py` instala dependencias, ejecuta el
procesamiento, verifica evidencia y construye el frontend. `--browser` comprueba
el flujo real y el guardado de una revisión en un servidor exclusivo del clon.
Consultar [el ensayo y sus límites](frontend/docs/REPRODUCCION_VERIFICADA.md).

## Entrega 3: empaquetado y operación

La [guía de despliegue](deployment/README.md) construye dos imágenes, prepara las
entradas verificadas y prueba arranque, salud, persistencia y reversión con Docker.
Conserva el acceso privado y los cálculos de Joaquín, e integra preparación,
serving y monitoreo del predictor. Consultar el [SRD E3](docs/entrega3/SRD.md), la
[evidencia integrada](deployment/evidence-predictor-operations.json) y el
[seguimiento de los siete puntos](docs/entrega3/README.md). La [guía operativa](deployment/OPERACION.md)
describe registros/métricas HTTP, diagnóstico y respaldo/restauración de revisiones.
El [procedimiento ML](docs/entrega3/entrenamiento.md) permite repetir el entrenamiento
con insumos verificados; explicita el resultado exploratorio y sus límites.

## Biblioteca y replay con puestos y ganancias

La biblioteca permite abrir las 99 regatas activas de 22 campeonatos, con
búsqueda, filtros y carga individual. El [análisis del histórico](frontend/docs/ANALISIS_HISTORICO.md)
extiende el backend a las regatas con su ceñida inicial declarada: puesto por
pierna, metros y puestos ganados en 30 s frente a rivales fijos, y viento INS/AVG.
Consultar [ejecución local](frontend/README.md) y
[catálogo](frontend/docs/CATALOGO_REGATAS.md) y
[evidencia y límites](frontend/docs/INTEGRACION_PUESTOS.md). Esos indicadores describen
lo observado y no son un puesto general entre piernas. El predictor añade por
separado una estimación de ganancia a 30 s en primera ceñida, con versión y cobertura.

## Dataset

El [paquete de Entrega 2](data/poc/sail-data-poc-v1.zip) contiene las entradas
de Melilla Race 6 y Junior R9 del Irish National Optimist Championships 2026.
La [guía de ejecución](frontend/README.md#preparar-la-muestra-incluida)
explica cómo verificar el ZIP, preparar las dos regatas y abrir el replay.

La fuente actual es el historial público de replays de **TracTrac**, con una
muestra histórica de 100 regatas de Optimist, de las cuales **99 siguen activas**
tras la exclusión individual documentada en [dataset](docs/dataset.md#versión-activa-y-exclusión-manual).
Los datos se obtuvieron mediante
extracción automatizada del catálogo y descarga y decodificación de los archivos
que consume el visor; no mediante un export oficial ni scraping de imágenes.

El dataset completo se distribuye por separado del repositorio. El
[paquete de entrenamiento E3](docs/entrega3/entrenamiento.md) tiene versión,
checksum e importador; su distribución se realiza por canal privado.

Consultar [la descripción del dataset y las instrucciones de obtención](docs/dataset.md)
para conocer su cobertura, tablas, unidades, limitaciones y comandos de extracción.

## Procesamiento: primer bloque de diagnóstico

El código nuevo está en `sail_data/` y usa solamente la biblioteca estándar de
Python 3.12 o posterior. No depende del repositorio anterior. El comando de
diagnóstico conserva su función de inspección, sin modificar la fuente.

El siguiente bloque ya incorpora tres funciones de limpieza en
[`sail_data/cleaning.py`](sail_data/cleaning.py): preparación temporal,
reconstrucción acotada de velocidades y el experimento anterior de comparación
por pierna. La limpieza activa ahora usa la [revisión de saltos GPS](docs/gps.md),
independiente de la velocidad de la flota.
Consultar [sus reglas, uso y resultados](docs/cleaning.md). La integración con
asignación de piernas ya está disponible en `sail_data.pipeline`; produce una
**silver parcial**, con alcance y limitaciones en [procesamiento](docs/pipeline.md).
Los comandos de diagnóstico siguientes siguen siendo solo de inspección.

Instalación y verificaciones en PowerShell, desde la raíz:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.\.venv\Scripts\python.exe -m pytest
.\.venv\Scripts\python.exe -m ruff check sail_data tests
.\.venv\Scripts\python.exe -m ruff format --check sail_data tests docs README.md
```

Si `python` apunta al alias de Windows Store, usar un intérprete instalado
(`py -0p` permite listarlos). Si el entorno restringe el directorio temporal,
ejecutar pytest con `--basetemp tmp/pytest-local`; esa carpeta debe reservarse
exclusivamente para archivos temporales de pytest.

Primero ejecutar un subconjunto de **regatas completas**, en el orden del archivo:

```powershell
.\.venv\Scripts\python.exe -m sail_data.diagnostics output/dataset/tractrac_raw_optimist_history output/diagnostics/mi-subconjunto --max-races 2
```

Luego, para las 99 regatas activas:

```powershell
.\.venv\Scripts\python.exe -m sail_data.diagnostics output/dataset/tractrac_raw_optimist_history output/diagnostics/mi-historico
```

La carpeta de salida debe ser nueva y estar fuera de bronze. Consultar
`diagnostic.json`: incluye parámetros, hashes SHA-256 de los archivos usados,
manifiesto original, versión/hash del módulo y perfiles por `(race_id,
competitor_id)`. Los conteos, rangos, histogramas temporales y referencias a
registros permiten revisar hallazgos sin modificar la fuente. Un faltante en
`m_raw` es un dato de completitud, **no un rechazo de la posición**.

Las reglas y limitaciones están en [diagnóstico inicial](docs/diagnostics.md);
la decisión de procesamiento está en [ADR 0001](docs/adr/0001-diagnostico-inmutable.md).
CI ejecuta pytest y Ruff con las versiones de `requirements-dev.txt`. Los datos,
informes regenerables, entornos y cachés están excluidos de Git.

## Ejecutar el procesamiento integrado

Primero un subconjunto y luego el histórico, siempre con carpetas nuevas:

```powershell
.\.venv\Scripts\python.exe -m sail_data.pipeline output/dataset/tractrac_raw_optimist_history output/silver/mi-subconjunto --max-races 2
.\.venv\Scripts\python.exe -m sail_data.pipeline output/dataset/tractrac_raw_optimist_history output/silver/mi-historico
```

Los parámetros opcionales `--gps-percentile 0.95` y `--gps-return-ratio 0.1`
controlan la selección de candidatos y el criterio de regreso. Superar el
percentil por sí solo no modifica una observación. Se generan `telemetry.csv.gz` (posiciones
conservadas y columnas derivadas), `excluded.csv.gz` (originales excluidos con
motivo) y `report.json` (conteos por barco/regata, parámetros y hashes).
No se entrenan modelos ni se calculan ganancias tácticas.

El pipeline también agrega UTC uniforme, velocidades en m/s y nudos, e intervalos
en segundos y rumbos entre 0° y 360°, conservando originales y motivos de calidad.
Consultar [normalización y próximos pasos para comparar canchas](docs/normalization.md)
para ver las columnas y distinguir conversión de unidades de features relativas
a cada pierna. El esquema actual es `silver-partial-7-start-reference`.
El origen de la primera pierna se fija con las posiciones disponibles al momento
de la largada declarada; se conservan también las posiciones reportadas después.
Esto evita que un extremo que se desplaza tras largar cambie artificialmente
el eje del tramo. Ver [decisión y validación](docs/adr/0014-referencia-de-largada.md).

Para comparar barcos que reportan en segundos distintos, está disponible el paso
explícito `sail_data.pipeline.synchronize_fleet`: genera una grilla de un segundo,
interpola entre observaciones separadas hasta 10 segundos dentro de una misma
pierna y recalcula la geometría. No atraviesa pasos por boya ni extrapola.
Ver [uso, trazabilidad y piloto de Melilla](docs/synchronization.md). El comando
silver base todavía no lo ejecuta automáticamente; las salidas del piloto están
en `output/diagnostics/synchronization-melilla-v2` y quedan fuera de Git.

También calcula [avance, separación lateral y distancia al control](docs/course_geometry.md)
en metros y en proporción a la longitud de la pierna. Usa las posiciones de boyas
de `control_positions.csv.gz`, con punto medio para líneas/puertas. El parámetro
`--max-control-age-ms 10000` limita la antigüedad de esas posiciones. Los motivos
de geometría faltante y sus referencias aparecen en la tabla y el informe.

El pipeline resuelve también los mensajes históricos que identifican un control
y su extremo 0/1. Para contrastar las boyas con los barcos y obtener aproximaciones
separadas, consultar [revisión y estimación de boyas](docs/buoy_review.md):

```powershell
.\.venv\Scripts\python.exe -m sail_data.control_review output/dataset/tractrac_raw_optimist_history output/silver/mi-subconjunto output/diagnostics/mi-revision-boyas
```

Ese comando de revisión muestra zonas de paso, dispersión, cambios de rumbo y
referencias por separado. El pipeline integrado ya aplica
[referencias elegibles a marcas puntuales](docs/estimated_marks.md) cuando falta
una posición utilizable o discrepa claramente de los pasos. Conserva la geometría
reportada y los extremos de líneas/puertas. `--control-reference-radius-m 20`
configura el límite experimental de dispersión y estabilidad de las referencias.

## Puestos explícitos por pierna

`sail_data.ranking.rank_leg_snapshot` calcula puestos estimados y brechas sobre
barcos de una misma flota, pierna e instante. Recibe explícitamente `upwind`,
`reach` o `downwind`; en ceñida también necesita la dirección del viento.
Ver [reglas, columnas y ejemplo de uso](docs/ranking.md).

Para estimar esa dirección desde los rumbos GPS y calcular los puestos en una
sola llamada, usar `sail_data.ranking.rank_upwind_snapshot`. Devuelve las filas
con puestos y un informe con las dos bordadas, apoyos, parámetros y motivos.
Empieza con el eje provisional si falta una bordada; con ambas calcula la
bisectriz. Pasando su `wind["state"]` como `previous_wind_state` al siguiente
instante, conserva el viento anterior si falta una bordada; lo actualiza cuando
ambas vuelven a ser utilizables. Un barco por bordada permite calibrar. Ver [seguimiento
temporal, procedencia de la estimación y ensayos](docs/wind.md).

Estos módulos todavía no agregan columnas a la silver ni clasifican los tipos
de tramo automáticamente. La integración y la sincronización temporal de barcos
quedan para el siguiente bloque. CI ejecuta los tests con su configuración existente.

## Ganancia relativa entre instantes

`sail_data.relative_gain.relative_gain_between_snapshots` compara dos instantes
de la misma flota y pierna. Recibe el tamaño de esa flota en la regata y calcula
N como el 20 % de sus rivales, con mínimo 8 (ambos configurables), limitado solo
a los rivales existentes. Selecciona N por cercanía en avance al inicio y conserva
sus identidades, la geometría y el viento inicial durante el intervalo.
Devuelve metros ganados (mediana frente a esos rivales), puestos ganados dentro
del grupo fijo y evidencia por comparación. Un rival faltante deja el label nulo
con su motivo; no se lo reemplaza automáticamente.

Consultar [reglas, uso y piloto real](docs/relative_gain.md). Usa las dependencias
existentes; se verifica con `python -m pytest tests/test_relative_gain.py`.
Los resultados son labels retrospectivos y no deben usarse como entradas del
modelo. Este bloque tampoco cambia la silver ni exporta el histórico completo.

## Clasificación geométrica de piernas

`sail_data.leg_types.classify_leg_geometry` clasifica el eje entre controles
respecto del viento estimado: ceñida hasta 60°, reach entre 60° y 120°, y popa
desde 120°. Son límites iniciales configurables. Usa puntos medios de líneas y
portones y conserva el ángulo y los motivos de indisponibilidad. Ver [uso,
alcance y ensayo de un recorrido real](docs/leg_types.md). La asignación por pasos
ya existente identifica la pierna de cada barco; este bloque agrega el tipo de
navegación y todavía no está conectado a la exportación silver.

`sail_data.pipeline.process_fleet_rankings` conecta el viento temporal, la
clasificación y los puestos para una flota/regata preparada. Recibe una ceñida
inicial confirmada y selecciona automáticamente el método de puesto de cada
pierna; conserva estados, motivos y antigüedad del viento. Las etiquetas usan
el promedio circular acumulado de bisectrices de la ceñida de referencia (AVG);
los escalones de ceñida usan el viento instantáneo o retenido (INS). Reach y
popa no actualizan el viento. Ver [uso, resultados
de una regata completa y límites pendientes](docs/fleet_ranking.md). Compara los
timestamps recibidos, que pueden sincronizarse antes con `synchronize_fleet`;
el comando de exportación silver aún no invoca automáticamente estos pasos.
