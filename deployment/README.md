# Preparación y despliegue privado de Sail-Data

Esta entrega extiende el PR #13 e integra el predictor publicado por Joaquín en
el PR #17 (`28e6218`). Empaqueta el análisis, la aplicación y la preparación del
modelo sin cambiar los cálculos de viento, puestos, ganancias o maniobras, las
features del predictor ni sus reglas de entrenamiento/promoción.

## Predictor en la entrega integrada

`prepare` incluye únicamente las fuentes, los dos artefactos JSON versionados y
el informe inicial del predictor. Instala sus dependencias fijadas al construir
la imagen; no requiere instalar paquetes al arrancar. Los resultados privados,
cachés y ejecuciones anteriores de `experiments/predictor` quedan excluidos.

El procedimiento `frontend/scripts/reproduce.py` instala esas mismas dependencias
en el entorno virtual local y, después del análisis de maniobras, ejecuta el
pipeline del modelo como una verificación obligatoria. Un fallo termina con error
y permite reintentar con `--resume`. El informe conserva la versión del modelo,
la publicación, su hash y la cantidad de ventanas. La firma para reanudar incluye
el código, requisitos y artefactos del predictor.

La imagen `web` sirve las predicciones preparadas y el monitoreo desde el volumen
de datos de solo lectura: `/api/predictions/:raceId` y el campo `predictor` de
`/api/catalog`. En la aplicación aparecen **Estado del modelo** y **Evaluación
del tramo**, según la implementación de Joaquín. No requiere un servidor Python
de inferencia ni una API externa. El modelo publicado sigue siendo Ridge; no se
introduce otro algoritmo ni se redefine qué significa la diferencia observada.

La prueba Docker comprueba el manifiesto, la versión, la compatibilidad con la
biblioteca y las predicciones servidas. Con el paquete real exige ventanas
estimadas; la muestra sintética de un barco puede tener cobertura cero. La prueba
de navegador de reproducción usa una predicción real y verifica sus metros en
la tarjeta del replay. Estos controles comprueban integración, no precisión ni
utilidad táctica. La evaluación con campeonatos nuevos sigue pendiente.

Verificación del 23/11: el ensayo real publicó y sirvió **2.843 estimaciones en
dos regatas**; Chrome comprobó su visualización y el estado del modelo. Pasaron
385 pruebas Python del backend, 38 del adaptador, 6 del predictor y 28 de Node.
El ensayo Docker sintético sobre el commit limpio `826d4a4` también pasó y tiene
los mismos hashes de runtime. La [evidencia de integración](evidence-predictor-integration.json)
conserva versiones, imágenes, hashes, conteos y límites; no acredita los checks
remotos que se ejecutarán al publicar estos cambios.

## Evidencia local y remota

El commit `202830c21f1bd1e4d80b7ba40d23fb2bc74e4524`, limpio, pasó el circuito
completo con las dos regatas reales: 30.072 puntos, 19.484 ganancias, 747 cuadros
de viento, 1.770 detecciones de maniobras y 447 pasos. Se comprobaron persistencia,
datos de solo lectura, fallo y recuperación. Chrome comprobó catálogo, replay,
resumen por pierna, maniobras y confirmación persistente de una revisión.

También pasaron 24 pruebas Node en Linux y 10 pruebas sintéticas de navegador.
Las imágenes se exportaron y cargaron desde el archivo comprimido de 177.181.431
bytes. IDs, runtimes y hashes están en [evidence-local.json](evidence-local.json).
El entorno real probado es Linux arm64 en Docker Desktop. El workflow del commit
`5b84b43` también pasó en Linux amd64 con entradas sintéticas y exportó las imágenes;
la [evidencia remota](evidence-ci.json) conserva ejecución y artefactos. No se
presenta el empaquetado en Windows como verificado.

Entre `202830c` y `5b84b43` solo cambió la documentación. Las imágenes del ensayo
remoto están en artefactos privados de GitHub con la retención indicada por el
workflow; no se desplegó un servicio público. El siguiente bloque de trabajo
agrega [diagnóstico HTTP y respaldo de revisiones](OPERACION.md), conservando
los cálculos del análisis.

## Correcciones de la revisión del PR #15

El 23/11/2026, el commit `86b4e92` corrige la inclusión de archivos locales en
ambas imágenes y la pérdida del informe de maniobras después del arranque.
Pasaron 24 pruebas Node y el ensayo Docker con entradas reales de dos regatas
y sintéticas. La [evidencia de las regresiones](evidence-pr15-fixes.json) registra
el fallo previo, hashes, versiones y límites. El ensayo real usa los mismos bytes
de código que el sintético sobre el commit limpio. CI remoto de esta corrección
queda pendiente de su publicación; el ensayo anterior no acredita estos cambios.

## Qué se entrega

