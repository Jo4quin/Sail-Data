# F006 — Diagnóstico HTTP y respaldo verificable de revisiones

Fecha: 21/11/2026. Estado: implementado en `feat/observabilidad-entrega3` sobre #15;
verificado localmente con dos regatas reales; pendiente de integración.
Complementa F005, sin cambiar los cálculos náuticos.

## Contexto y alternativas

La salud y el verificador inicial permiten detectar archivos ausentes o inválidos,
pero no vincular una respuesta fallida con su versión, duración y contexto. Las
revisiones persisten al reemplazar el contenedor, pero también necesitan respaldo
y restauración comprobables.

Se consideraron logs de texto libre, un stack externo de métricas/trazas y
registros JSON con contadores en el propio servidor. Se elige la tercera opción
para un único proceso privado: no requiere nuevos servicios ni credenciales,
conserva la lectura por herramientas y limita el costo operativo. Un despliegue
multiusuario o con varias réplicas requerirá revisar esta decisión.

## Decisión

Cada solicitud lleva un ID generado en el servidor y registra código de versión,
ruta agrupada, método, resultado, duración y generación cuando está disponible.
Las rutas no incluyen IDs o query strings y las métricas tienen cardinalidad
acotada. No se registran notas, nombres, cuerpos, autorizaciones ni IPs.

`/health/metrics` informa contadores desde el arranque, tiempos por ruta y memoria
actual Node. Los errores de servidor no se convierten en 404 genéricos; se conserva
404 para ausencia de archivos, 400 para URLs inválidas y 500 para errores internos.
Las respuestas de las API de dominio conservan su contrato y sus códigos.

Se mantiene el modelo como `not_integrated`; no se inventa disponibilidad ni
monitoreo de ML. Los contadores no son tasas, percentiles ni garantía de calidad.
Logs y métricas de esta versión se consumen por el mismo acceso privado de F005.

El respaldo offline de revisiones usa ZIP, manifiesto y SHA-256. La restauración
verifica todos los archivos y exige un directorio nuevo. Se prueba copia UTF-8,
rechazo de corrupción y rutas inesperadas, y lectura por la API tras restaurar.
El operador detiene el servicio para respaldar; no se ofrece snapshot transaccional
de ediciones concurrentes, migración de esquema ni almacenamiento compartido.

## Verificación y límites

Las pruebas cubren correlación y errores sin datos sensibles, aborto contado una
vez, cardinalidad acotada, y recuperación de revisiones. El ensayo Docker incorpora
los registros/métricas de un catálogo dañado, su recuperación y la restauración
de un respaldo en un directorio nuevo. El procedimiento está en
[operación](../../../deployment/OPERACION.md).
La [evidencia del ensayo](../../../deployment/evidence-operations.json) identifica
el commit limpio, las métricas observadas y la conservación de los hashes de análisis.
La versión `89fb3eb` pasó [CI](https://github.com/Jo4quin/Sail-Data/actions/runs/44962395526)
y el [ensayo de contenedor Linux](https://github.com/Jo4quin/Sail-Data/actions/runs/44962395537).
Esto registra esa versión exacta, no una ejecución del modelo nuevo o del producto final.

El [punto 3](../../../docs/entrega3/no-funcionales.md) registra por separado la
medición de las 99 regatas y la auditoría del viento. Siguen pendientes validar
su confianza/calidad y el monitoreo del modelo definitivo. Esta decisión cubre
diagnóstico y operación del servicio; no los declara completos por agregar un endpoint.
