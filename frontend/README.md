# Sail-Data · biblioteca de regatas y replay

Para una **instalación desde cero**, usar la
[guía de reproducción desde un clon limpio](docs/ARRANQUE_LIMPIO.md).
Incluye paquete de dos regatas reales con checksum, preparación automática,
verificación en navegador y alternativa de distribución privada por S3.
Los comandos individuales de esta página sirven para trabajar sobre un dataset
que ya está disponible.

La pestaña **Resumen por pierna** compara duración, distancia medida, velocidad
media, cobertura GPS y puesto de paso. Muestra las diferencias frente a un barco
elegido y frente al primero de la clase, con acceso al replay y exportación CSV.
La primera pierna se mide desde la señal de largada. Ver
[definiciones, límites y actualización de bibliotecas](../docs/leg_summary.md).
Para una biblioteca ya preparada: `npm run summarize:library`.

La biblioteca permite abrir **99 regatas de 22 campeonatos**, con búsqueda y
filtros por campeonato o disponibilidad. El análisis de **viento, puestos por
pierna y ganancias** se puede ejecutar para todo el histórico, con la primera
pierna de ceñida confirmada por Julia. Cada regata se carga por separado.
La ejecución dejó **89 con análisis** y **10 con GPS**, pendientes por falta
de geometría utilizable de controles. Consultar
[análisis del histórico y reanudación](docs/ANALISIS_HISTORICO.md),
[el catálogo y su preparación](docs/CATALOGO_REGATAS.md) y
[las métricas de Melilla](docs/INTEGRACION_PUESTOS.md).

## Preparar la muestra de Entrega 2

El [ZIP de la POC](../data/poc/sail-data-poc-v1.zip) incluye las entradas de dos
regatas Optimist reales y su [SHA-256](../data/poc/sail-data-poc-v1.sha256).
En Windows, usar una ruta de clon corta, como `C:\src\Sail-Data`, para que el
análisis pueda crear sus archivos temporales. Desde la raíz del clon, con Python
3.12 o posterior y Node.js 22.16 o posterior, verificar la huella antes de extraer:

```sh
python -c "import hashlib; from pathlib import Path; p=Path('data/poc/sail-data-poc-v1.zip'); expected=p.with_suffix('.sha256').read_text(encoding='ascii').split()[0]; assert hashlib.sha256(p.read_bytes()).hexdigest() == expected, 'SHA-256 incorrecto'; print('SHA-256 correcto')"
```

Con la huella verificada, preparar las regatas y abrir el servidor local.

```sh
python -m zipfile -e data/poc/sail-data-poc-v1.zip output/poc-entrada
python frontend/scripts/connect_library.py --dataset output/poc-entrada
python frontend/scripts/analyze_library.py --references frontend/config/upwind-references.json --workers 1
node frontend/scripts/serve.mjs
```

Si el intérprete se llama `python3`, usar ese nombre en los comandos de Python.
Abrir **http://127.0.0.1:5173** para ver Melilla Race 6 y Junior R9 del Irish
National Optimist Championships 2026. Las sesiones generadas quedan en
`frontend/.local/`.

Para comprobar los archivos publicados y cotejar las métricas con la evidencia:

```sh
node frontend/scripts/verify_library.mjs
python frontend/scripts/verify_library_analysis.py
```

## Arranque del replay e histórico completo

Si los datos ya están preparados, desde `frontend/`:

```sh
npm run dev
```

Abrir **http://127.0.0.1:5173**. Si el servidor estaba abierto antes de actualizar
el código, detenerlo con Ctrl+C, volver a iniciarlo y recargar la página.
Para otro puerto: `npm run dev -- --port 5175`.

Para preparar una instalación nueva, con Python 3.12 recomendado y Node.js 22.16
o posterior:

```sh
npm run connect:melilla -- --dataset "/ruta/tractrac_raw_optimist_history"
python3 scripts/verify_connection.py
npm run connect -- --dataset "/ruta/tractrac_raw_optimist_history"
npm run analyze:library
npm run verify:library
npm run verify:analysis
npm run dev
```

`connect:melilla` es opcional: sin ese paso, todas las regatas se preparan como
GPS. El dataset completo se conserva fuera de Git. La preparación ejecuta el
backend de esta copia local y registra hashes de código y fuentes.
La referencia inicial para las 99 regatas está declarada en
`config/upwind-references.json`. El comando de análisis requiere esa confirmación
y conserva la procedencia; admite excepciones por UUID.

