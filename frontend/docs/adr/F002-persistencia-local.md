# F002 — Persistir silver y publicar una sesión JSON

Fecha: 29/10/2026. Estado: adoptado para la POC local; compatible con una base
interna futura que mantenga el contrato. El motor definitivo del almacenamiento interno permanece abierto.

## Contexto

El pipeline ya produce archivos versionados por ejecución. El frontend trabaja
con dos regatas, lectura secuencial y un replay. La consigna exige persistencia
y modelo documentado, no un motor particular.

## Alternativas

1. CSV/GZ más JSON de visualización: aprovecha salidas existentes, permite hashes
   e inspección sin servicios, pero no tiene consultas indexadas ni concurrencia.
2. SQLite: índices/transacciones y un archivo portable, a costa de migración,
   mapeo y consultas nuevas. Útil si el catálogo y consultas superan la sesión.
3. PostgreSQL y API: concurrencia y consultas robustas, con configuración,
   credenciales, esquema y despliegue que no necesita el caso local actual.

## Decisión

Para esta integración, conservar archivos originales externos, silver persistida
y `session.json` derivada con `connection.json`. El navegador recibe una vista de
datos, sin acceso al almacenamiento fuente.

## Consecuencias

Arranque simple, procedencia verificable y artefactos regenerables. Hay que
distribuir el dataset por separado y registrar su versión. La sesión completa
crece en memoria y se limita a 32 MiB/300.000 puntos. No hay transacción atómica
entre sesión y manifiesto; comprobar hashes tras una interrupción y regenerar.
Un motor nuevo puede incorporarse detrás del adaptador si las necesidades de
consulta y concurrencia lo justifican; revisar antes de escalar catálogo o introducir escrituras concurrentes.

## Evolución verificada al 23/11/2026

El flujo de catálogo del #9 amplió la sesión única a generaciones de archivos:
`library/<generation>/` conserva sesiones/evidencia y `catalog.json` se reemplaza
al completar una publicación. Las cachés enlazadas se reescriben mediante temporal
y reemplazo para preservar las generaciones anteriores; las escrituras JSON son
UTF-8 explícito. La limitación anterior de dos archivos legacy no describe esta
publicación nueva. Se mantiene el límite de sesión de 32 MiB.

El #10 agregó revisiones humanas fuera de las generaciones, con escritura atómica
y revisión optimista en un único proceso Node. F005 separa su volumen del de
datos y F006 agrega respaldo/restauración. No hay coordinación multirréplica ni
migración de esquemas. Véanse [catálogo](../CATALOGO_REGATAS.md),
[API de revisiones](../../scripts/review_api.mjs) y
[pruebas de interrupción](../../tests/test_library_analysis.py).

Joaquín incluyó la muestra de dos regatas en el repositorio privado (#14).
El histórico y los datos de entrenamiento permanecen separados; no se agrega
un motor de base de datos ni se cambia el formato para el modelo aún no publicado.
