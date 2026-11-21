# Reproducir Sail-Data desde un clon limpio

> **Preparación para `develop`.** El ensayo usa el resumen por pierna y las
> maniobras del [PR #10](https://github.com/Jo4quin/Sail-Data/pull/10). Quedan
> pendientes la distribución remota del paquete y la validación en otra computadora.

Este procedimiento usa un paquete de **datos reales de entrada**, sin sesiones,
cachés ni resultados precalculados. Prepara GPS y piernas, viento/puestos/ganancias,
resumen por pierna y maniobras; verifica los resultados y construye la aplicación.
La muestra POC contiene dos regatas completas de campeonatos distintos: Melilla
Race 6 y Irish National Optimist Championships 2026 Junior R9.

## 1. Obtener código y paquete

Para repetir el ensayo, el equipo debe compartir:

- Acceso al repositorio y el SHA exacto del código que se desea verificar.
- `sail-data-poc-v1.zip`, distribuido por separado del repositorio.
- Esta guía y el enlace al video de la entrega.

El nombre, las regatas y el SHA-256 esperado están versionados en
[`config/reproduction-bundle.json`](../config/reproduction-bundle.json).
El paquete local se genera en `output/reproduction/sail-data-poc-v1.zip`.
No hay todavía una ubicación remota publicada. El ZIP puede entregarse por el
canal privado acordado o descargarse de S3 como se explica más abajo.

Clonar y seleccionar la versión del ensayo (reemplazar `SHA_DEL_ENSAYO`):

```sh
git clone https://github.com/Jo4quin/Sail-Data.git Sail-Data
cd Sail-Data
git checkout SHA_DEL_ENSAYO
```

Se necesitan Python 3.12 o posterior, Node.js 22.16 o posterior (recomendado: 24),
Git y acceso a Internet para instalar dependencias. Para el chequeo de navegador
se usa Google Chrome. No se necesita activar el entorno virtual ni instalar una
base de datos, ni credenciales de AWS cuando ya se dispone del ZIP.

## 2. Preparar y verificar

Colocar el ZIP junto a la carpeta del clon; si está en otra ubicación, pasar su
ruta real a `--bundle`. Ejecutar desde la raíz del repositorio.

**Windows / PowerShell:**

```powershell
python -m venv .venv
.venv/Scripts/python.exe frontend/scripts/reproduce.py --bundle ../sail-data-poc-v1.zip --browser
```

**macOS / Linux:**

```sh
python3 -m venv .venv
.venv/bin/python frontend/scripts/reproduce.py --bundle ../sail-data-poc-v1.zip --browser
```

En Linux deben estar disponibles las dependencias de sistema de Chrome; Playwright
informa cuáles faltan. La instalación del navegador puede requerir permisos del
sistema. Se puede preparar primero sin `--browser` y ejecutar luego la verificación
con ese parámetro y `--resume`. Eso no acredita el navegador hasta que pase.

El comando instala las herramientas de Python desde `requirements-dev.txt` y las
de Node mediante `npm ci` y `package-lock.json`. Usa el mismo intérprete Python
con el que se invoca, también para todos los subprocesos: no depende de un alias
`python3` en Windows.

La preparación hace lo siguiente:

1. Comprueba runtime y SHA-256 del ZIP antes de usar sus datos.
2. Extrae solo los archivos esperados y comprueba tamaño y hash de cada uno.
3. Genera la biblioteca y los resúmenes con el backend de este clon.
4. Calcula viento, puestos y ganancias con las referencias de ceñida documentadas.
5. Calcula maniobras y evidencia de pasos de boya.
6. Verifica integridad, contratos y correspondencia con la evidencia del backend.
7. Construye `frontend/dist/`.
8. Con `--browser`, inicia un servidor exclusivo del clon en el puerto 5188 y prueba
   catálogo, replay, piernas, maniobras y persistencia de una revisión al recargar.
   La revisión de prueba se elimina al terminar; no se toca una revisión previa.

No se copian resultados de otra instalación. La salida por defecto es
`frontend/.local/`. Si esa carpeta ya existe, el comando se detiene: usar
`--resume` para continuar una ejecución propia o `--output` para otra ubicación.
La biblioteca original de otra instalación no debe usarse como salida.

```powershell
.venv/Scripts/python.exe frontend/scripts/reproduce.py --bundle ../sail-data-poc-v1.zip --resume --browser
```

La reanudación exige el mismo paquete, código y runtimes, comprueba nuevamente los
datos extraídos y reutiliza etapas completas. Siempre repite los verificadores.
Después de instalar dependencias se puede añadir `--skip-install` para omitir
esa instalación. `--workers 2` habilita dos procesos de análisis; el valor por
defecto es 1 para limitar memoria. Si el puerto de prueba está ocupado, elegir
otro mediante `SAIL_TEST_PORT`; nunca se reutiliza el servidor de otro clon.

## 3. Abrir la aplicación

Desde la raíz:

```sh
node frontend/scripts/serve.mjs --dist
```

Abrir `http://127.0.0.1:5173`. La biblioteca POC debe mostrar dos regatas con
análisis, resumen por pierna y maniobras. La prueba no certifica exactitud náutica:
comprueba el procesamiento y el funcionamiento con esas entradas reales.

Para una salida fuera del directorio de código, usar el mismo destino al preparar
y al servir. Ejemplo PowerShell:

```powershell
.venv/Scripts/python.exe frontend/scripts/reproduce.py --bundle ../sail-data-poc-v1.zip --output ../sail-data-runtime
$env:SAIL_DATA_DIR = (Resolve-Path ../sail-data-runtime).Path
node frontend/scripts/serve.mjs --dist --port 5175
```

En macOS/Linux: `SAIL_DATA_DIR=/ruta/sail-data-runtime node frontend/scripts/serve.mjs --dist`.
Esto separa código, entrada, artefactos derivados y revisiones; permite usar una
ruta o volumen persistente configurado en otro entorno.

## 4. Evidencia y pruebas

`frontend/.local/reproduction-report.json` registra commit, hashes del código,
paquete, runtimes, etapas, conteos y hashes de las sesiones y análisis de maniobras.
`browser_verified` solo es verdadero si la prueba de navegador terminó correctamente.
Los informes de generaciones y cachés contienen evidencia adicional y rutas locales.

Para repetir el cálculo sin reutilizar cachés, ejecutar el mismo comando con
`--output` apuntando a una carpeta nueva. Comparar el objeto `artifacts` de ambos
informes; no comparar byte a byte los reportes que incluyen rutas, tiempos o IDs
de generación. Guardar ambos informes con el SHA de entrega.

Pruebas de lógica, datos y frontend desde la raíz en Windows:

```powershell
.venv/Scripts/python.exe -m pytest --basetemp tmp/pytest-reproduction
.venv/Scripts/python.exe -m unittest discover -s frontend/tests -p 'test_*.py'
node --test frontend/tests/*.test.mjs
```

Para repetir solo la prueba de navegador, después del build y con la biblioteca
preparada:

```sh
cd frontend
node node_modules/@playwright/test/cli.js test --config playwright.reproduction.config.mjs
```

Si los datos están fuera de `frontend/.local/`, definir `SAIL_DATA_DIR` con su
ruta absoluta. El informe principal solo se actualiza al volver a ejecutar
`reproduce.py --resume --browser`.

El ensayo realizado y sus límites se registran en
[REPRODUCCION_VERIFICADA.md](REPRODUCCION_VERIFICADA.md).

## 5. Generar otro paquete o el histórico completo

Estos comandos son para el equipo que ya tiene la extracción original. No hacen
scraping ni requieren el worker externo de TracTrac. Conservan las filas de las
regatas completas seleccionadas y no modifican la fuente. Cada subconjunto tiene
sus propios números de registro, manifiesto y hashes.

```powershell
# Dos regatas POC; elegir un nombre nuevo si el destino ya existe.
.venv/Scripts/python.exe frontend/scripts/data_bundle.py --dataset output/dataset/tractrac_raw_optimist_history --output output/reproduction/sail-data-poc-v1.zip

# Las 99 regatas activas, con el mismo formato y procedimiento.
.venv/Scripts/python.exe frontend/scripts/data_bundle.py --dataset output/dataset/tractrac_raw_optimist_history --output output/reproduction/sail-data-history-v1.zip --all
```

Para otro paquete, entregar también su archivo `.sha256` y pasar ese checksum
mediante `--sha256`. La preparación no presume que todas las regatas permiten
calcular viento/puestos: conserva los estados GPS y las causas de indisponibilidad.
El ensayo POC no acredita tiempos ni capacidad para el histórico completo.

## 6. Usar S3 como canal de distribución

El formato no cambia para AWS. Se puede subir el mismo ZIP a un **bucket privado**
y descargarlo antes de ejecutar la preparación. S3 aloja el paquete; no ejecuta
por sí solo el servidor Node ni el procesamiento Python.

Con AWS CLI configurado por el responsable del bucket, reemplazando `BUCKET`:

```sh
aws s3 cp output/reproduction/sail-data-poc-v1.zip s3://BUCKET/sail-data/datasets/poc-v1/sail-data-poc-v1.zip
aws s3 presign s3://BUCKET/sail-data/datasets/poc-v1/sail-data-poc-v1.zip --expires-in 3600
```

El destinatario puede descargar el ZIP desde ese enlace temporal sin configurar
credenciales AWS. La preparación sigue comprobando el checksum versionado. No
commitear el enlace firmado: quien lo posee puede usarlo mientras está vigente.
Cuando venza, el equipo genera otro; la copia ya descargada no vence.

Fuentes oficiales: [carga de objetos](https://docs.aws.amazon.com/AmazonS3/latest/userguide/upload-objects.html)
y [acceso temporal mediante enlaces firmados](https://docs.aws.amazon.com/AmazonS3/latest/userguide/using-presigned-url.html).

No se creó ningún recurso AWS ni se subieron datos como parte de este ensayo.
Antes de E3 quedan por decidir y verificar el servicio que ejecutará la aplicación,
los permisos de acceso, despliegue automatizado, persistencia compartida de revisiones,
respaldo y monitoreo. La ejecución local no demuestra por sí sola preparación cloud.
