# Reproducir Sail-Data desde un clon limpio

> **Actualización 23/11/2026:** esta rama reúne reproducción, paquete de datos,
> predictor y monitoreo del PR #17 con las correcciones operativas de #15/#16.
> El ensayo integrado `fca3f6a` publicó 2.843 estimaciones en las dos regatas;
> Docker y Chrome verificaron API, replay y recuperación. No acredita precisión
> predictiva ni reemplaza la evaluación en campeonatos nuevos.

Este procedimiento usa un paquete de **datos reales de entrada**, sin sesiones,
cachés ni resultados precalculados. Prepara GPS y piernas, viento/puestos/ganancias,
resumen por pierna, maniobras y predicciones; verifica los resultados y construye
la aplicación. Las dependencias del predictor se instalan en el entorno virtual.
La muestra POC contiene dos regatas completas de campeonatos distintos: Melilla
Race 6 y Irish National Optimist Championships 2026 Junior R9.

## 1. Obtener código y paquete

Para repetir el ensayo, el equipo debe compartir:

- Acceso al repositorio y el SHA exacto del código que se desea verificar.
- El paquete `data/poc/sail-data-poc-v1.zip`, incluido en este repositorio privado.
- Esta guía y el enlace al video de la entrega.

El nombre, las regatas y el SHA-256 esperado están versionados en
[`config/reproduction-bundle.json`](../config/reproduction-bundle.json).
El paquete ya está publicado por Joaquín en el #14; no hace falta conseguirlo
por otro canal ni acceder a AWS. Su SHA-256 también está en
[`data/poc/sail-data-poc-v1.sha256`](../../data/poc/sail-data-poc-v1.sha256).
Para otros subconjuntos o el histórico se conserva la alternativa de un ZIP
externo, distribuido por el canal privado acordado o por S3.

Clonar y seleccionar la versión del ensayo (reemplazar `SHA_DEL_ENSAYO`):

```sh
git clone https://github.com/Jo4quin/Sail-Data.git Sail-Data
cd Sail-Data
git checkout SHA_DEL_ENSAYO
```

Se necesitan Python 3.12 o posterior (3.12 en CI), Node.js 22.16 o posterior (recomendado: 24),
Git y acceso a Internet para instalar dependencias. Para el chequeo de navegador
se usa Google Chrome. No se necesita activar el entorno virtual ni instalar una
base de datos, ni credenciales de AWS cuando ya se dispone del ZIP.

## 2. Preparar y verificar

Ejecutar desde la raíz del repositorio. En Windows conviene una ruta corta,
como `C:\src\Sail-Data`, por la profundidad de las cachés. Los comandos usan
Python 3.12 explícitamente; si se eligió otra versión compatible, ajustar el
selector del primer comando y conservar el Python de `.venv` para los siguientes.

**Windows / PowerShell:**

```powershell
py -3.12 -m venv .venv
.venv/Scripts/python.exe frontend/scripts/reproduce.py --bundle data/poc/sail-data-poc-v1.zip --browser
```

**macOS / Linux:**

```sh
python3.12 -m venv .venv
.venv/bin/python frontend/scripts/reproduce.py --bundle data/poc/sail-data-poc-v1.zip --browser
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
.venv/Scripts/python.exe frontend/scripts/reproduce.py --bundle data/poc/sail-data-poc-v1.zip --resume --browser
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

Mantener esa terminal abierta; detener con `Ctrl+C`. Para volver a abrir, repetir
solo el comando del servidor: no hace falta recalcular los datos. Consultar
`http://127.0.0.1:5173/health/ready` para comprobar disponibilidad y
`http://127.0.0.1:5173/health/metrics` para diagnóstico del proceso. La salud del
servicio no certifica la calidad del viento ni del modelo.

Para una salida fuera del directorio de código, usar el mismo destino al preparar
y al servir. Ejemplo PowerShell:

```powershell
.venv/Scripts/python.exe frontend/scripts/reproduce.py --bundle data/poc/sail-data-poc-v1.zip --output ../sail-data-runtime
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

El ensayo de esta guía con la muestra incluida, sobre el commit limpio
`093fe297a1d480402db41807c557da707948fd9b`, está en
[evidencia de arranque de E3](../../docs/entrega3/evidencia-arranque.md).
Ese SHA reproduce el ensayo descriptivo anterior. Para el flujo integrado con
predictor usar `fca3f6aabfe6d101993d8bc4815ac624497fd985`; la
[evidencia de integración](../../deployment/evidence-predictor-operations.json)
distingue la prueba con contenedores del clon independiente anterior.
El ensayo Windows anterior del #13 se conserva en
[REPRODUCCION_VERIFICADA.md](REPRODUCCION_VERIFICADA.md); no incluye el modelo nuevo.

### Si el arranque se detiene

| Mensaje o síntoma | Acción |
| --- | --- |
| Falta Python, Node o npm | Instalar los runtimes indicados y volver a crear `.venv` con el Python elegido |
| El ZIP no coincide con el SHA-256 | Comprobar que código y paquete corresponden al mismo commit; recuperar el ZIP de ese commit sin cambiar el checksum esperado |
| La salida ya existe | Reanudar la ejecución propia con `--resume`; si cambió código/runtime/paquete, usar una carpeta nueva con `--output` |
| Puerto 5188 ocupado durante la prueba | Cerrar la instancia propia anterior o elegir otro `SAIL_TEST_PORT` y reanudar; la prueba no reutiliza servidores ajenos |
| Puerto 5173 ocupado al abrir | Usar `node frontend/scripts/serve.mjs --dist --port 5175` y abrir ese puerto |
| Biblioteca no disponible o salud 503 | Revisar `SAIL_DATA_DIR`, el reporte de reproducción y los logs; seguir el [procedimiento operativo](../../deployment/OPERACION.md) antes de reemplazar archivos |

El workflow `reproduction.yml` ejecuta este flujo integrado con entradas reales
en Ubuntu y Windows y conserva el informe por plataforma. Su configuración no
equivale a una ejecución exitosa: registrar el enlace y resultado del run tras
publicar esta rama. El predictor usa el contrato y comandos del PR #17.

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
El ensayo POC no acredita por sí solo tiempos del histórico. La medición separada
de las 99 regatas está en [rendimiento](../../docs/entrega3/no-funcionales.md).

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
El [despliegue privado con contenedores](../../deployment/README.md) y el
[procedimiento operativo](../../deployment/OPERACION.md) documentan el trabajo
posterior: empaquetado, salud, persistencia, respaldo y reversión ya ensayados.
La integración del modelo fue probada en Docker y Chrome localmente. Siguen
pendientes los nuevos checks remotos y la elección del commit final de entrega.
No se ofrece un servicio público multiusuario ni se acredita cloud solo por abrir
la aplicación en el navegador local.
