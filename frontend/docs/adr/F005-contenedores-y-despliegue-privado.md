# F005 — Imágenes separadas para preparación y servicio privado

Fecha: 21/11/2026, estado actualizado el 23/11/2026: implementado en
`feat/ciclo-vida-entrega3` sobre #13; verificado localmente en Linux arm64 y en
CI Linux amd64. Integración del producto completo pendiente.
Extiende F003 y conserva el paquete/checksum y procesamiento de F004.

## Contexto

El comando de reproducción prepara y verifica dos regatas, pero no entrega un
artefacto desplegable ni automatiza su puesta en marcha y recuperación. Los
cálculos náuticos y el modelo definitivo deben evolucionar independientemente.
No existe autenticación de aplicación; las revisiones tienen protección de
origen local y sus autores son etiquetas.

## Alternativas

1. Alojar solo el build estático: no sirve las API ni persiste revisiones.
2. Instalar Python, Node y dependencias manualmente en cada VM: reutiliza los
   scripts, pero el entorno y la operación quedan fuera del artefacto probado.
3. Dos imágenes y Compose privado: conserva el batch, separa datos y revisiones,
   permite comprobar arranque/fallos y mover el mismo artefacto a una VM.
4. Plataforma multiusuario pública con autenticación y procesamiento por demanda:
   requiere decisiones de acceso, concurrencia y operación aún no adoptadas.

## Decisión

Adoptar 3 para la preparación de E3. `prepare` ejecuta `reproduce.py` sin cambiar
sus reglas. `web` verifica contratos/hashes y sirve los resultados; no incorpora
datos, Python ni dependencias de desarrollo. Los runtimes se fijan por digest,
las imágenes por commit e ID. Los artefactos exportados se acompañan de hashes.
No se promete identidad binaria al reconstruir frente a repositorios de sistema
actualizados: se transporta el artefacto ya verificado.

Compose enlaza el puerto a loopback del host. Una VM utiliza su SSH autenticado
y un túnel local; el proveedor sigue abierto. No se expone la API sin autenticación
a Internet ni se relaja la política de origen. La imagen escucha `0.0.0.0` dentro
del contenedor para permitir ese enlace. El servidor local conserva `127.0.0.1`.

Los datos se montan en solo lectura. Las revisiones usan una ruta separada,
parametrizable; por defecto, fuera de contenedores, conservan `datos/reviews`.
Se mantiene validación, escritura atómica y control de revisiones concurrentes.
La actualización conserva imagen/datos anteriores y revisiones persistentes;
la reversión restaura la pareja anterior. No incluye migraciones de esquemas.

El workflow construye y despliega temporalmente en Linux con un fixture sintético,
prueba persistencia y recuperación, detiene su proyecto y conserva evidencia.
Las imágenes exportadas no contienen el dataset. La misma prueba admite el ZIP
real con su checksum. No se confunde éxito de infraestructura con validación
del viento, maniobras o ML.

## Consecuencias y límites

- `/health/live` informa proceso y versión; `/health/ready`, disponibilidad de
  catálogo/UI/sesiones/maniobras. Antes del arranque se verifican hashes completos.
  La comprobación periódica no detecta toda alteración de contenido.
- No hay nuevos servicios de base de datos, registry obligatorio ni cuenta cloud
  requerida para ejecutar la prueba local. Docker/Compose sí son necesarios.
- La publicación usa un único proceso Node. Las revisiones no tienen coordinación
  entre múltiples réplicas; no se configura escalado horizontal.
- Reversión y reemplazo pueden interrumpir el servicio. Deben conservarse copias
  de los datos y respaldos de revisiones; no hay recuperación automática de discos.
- El modelo y los otros PR aún no están integrados; el punto 2 completo requiere
  repetir la evidencia sobre la versión final y conservar el resultado de CI.
- No se modifican las reglas de viento, ganancias, selección de rivales, puestos,
  detección de maniobras ni la interfaz del replay.

Implementación y comandos: [guía de despliegue](../../../deployment/README.md).
Verificación: [prueba automática](../../../deployment/smoke.py), pruebas de salud
y persistencia de revisiones del frontend, y workflow `container.yml`.
La [evidencia local](../../../deployment/evidence-local.json) identifica el commit,
las imágenes, la prueba real de navegador y sus límites.
La [evidencia de CI](../../../deployment/evidence-ci.json) conserva ejecución,
commit y verificación de los artefactos remotos; no incluye el modelo definitivo.
