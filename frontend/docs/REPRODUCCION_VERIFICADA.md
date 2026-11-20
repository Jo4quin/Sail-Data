# Reproducción verificada desde un clon limpio

Fecha del ensayo: 20/11/2026. Procedimiento: [ARRANQUE_LIMPIO.md](ARRANQUE_LIMPIO.md).
Los dos informes completos, con hashes del código y resultados, están en
[reproduction-evidence.json](reproduction-evidence.json).

## Qué se ejecutó

Se creó un snapshot local de los cambios de reproducción sobre `c1ba2a6` y se
clonó en una carpeta independiente con espacios en su nombre. Se creó un entorno
virtual nuevo y se instalaron las dependencias desde `requirements-dev.txt` y
`package-lock.json`. No se copiaron `.venv`, `node_modules`, `.local`, sesiones
precalculadas ni cachés de la instalación original.

El snapshot ensayado es `fae8f3dc6a9a70c8ae5fd0b883b0da93bc08635f`.
Es un commit **local de verificación**, no un commit publicado ni el SHA definitivo
de entrega. El código de ejecución queda identificado también por sus hashes en
el informe. La documentación y el ajuste de una prueba de interrupción se
completaron posteriormente en el workspace principal. Para entregar, integrar
los cambios y comunicar el SHA definitivo con el ZIP correspondiente.

Entorno probado: Windows 11, Python 3.15.2, Node.js 24.22.1 y Google Chrome.
La ejecución recibió únicamente el código y `sail-data-poc-v1.zip`:

- Tamaño del ZIP: 3.440.886 bytes.
- SHA-256: `e9b0f777f3f89f3ae6f211a0d803b63035456a087ec91270ec1ffd4f0523e40c`.
- Regatas completas: Melilla Race 6 e Irish National Optimist Championships 2026 Junior R9.
- Entradas: 173.619 filas de telemetría, más las tablas de barcos, clases,
  recorridos, pasos y posiciones de controles; manifiestos y hashes.

Se ejecutó `reproduce.py --bundle <ZIP> --browser`. El proceso generó GPS y
piernas, análisis de flota, maniobras y pasos de boya; comprobó integridad y
correspondencia con evidencia del backend, y construyó el frontend.

## Resultado observado

| Comprobación | Resultado |
| --- | --- |
| Regatas con análisis | 2 de 2; ninguna degradada a GPS ni no disponible |
| Puntos publicados para visualización del análisis | 30.072 |
| Valores de ganancia verificados | 19.484 |
| Cuadros de viento verificados | 747 |
| Detecciones de maniobras | 1.770 |
| Pasos de boya con evidencia | 447 |
| Prueba real de navegador | 1 aprobada; ninguna omitida |

La prueba del navegador inició un servidor exclusivo del clon. Comprobó las dos
tarjetas del catálogo y, en la regata predeterminada, el mapa, el resumen por
pierna, las maniobras, una confirmación persistida al recargar y el acceso al
intervalo del replay. Eliminó su revisión al finalizar. No reutilizó el servidor
de la instalación original.

La preparación de GPS/piernas, flota y maniobras demoró aproximadamente 136 segundos
en el primer cálculo. Este tiempo excluye descarga e instalación de dependencias,
verificadores, build y navegador; no es una estimación de capacidad en AWS.

## Repetición independiente

Se ejecutó nuevamente el mismo código y paquete con `--skip-install --output
tmp/repeat-runtime`, partiendo de una carpeta inexistente. Se extrajeron otra vez
las entradas y se recalcularon todas las etapas, sin reutilizar las cachés de la
primera ejecución. Los cuatro artefactos finales fueron idénticos por SHA-256:

| Artefacto | SHA-256 |
| --- | --- |
| Junior R9: sesión | `b258c55651d2dd110b036984695cfe3302bd568d1265dfbad701e4a88dce6380` |
| Junior R9: maniobras | `91fdda501db1056735c991ca3f90fde5e1398f3d98f095883783d73bd5b17f0e` |
| Melilla Race 6: sesión | `f0e6e250e8103cca130f6bede74fa7cf6a6c09a440c5ebbfdf1549a0ccda2262` |
| Melilla Race 6: maniobras | `cc043b5ab68a7389e3905ab56af0f1464342691918c3568705a4748ae55e9a7d` |

La segunda ejecución demoró aproximadamente 109 segundos en esas tres etapas.
Su informe indica `browser_verified: false` porque no repitió el navegador;
la primera ejecución sí lo verificó. También se comprobó la reanudación de la
primera ejecución con verificadores y navegador, manteniendo los resultados.

## Regresiones y controles

El ensayo inicial descubrió que el nombre de un temporal de evidencia superaba
el límite clásico de rutas de Windows al ejecutarse bajo un clon anidado.
Se acortó ese nombre conservando el reemplazo atómico y se agregó una prueba con
una ruta larga. Se ajustó la prueba de escritura interrumpida para reconocer los
temporales sin depender del nombre anterior; sigue comprobando que las sesiones
y evidencias publicadas no se dañan y que la recuperación funciona.

Validación final en el workspace:

- Backend: 379 pruebas aprobadas.
- Adaptadores, análisis y paquete: 38 pruebas aprobadas, incluidas 6 nuevas de
  integridad, rutas, repetición y ejecución completa con un fixture pequeño.
- Contratos y lógica JavaScript: 22 pruebas aprobadas.
- Subconjunto Windows con advertencias de encoding como errores: 15 aprobadas
  (incluidas en las 38 anteriores).
- Ruff y formato: correctos; `git diff --check`: correcto.

El workflow de Windows incorpora las pruebas del paquete sin necesitar descargar
los datos reales. El CI sintético no sustituye la prueba real documentada aquí.

## Alcance pendiente

Este ensayo demuestra reproducción local desde un clon independiente en la misma
computadora. No demuestra ejecución en otra computadora, Linux, macOS o AWS;
tampoco valida la exactitud náutica de las detecciones ni mide el procesamiento
completo de las 99 regatas.

El ZIP está disponible localmente en `output/reproduction/`; su publicación remota
sigue pendiente. No se crearon recursos AWS ni se subieron datos. La guía incluye
el procedimiento para distribuirlo por S3 y mantiene separados código y datos
mediante `--output` y `SAIL_DATA_DIR`. El despliegue del servicio y la persistencia
compartida de revisiones corresponden a la siguiente etapa.
