# F001 — Separar procesamiento y visualización mediante un adaptador

Fecha: 29/10/2026. Estado: adoptado en la integración provisional; pendiente de
ratificación conjunta como arquitectura de entrega.

## Contexto

El PRD elige monolito modular. Joaco trabaja en datos y Julia en frontend. El
esquema silver evoluciona y las vistas requieren metros/nudos/tiempo de replay.
El procesamiento no debe ejecutarse al mover el reloj del navegador.

## Alternativas

1. Leer CSV bruto y calcular todo en navegador: menos pasos al principio, pero
   duplica reglas, mezcla calidad con UI y carga mucho volumen en el cliente.
2. Una API independiente para cada módulo: aislamiento de despliegue, pero agrega
   comunicación, contratos remotos y operación sin necesidad para dos usuarios/POC.
3. Módulos en un repo, batch separado y un adaptador que publica una sesión:
   permite evolucionar almacenamiento e interfaz de forma independiente y probar
   el mapeo; requiere mantener compatibilidad explícita y regenerar artefactos.

## Decisión

Usar la alternativa 3. El pipeline conserva su responsabilidad sobre calidad y
procesamiento. El adaptador convierte esquema/unidades y selecciona muestras.
El cliente valida el contrato y representa los resultados. El proceso Node sirve
archivos y la sesión, sin implementar una segunda base de datos.

`analytics.py` existe como experimento provisional para pantallas, no como dueño
definitivo de las reglas de negocio. Joaco y Julia deben revisar su sustitución
por resultados del módulo analítico acordado. El snapshot fijo es una transición,
no una estrategia permanente para esconder código fuera del commit entregado.

## Consecuencias

Menos acoplamiento con la base de datos y pruebas por frontera. El sistema actual
tiene dos procesos locales más el navegador; no se afirma un único ejecutable.
Hay trabajo de versionado del contrato y convergencia del análisis provisional.
Un cambio de unidad/definición exige adaptación y revisión de etiquetas/tests.
Revisar esta decisión si aparecen múltiples clientes o procesamiento por demanda.
