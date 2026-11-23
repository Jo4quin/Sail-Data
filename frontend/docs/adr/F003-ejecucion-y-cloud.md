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

La demo se ejecuta sin hosting pago. La distribución de datos requiere una
ubicación accesible al equipo evaluador y una prueba en otra computadora.
La implementación actual no cumple por sí sola readiness cloud. Se deben
parametrizar rutas/host, empaquetar, automatizar despliegue y prueba de salud,
implementar controles de acceso antes de exposición y verificar recuperación.
Proveedor cloud y motor de almacenamiento quedan abiertos; no se declaran
contenedores, despliegues ni monitoreo que no fueron construidos.

## Evolución verificada al 23/11/2026

F004 implementó la reproducción desde entradas verificadas; #14 incluyó la muestra
en el repositorio privado. F005 y F006 concretaron el empaquetado, acceso privado,
salud, persistencia, respaldo y reversión. La [evidencia local y de CI](../../../deployment/README.md)
registra esas pruebas. Las limitaciones anteriores describen la POC original;
la preparación de E3 ya tiene ese bloque operativo implementado.

Se conserva el arranque local y no se habilita un servicio público multiusuario.
Falta integrar el modelo y repetir el circuito completo sobre la versión de entrega;
los ensayos de infraestructura no acreditan ese cierre ni la calidad analítica.
