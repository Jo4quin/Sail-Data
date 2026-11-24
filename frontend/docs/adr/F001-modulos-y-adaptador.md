# F001 — Separar procesamiento y visualización mediante un adaptador

Fecha: 29/10/2026. Estado: adoptado para la integración local de la POC.

## Contexto

El PRD elige monolito modular. El procesamiento y la visualización evolucionan
por separado; el esquema silver y las vistas utilizan representaciones distintas
de unidades y tiempo.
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

`analytics.py` implementa indicadores descriptivos experimentales. Su
consolidación en el módulo analítico definitivo debe conservar o versionar el
contrato. La ejecución mediante snapshot fijo permite reproducir la integración
actual; el pipeline requerido debe incorporarse al código de entrega.

## Consecuencias

Menos acoplamiento con la base de datos y pruebas por frontera. El sistema actual
tiene dos procesos locales más el navegador; no se afirma un único ejecutable.
Hay trabajo de versionado del contrato y convergencia del análisis provisional.
Un cambio de unidad/definición exige adaptación y revisión de etiquetas/tests.
Revisar esta decisión si aparecen múltiples clientes o procesamiento por demanda.

## Evolución verificada al 23/11/2026

La separación se mantiene. El flujo vigente usa `backend_replay.py` y
`analyze_library.py` para consumir `sail_data` y publicar el catálogo; la analítica
de `analytics.py` pertenece a la conexión legacy, no a los puestos/ganancias
actuales. Resumen y maniobras del #10 conservan la misma frontera. El
[índice de E3](../../../docs/entrega3/decisiones.md) enlaza implementación y pruebas.
El modelo definitivo de Joaquín aún requiere publicación/integración; no se
reescribe este diseño suponiendo su modalidad de serving.