Las métricas del backend son:

| Vista | Definición |
| --- | --- |
| Puesto en la pierna | Orden estimado entre barcos comparables de esa pierna y ese instante; muestra el tamaño del grupo. |
| Ganancia en 30 s | Mediana de metros ganados frente al mismo grupo de rivales seleccionados al inicio. |
| Puestos en 30 s | Cambio de puesto dentro de ese grupo fijo, positivo si gana. |
| Viento | INS para puestos de ceñida; AVG acumulado para clasificar piernas; fuente, soporte nuevo y antigüedad. |
| Controles | Geometría efectiva del backend, con largada fija y marcas estimadas cuando corresponda. |
| Comparación y gráficos | Mismo reloj para hasta tres barcos; huecos y resultados faltantes permanecen explícitos. |

Los puestos son por pierna, no el puesto general ni los resultados oficiales.
Las ganancias se muestran al **final** de sus 30 segundos, sin reemplazar rivales
faltantes. El viento no está validado contra un instrumento.

La preparación sincroniza posiciones a 1 s; el viento se calcula cada segundo.
La pantalla muestra cuadros comunes cada 5, 10, 15 o 30 s según el tamaño de la
regata, siempre conservando ganancias de los últimos 30 s. Esto **no implementa ventanas
de 5 s para estimar viento**. La velocidad mostrada se deriva del GPS. El reloj
cero es la primera observación conservada, y se muestra también UTC.

La demo sintética solo se abre explícitamente con `/?demo=1`. La conexión anterior
a silver y su analítica provisional siguen disponibles para reproducir la POC:
`npm run connect:legacy -- --dataset /ruta --max-races 2`. No producen las métricas
nuevas y se identifican con una versión de análisis distinta. Si existe un
catálogo, la interfaz lo prioriza sobre esa sesión individual.

## Maniobras y pasos de boya

Después de preparar el análisis de la biblioteca, ejecutar
`npm run maneuvers:library` para habilitar la pestaña **Maniobras**.
En Windows, desde la raíz: `.venv/Scripts/python.exe frontend/scripts/prepare_maneuvers.py`.
Incluye detecciones revisables, ejecución y comparación con rivales, velocidades
de paso de boya con parámetros ajustables y señalamientos con respuestas.
Entrenadores y regatistas pueden confirmar o descartar. La revisión se guarda
localmente; cuentas compartidas y sincronización quedan para una etapa futura.
Consultar [definiciones, persistencia y regeneración](docs/MANIOBRAS.md).

## Evaluación de tramos en el replay

Al publicar el análisis de la biblioteca se actualizan las estimaciones del
modelo activo. El modelo inicial es gradient boosting con GPS y viento. En una biblioteca ya
analizada, correr `npm run predictor:library` regenera las predicciones sin
volver a ingestar el GPS ni recalcular las métricas de la regata.
En **Mis regatas → Estado del modelo** se muestran el nombre y la versión
activos, la cobertura, el error y el estado de actualización.
En **Recorrido**, la tarjeta **Evaluación del tramo**
compara la ganancia observada y la esperada en una ventana de 30 s de la primera
ceñida del barco seleccionado. Consultar el [entrenamiento, la reproducción y la
regla de actualización](../experiments/predictor/README.md).

## Verificación

```sh
npm ci
npm test
npm run test:data
npm run build
npx playwright install chrome
npm run test:browser:ci
# Con Melilla preparada:
python3 scripts/verify_connection.py
npm run verify:library
npm run test:browser:real
```

`npm run build` genera estáticos en `dist/`; `npm run preview` sirve esos estáticos
junto con la biblioteca y las sesiones locales. No publica datos ni crea un servicio remoto.
Los datos y evidencia se guardan en `.local/`, excluida de Git. La conexión de Melilla deja
una ejecución en `.local/backend-runs/` y reemplaza la sesión servida solo después
de completar los cálculos y comprobaciones. `connection.json` debe corresponder
al hash de `session.json`; el verificador detecta una interrupción entre ambos.

La documentación y resultados de la POC anterior se conservan en
[el índice histórico](docs/README.md) y [EVIDENCIA_POC.md](docs/EVIDENCIA_POC.md).