Las dos imágenes copian archivos fuente explícitos. El contexto excluye datos
locales, dependencias, cachés y builds anteriores; `prepare` genera su propio
`dist` como usuario sin privilegios. El ensayo construye desde una copia de los
archivos versionados actuales y agrega archivos simulados en `.local`, `dist`,
`node_modules`, reportes y `.env` para verificar que no entren en las imágenes.
No crea ni borra esos archivos en las carpetas reales del desarrollador.

La salud también comprueba que el `report.json` de la generación sea legible,
corresponda a esa generación y contenga los hashes de maniobras requeridos. Si
desaparece después del arranque, `ready` devuelve 503 y `live` continúa en 200;
restaurarlo recupera la disponibilidad. El ensayo reproduce esa pérdida con el
servidor encendido y comprueba también la API de maniobras. La comprobación
periódica no vuelve a calcular hashes de todas las sesiones ni certifica calidad
náutica.

- Imagen `prepare`: Python 3.12 y Node, para ejecutar el pipeline existente desde
  un ZIP con checksum y publicar el predictor. Sin instalación de dependencias
  en cada ejecución.
- Imagen `web`: Node y frontend construido, sin datos ni Python. Verifica hashes
  y contratos antes de servir; publica el catálogo, los análisis y las revisiones.
- `compose.yaml`: arranque/paro, límites de recursos, datos de solo lectura y
  revisiones persistentes separadas, chequeo de salud y logs con rotación.
- Workflow `container.yml`: construye, despliega temporalmente en un runner Linux,
  prueba recuperación y guarda evidencia. En push/manual también exporta las
  imágenes verificadas como artefacto con SHA-256; no exige un registry ni secretos.

Los runtimes base están fijados por digest. El ID de la imagen producida y el
commit identifican el artefacto que se despliega: reconstruir un Dockerfile no
promete el mismo ID, porque el repositorio de paquetes del sistema puede cambiar.
Se promueve la imagen probada, sin reconstruirla en el servidor.

## Prueba automática, sin cuenta cloud

Requisitos: Git, Python 3.12+ y Docker con Compose v2 (`up --wait`). Ejecutar desde
la raíz de este checkout. La salida debe ser nueva; no se reutiliza una biblioteca
del usuario. Puede usar unos cientos de MB para las imágenes.

```bash
python3 deployment/smoke.py --output tmp/deployment-check
```

Por defecto usa una regata sintética creada por los fixtures existentes. Para
recalcular y probar las dos regatas completas del paquete de Joaco:

```bash
python3 deployment/smoke.py --output tmp/deployment-real \
  --bundle /ruta/absoluta/sail-data-poc-v1.zip
```

El checksum esperado está en `frontend/config/reproduction-bundle.json`. Para
otro paquete verificado, agregar `--sha256 HASH`. La prueba no descarga datos.
Windows: usar `py -3.12` en lugar de `python3`, o ejecutar desde WSL con Docker.
La evidencia de plataformas realmente probadas se registra por separado.

La prueba construye ambas imágenes, prepara datos, levanta un puerto local libre,
verifica catálogo/sesiones/maniobras, guarda una revisión de prueba, reemplaza el
contenedor, fuerza un fallo de datos y restaura la combinación anterior. Se detiene
y elimina únicamente su proyecto Compose al terminar. Conserva imágenes, entradas,
salidas, `deployment-report.json` y `commands.log` en la carpeta indicada. La revisión
de prueba se guarda allí, nunca en una biblioteca previa.

Un checkout con cambios lleva sufijo `-dirty` y conserva hashes de los archivos.
La evidencia final de entrega debe corresponder al commit limpio y a las imágenes
exactas que se usen. El reporte incluye runtimes, IDs, hash del ZIP, preparación,
salud y verificaciones realizadas; no demuestra exactitud náutica ni calidad de ML.

## Mantener la aplicación encendida localmente

Usar los nombres exactos de `imageTags` del informe. Crear una carpeta para las
revisiones de uso real, independiente de las revisiones de prueba:

```bash
mkdir -p tmp/reviews-demo
export SAIL_WEB_IMAGE=sail-data-web:COMMIT
export SAIL_DATA_DIR="$PWD/tmp/deployment-real/runtime/prepared"
export SAIL_REVIEWS_DIR="$PWD/tmp/reviews-demo"
export SAIL_UID="$(id -u)"
export SAIL_GID="$(id -g)"
export SAIL_PORT=5173
docker compose -p sail-data up -d --wait --wait-timeout 90
docker compose -p sail-data logs --tail 100
```

Abrir `http://127.0.0.1:5173`. Para detenerlo:

```bash
docker compose -p sail-data down
```

