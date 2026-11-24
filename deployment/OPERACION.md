# Observar y operar la aplicación

Este procedimiento cubre el servicio descriptivo empaquetado y las revisiones.
Usa el Compose y las variables de la [guía de despliegue](README.md). Mantener el
acceso privado; no agrega usuarios autenticados, un dashboard público ni alertas
externas. El monitoreo de calidad del modelo se completa cuando exista serving.

Verificación local del 21/11/2026: el commit limpio `1ed2728` pasó el ensayo Docker
con las dos regatas reales, incluyendo registros/métricas ante catálogo inválido,
recuperación y restauración de revisión. Los cuatro hashes de sesiones/maniobras
son idénticos a los del ensayo anterior (`202830c`). También pasaron 27 pruebas
Node, 10 de interfaz y cuatro de respaldo. La [evidencia](evidence-operations.json)
registra versiones, alcance y límites. La versión posterior `89fb3eb` pasó
[CI](https://github.com/Jo4quin/Sail-Data/actions/runs/44962395526) y el
[ensayo Linux](https://github.com/Jo4quin/Sail-Data/actions/runs/44962395537).

## Consultar estado y versión

La corrección del PR #15 se verificó también combinada con estos logs, métricas
y respaldos. Pasaron 27 pruebas Node y el ensayo Docker, incluyendo pérdida y
restauración de `report.json` con el servidor en funcionamiento. La
[evidencia de integración](evidence-pr15-operations.json) conserva los hashes y
el alcance; los ensayos reales del #15 están [registrados aparte](evidence-pr15-fixes.json).

Con el servicio arrancado (reemplazar el puerto si se configuró otro):

```bash
curl -sS -i http://127.0.0.1:5173/health/live
curl -sS -i http://127.0.0.1:5173/health/ready
curl -fsS http://127.0.0.1:5173/health/metrics
docker compose -p sail-data logs --tail 100 --follow
```

`live` comprueba que responde el proceso. `ready` devuelve 503 cuando catálogo,
UI o archivos requeridos no están disponibles; también identifica la generación
consultada. La integridad completa se verifica al arrancar. `metrics` muestra
versión, inicio del proceso, contadores, memoria y tiempos por ruta. Puede seguir
respondiendo aunque los datos estén rotos: permite diagnosticar el fallo.

`predictorStatusUrl` remite a `/api/catalog`: su campo `predictor` conserva la
versión, cobertura, MAE por regata, última evaluación y fallos de actualización
publicados por el pipeline del PR #17. Un `ready` verde no acredita precisión
del modelo ni disponibilidad de estimaciones para todas las ventanas. Si falla
una actualización, el replay conserva el comportamiento de degradación y las
predicciones compatibles definido por Joaquín.

## Qué significan los registros y métricas

El commit integrado `fca3f6a` pasó el ensayo Docker con dos regatas reales,
2.843 predicciones, métricas, respaldo/restauración, pérdida del informe de
maniobras y reversión. También pasaron 31 pruebas Node y 15 de navegador
(13 sintéticas y dos reales). La [evidencia integrada](evidence-predictor-operations.json)
conserva imágenes, hashes y límites; los nuevos checks remotos esperan el push.

Cada respuesta lleva `X-Request-Id`; el registro JSON del mismo ID permite ubicar
la solicitud. Catálogo, sesiones, maniobras, predicciones y revisiones agregan
`X-Sail-Generation` cuando pudieron identificar la generación. Un registro HTTP
contiene versión del código, método, ruta agrupada, estado, duración, generación
y código de error técnico cuando está disponible.

Las rutas agrupan los IDs (`/api/races/:id`, por ejemplo). No se registran URLs
completas, query strings, cabeceras de autorización, IPs, nombres, notas, cuerpos
de solicitudes/respuestas ni rutas locales de archivos. Los códigos como
`EACCES`, `ENOENT` o `INVALID_JSON` permiten orientar la revisión sin volcar el
contenido de un archivo. La imagen escribe JSON por línea en stdout; la comprobación
de integridad previa al servidor mantiene su propio informe legible.

| Campo de `/health/metrics` | Interpretación |
| --- | --- |
| `release`, `startedAt`, `uptimeSeconds` | Versión y vida del proceso actual |
| `requests.completed` | Solicitudes terminadas o abortadas desde ese arranque |
| `requests.inFlight` | Solicitudes en curso; puede incluir la consulta de métricas |
| `requests.serverErrors` | Respuestas terminadas con estado 5xx |
| `requests.aborted` | Conexiones cerradas antes de terminar la respuesta |
| `byRoute` | Cantidad, suma/media/máximo de duración en milisegundos por método, ruta y resultado |
| `memoryBytes` | RSS y heap actuales del proceso Node, en bytes |
| `lastObservedGeneration` | Última generación observada en una respuesta; no garantiza que siga disponible |

Los contadores se reinician al reemplazar/reiniciar el proceso. Son acumulados,
no tasas instantáneas ni percentiles. Para calcular una tasa entre dos consultas,
usar la diferencia de contadores y de tiempo solo si `startedAt` no cambió.
La consulta se contabiliza después de emitir su respuesta. Las duraciones miden
el trabajo HTTP hasta entregar la respuesta al sistema operativo, no todo el
tiempo de red o renderizado del cliente. Una conexión abortada queda diferenciada
y no se cuenta dos veces por los eventos `finish`/`close`.

La memoria informada no es el pico de la preparación Python ni la memoria total
del contenedor. Tiempos por etapa y versiones de entrada están en
`reproduction-report.json`; la [medición separada del histórico](evidence-history.json)
registra 99 regatas y memoria del árbol de procesos de preparación.
Compose limita y rota sus logs. Para conservar evidencia entre reemplazos,
guardarlos antes de ejecutar `down` y mantener el informe con su commit y fecha.

## Diagnóstico y recuperación

1. Guardar versión, `ready`, `metrics` y logs. Buscar el `X-Request-Id` de una
   respuesta problemática; usar ruta, estado y código de error para localizarla.
2. Si falla el arranque, revisar el verificador de integridad en los logs. Si
   `live` funciona y `ready` da 503, comprobar la pareja imagen/datos seleccionada
   y ejecutar los verificadores sobre esa salida. No borrar ni reparar el JSON
   publicado a mano: volver a una salida válida o regenerar en un directorio nuevo.
3. Ante `EACCES`, comprobar UID/GID y permisos del directorio de revisiones. Ante
   `ENOSPC`, liberar capacidad fuera de la generación activa antes de reintentar.
   Un 409 de revisión indica una edición concurrente: recargar antes de guardar.
4. Restaurar la pareja imagen/datos anterior siguiendo la guía. Esperar salud y
   abrir una regata. El contador de errores previo puede conservarse hasta reiniciar;
   verificar que no aparezcan nuevos errores tras la recuperación.
5. Si se dañaron revisiones, detener el servicio y restaurar un respaldo verificado
   en un directorio nuevo; conservar el anterior para investigar.

La prueba de contenedores fuerza un catálogo inválido, comprueba el 503 de salud
y el 500 de catálogo, sus registros y contadores, y verifica la recuperación.
Eso demuestra detección y operación; no establece disponibilidad garantizada,
un SLA ni una tasa de error aceptada por el PRD.

## Respaldar y restaurar revisiones

Ejecutar desde la raíz del repo, con Python 3.12+. Los datos de análisis se
regeneran desde el ZIP; el respaldo siguiente conserva el trabajo humano.
Detener el servicio antes de respaldar para obtener una copia consistente entre
regatas. Guardar los ZIP fuera de la carpeta de revisiones y del repositorio.

```bash
docker compose -p sail-data down
python3 deployment/reviews_backup.py backup \
  --source /ruta/revisiones --archive /ruta/respaldos/revisiones-2026-11-21.zip
```

El comando devuelve cantidad de archivos y SHA-256. Conservar ese hash junto al
respaldo. La carpeta de respaldos debe existir; un ZIP existente no se sobrescribe.
Se rechazan archivos parciales, symlinks y entradas inesperadas. El límite es de
1000 revisiones, 2 MiB por archivo y 256 MiB totales sin comprimir.

```bash
python3 deployment/reviews_backup.py restore \
  --archive /ruta/respaldos/revisiones-2026-11-21.zip \
  --sha256 HASH_GUARDADO --target /ruta/revisiones-restauradas
```

El destino debe ser nuevo. Se verifica SHA-256 del ZIP, manifiesto, hashes de
archivos y JSON UTF-8 antes de escribir; se rechazan rutas extra y duplicadas.
No se reemplaza una biblioteca existente. Una interrupción al escribir exige
otro destino nuevo. Esto comprueba integridad de copia, no migra el esquema de
revisiones: usar una versión de la aplicación compatible y verificar la lectura.

Configurar `SAIL_REVIEWS_DIR` con la ruta restaurada, conservar el resto de la
pareja de despliegue, iniciar con `up -d --wait` y abrir una revisión. La prueba
automática hace esta restauración en una carpeta nueva y confirma que la API
devuelve exactamente la revisión guardada antes de detener el servicio.

En Windows, usar `py -3.12` o WSL. Ninguna prueba de este procedimiento escribe
en las revisiones del usuario: se ejecuta sobre salidas temporales propias.

Referencias: [Node: memoria del proceso](https://nodejs.org/docs/latest-v24.x/api/process.html#processmemoryusage)
y [Node: finalización de respuestas HTTP](https://nodejs.org/docs/latest-v24.x/api/http.html#event-finish_1).
