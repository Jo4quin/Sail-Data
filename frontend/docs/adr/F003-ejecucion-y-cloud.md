# F003 — Ejecución local reproducible antes de despliegue compartido

Fecha: 29/10/2026. Estado: ejecución local adoptada; ruta a cloud propuesta y
pendiente de implementación/verificación en E3.

## Contexto

E2 exige arranque local simple y CI operativo. El caso completo exige automatizar
despliegue y tener readiness cloud; E3 debe demostrarlo. Los datos no están en Git
y no se ha confirmado una forma de redistribución pública.

## Alternativas

1. Subir solo `dist/` a hosting estático: simple, pero no incluye la sesión ni
   implementa `/api/session`; no resuelve la conexión de datos.
2. Servidor local de lectura más CLI batch: portable para desarrollar y corregir,
   pero requiere preparar datos y no ofrece acceso multiusuario/cloud.
3. Servicio alojado con procesamiento/API y almacenamiento: permite compartir,
   pero requiere permisos sobre datos, controles de acceso y operación adicional.

## Decisión

Adoptar 2 para la POC y diseñar una evolución empaquetada a 3. El servidor escucha
en `127.0.0.1`, no requiere secretos ni publica datos. El build excluye `.local/`.
Preparar pruebas automatizadas que funcionen con fixtures en CI y ejecutar la
prueba real con datos autorizados como evidencia separada.

## Consecuencias

La demo no depende de hosting ni costos. La ruta personal de Julia no puede ser
el mecanismo de distribución de entrega: hace falta un ensayo en otra copia.
La implementación actual no cumple por sí sola readiness cloud. Se deben
parametrizar rutas/host, empaquetar, automatizar despliegue y prueba de salud,
implementar controles de acceso antes de exposición y verificar recuperación.
Proveedor cloud y motor de almacenamiento quedan abiertos; no se declaran
contenedores, despliegues ni monitoreo que no fueron construidos.