Conservar esas variables en la misma terminal o en un archivo privado externo al
repositorio usado con `docker compose --env-file /ruta/release.env ...`. Las rutas
son absolutas y deben existir; no se crean directorios silenciosamente. En Windows
sin WSL, definir las variables con PowerShell y omitir `id`; los UID por defecto
son 1000. No se requiere un servidor Python permanente.

## Una máquina cloud Linux, con acceso privado

El mismo Compose corre en una VM con Docker/Compose y disco persistente. El
proveedor queda abierto; no se crea infraestructura ni se contrata una cuenta.
La primera demostración cloud automatizada es el runner Linux del workflow.

1. Descargar el artefacto de imágenes del commit aprobado y verificar `SHA256SUMS`.
   En la VM: `docker load -i images.tar.gz`. Usar la etiqueta/ID del `release.json`.
   Para otra arquitectura, construir/probar esa arquitectura y conservar su ID;
   la imagen de CI es Linux amd64 y la prueba local de una Mac ARM no la sustituye.
2. Copiar el ZIP autorizado y su checksum por un canal privado. Crear un directorio
   de salida nuevo y ejecutar la imagen de preparación con el UID del operador:

   ```bash
   mkdir -p "$PWD/releases/COMMIT"
   docker run --rm --user "$(id -u):$(id -g)" \
     --mount "type=bind,source=$PWD/inputs,target=/input,readonly" \
     --mount "type=bind,source=$PWD/releases/COMMIT,target=/data" \
     sail-data-prepare:COMMIT --bundle /input/sail-data-poc-v1.zip \
     --output /data/prepared
   ```

3. Crear el directorio persistente de revisiones. Guardar imagen, ruta de datos,
   ruta de revisiones, UID/GID y puerto en `release.env`. Ejecutar el Compose del
   mismo commit con `up -d --wait --wait-timeout 90`; guardar informe/logs.
4. Mantener el puerto enlazado a `127.0.0.1`. Acceder por el SSH autenticado de la VM:

   ```bash
   ssh -N -L 5173:127.0.0.1:5173 usuario@servidor
   ```

   Abrir `http://127.0.0.1:5173` localmente. El túnel conserva el origen permitido
   de las revisiones. No abrir 5173/8080 a Internet: no existe autenticación de
   aplicación; los nombres de revisores siguen siendo etiquetas. Un servicio
   público/multiusuario requiere una decisión e implementación adicionales.

## Actualización, reversión y fallos

Guardar cada pareja **imagen + datos preparados** con su commit, ID y checksum;
no sobrescribirla. Las revisiones comparten un directorio persistente que debe
respaldarse antes de una actualización. No se cambió su contrato en esta entrega.

Para actualizar, preparar la nueva pareja, conservar `release-anterior.env`,
seleccionar la nueva y ejecutar:

```bash
docker compose -p sail-data --env-file /ruta/release-nueva.env up -d --wait --wait-timeout 90
```

Si falla, consultar logs y volver a la pareja anterior:

```bash
docker compose -p sail-data --env-file /ruta/release-nueva.env logs --tail 100
docker compose -p sail-data --env-file /ruta/release-anterior.env up -d --wait --wait-timeout 90
```

Las variables exportadas prevalecen sobre `--env-file`: usar una terminal sin esas
variables al alternar archivos. La prueba automática ejercita un despliegue con
datos inválidos y esta restauración, conservando revisiones. No es despliegue sin
interrupciones ni una migración automática entre futuros esquemas incompatibles.

- `/health/live`: el proceso HTTP responde, con versión y tiempo activo.
- `/health/ready`: catálogo/UI y archivos de las regatas disponibles presentes;
  503 si faltan o el catálogo no es válido. Cero regatas disponibles es un catálogo
  válido que debe mostrar sus motivos. `predictorStatusUrl` remite a `/api/catalog`
  para consultar versión, cobertura, fallos y estado del modelo. La salud del
  replay no certifica precisión del predictor.
- Al iniciar se verifican contratos y hashes de todas las sesiones y maniobras.
  El chequeo periódico comprueba disponibilidad; no vuelve a hashear todo ni
  valida la calidad del viento. Docker marca un proceso no saludable, pero no
  lo reinicia solo por esa marca: el operador consulta logs y restaura los datos.
- Los datos preparados se montan en solo lectura; restaurarlos o regenerarlos
  requiere una nueva salida. Las revisiones viven en su directorio separado.
- Para apagar, usar `down` con el archivo de entorno activo; los bind mounts se
  conservan. Respaldar y restaurar revisiones con el servicio detenido para evitar
  una copia inconsistente.

Referencias de implementación: [Docker: imágenes fijadas y CI](https://docs.docker.com/build/building/best-practices/),
[Compose: salud y arranque](https://docs.docker.com/compose/how-tos/startup-order/) y
[GitHub: artefactos de workflows](https://docs.github.com/en/actions/concepts/workflows-and-actions/workflow-artifacts).
