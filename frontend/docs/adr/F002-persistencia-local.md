# F002 — Persistir silver y publicar una sesión JSON

Fecha: 29/10/2026. Estado: adoptado para la POC local; compatible con una base
interna futura que mantenga el contrato. No fija el motor definitivo de Joaco.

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
datos, no acceso al almacenamiento fuente. No recuperar SQLite de la POC vieja
como si fuera parte de este pipeline.

## Consecuencias

Arranque simple, procedencia verificable y artefactos regenerables. Hay que
distribuir el dataset por separado y registrar su versión. La sesión completa
crece en memoria y se limita a 32 MiB/300.000 puntos. No hay transacción atómica
entre sesión y manifiesto; comprobar hashes tras una interrupción y regenerar.
Un motor nuevo puede incorporarse detrás del adaptador si Joaco demuestra su
necesidad; revisar antes de escalar catálogo o introducir escrituras concurrentes.
