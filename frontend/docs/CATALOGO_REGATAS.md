# Biblioteca de campeonatos y regatas

Actualización: el [análisis del histórico](ANALISIS_HISTORICO.md) permite agregar
viento, puestos y ganancias usando la primera ceñida confirmada. Los conteos GPS
de este documento describen la preparación inicial anterior a ese paso.

La conexión prepara una biblioteca local de **99 regatas de 22 campeonatos**
(identificados por `event_id`, no por el nombre, que puede repetirse).
Se parte del histórico original de 100 regatas y se excluye solamente el UUID
`6e95ad60-5033-013e-50a7-04421a259aad`, conforme a
[la decisión del dataset](../../docs/dataset.md#versión-activa-y-exclusión-manual).
Los CSV originales y sus números de registro no se modifican.

## Qué se puede abrir

- **GPS disponible:** recorrido, velocidad derivada del GPS, rumbo, replay,
  comparación y piernas asignadas por pasos registrados. Los tipos de pierna,
  viento, puestos y ganancias no se infieren sin la referencia requerida.
- **Puestos y ganancias:** el análisis actual de Melilla Race 6, con
  [las definiciones y límites del backend](INTEGRACION_PUESTOS.md).
- **No disponible:** la tarjeta conserva la regata y explica el motivo de fallo
  o ausencia de datos. No se sustituye por una demo.

Si todas las regatas están no disponibles, se abre igualmente el catálogo con
sus motivos y filtros, sin solicitar una sesión predeterminada. La importación
de sesiones sigue disponible; analizar y comparar requieren una sesión cargada.

La pantalla inicial permite buscar por regata, campeonato, clase o fecha y
filtrar por campeonato o disponibilidad. Cada edición con diferente `event_id`
se conserva como un campeonato distinto, aunque comparta nombre.

## Preparación

Desde `frontend/`:

```sh
# Opcional: preparar primero el caso con métricas confirmadas.
npm run connect:melilla -- --dataset "/ruta/tractrac_raw_optimist_history"
# Preparar todas las regatas activas, reutilizando Melilla si corresponde.
npm run connect -- --dataset "/ruta/tractrac_raw_optimist_history"
node scripts/verify_library.mjs
npm run dev
```

Si ya están preparados los datos, basta `npm run dev`. Después de actualizar
el servidor que estaba corriendo, detenerlo con Ctrl+C, iniciarlo nuevamente
y recargar la página. El puerto predeterminado es 5173.

El generador reutiliza Melilla únicamente cuando coinciden los hashes de los
archivos fuente y de la sesión conectada, además de su identidad y versión de
análisis. Si no hay un análisis compatible, Melilla también se prepara como GPS.
Después de recalcular Melilla, volver a generar la biblioteca para incorporarla.
`verify_connection.py` verifica el análisis de Melilla; `verify_library.mjs`
verifica los archivos que sirve el catálogo.

## Datos y carga

`connect_library.py` procesa por bloques cada regata mediante `process_race`
del backend local. Para las sesiones GPS conserva una observación existente por
intervalo de 5 segundos y también cambios de pierna, segmento y discontinuidades.
No agrega interpolación para la visualización ni calcula viento con ventanas de
5 segundos. Se conservan los números `source_record` de la fuente original y las
marcas de calidad. Los datos limpios pueden contener reconstrucciones realizadas
por las reglas existentes del backend.

Cada ejecución escribe una carpeta inmutable `.local/library/<generation>/`
con una sesión por regata, catálogo y reporte. El reporte registra hashes del
código y de las ocho fuentes, conteos, incidencias y hashes de las sesiones.
Una vez completado y comprobado el proceso, se reemplaza atómicamente
`.local/catalog.json`. Una interrupción no reemplaza el catálogo anterior.
Las generaciones anteriores permanecen en disco; no se borran automáticamente.

El análisis puede enlazar sesiones de la caché para evitar duplicarlas. Cada
reescritura de caché se hace en un archivo temporal del mismo directorio y se
reemplaza atómicamente: nunca se trunca el archivo compartido con una generación
publicada. La evidencia tiene un nombre único por ejecución para conservar la
verificación de reportes anteriores. El reporte de caché se guarda al final y
solo se reutiliza si coinciden los hashes de sesión y evidencia; una caché
incompleta se recalcula. Los JSON se escriben y leen explícitamente como UTF-8,
también en Windows sin el modo UTF-8 de Python.

`GET /api/catalog` sirve los metadatos y una traza breve por tarjeta.
`GET /api/races/<id>?generation=<generation>` sirve una sola sesión, solo si
está disponible en el catálogo actual. El navegador carga inicialmente la regata
predeterminada y reemplaza esa sesión al elegir otra. No descarga el histórico
completo. Si el catálogo cambia durante una selección, se solicita recargar.
Se mantienen límites de 32 MiB y 300.000 puntos por sesión.

## Verificación de la preparación local

La ejecución sobre la fuente original conservó **9.328.148 observaciones fuente
activas** y excluyó **200.807** correspondientes al UUID acordado. Se generaron
**4.259.880 puntos para visualizar**, distribuidos en 98 sesiones GPS y una sesión
con análisis. No quedaron regatas no disponibles. El archivo más grande ocupa
32.970.273 bytes, dentro del límite de 32 MiB.

El verificador abre individualmente las 99 sesiones, comprueba sus hashes,
identidades, conteos, esquema y ausencia de puestos/ganancias en las sesiones
GPS. Las pruebas de navegador cubren filtros, estados, errores con reintento,
carga individual, replay, cambio entre campeonatos y presentación móvil.
