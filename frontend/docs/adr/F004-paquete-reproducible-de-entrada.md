# F004 — Reproducir desde entradas verificadas, separadas del código

Fecha: 20/11/2026. Estado: adoptado para la reproducción local de E2.

## Contexto

Un clon no incluye el dataset ni las salidas de procesamiento. La guía anterior
dependía de rutas y snapshots de la POC vieja, y los scripts de extracción con
el worker externo no están versionados. Se necesita una prueba real repetible,
con un mecanismo de entrega de datos que pueda trasladarse a S3.

## Alternativas consideradas

1. Extraer nuevamente del visor en cada instalación: elimina la transferencia
   del paquete, pero cambia la muestra, depende de servicios externos y del
   decodificador y no reproduce exactamente los datos evaluados.
2. Versionar el histórico en Git: simplifica encontrarlo, pero incorpora mucho
   volumen, datos de terceros y salidas que tienen otro ciclo de distribución.
3. Entregar un ZIP de entradas con versión y checksum, separado del código:
   permite recalcular desde cero, comprobar integridad y usar el mismo archivo
   localmente o desde S3. Requiere que el equipo entregue también el paquete.
4. Exigir cuenta y SDK de AWS desde E2: ofrece acceso remoto autenticado, pero
   introduce una dependencia operativa innecesaria para ejecutar una copia local.

## Decisión

Usar 3. La muestra inicial contiene Melilla Race 6 y Junior R9 de Irlanda,
completas, sin cortar intervalos ni barcos. El formato admite el histórico activo.
Conservar el hash del manifiesto padre y de sus archivos, generar hashes de las
tablas del subconjunto y fijar el SHA-256 del ZIP POC en configuración versionada.
Las referencias de fila pertenecen al subconjunto, no a su dataset padre.

Un único comando usa su intérprete Python, instala dependencias, prepara GPS y
piernas, análisis de flota y maniobras, verifica y construye. Una salida existente
se protege; la reanudación exige paquete, código y runtimes iguales. Las revisiones
siguen fuera de las generaciones de telemetría. `SAIL_DATA_DIR` permite servir
una carpeta de datos independiente del código.

La prueba real usa un servidor nuevo del clon y comprueba una escritura de
revisión y su lectura después de recargar. No reutiliza un servidor abierto de
otro checkout ni da por válida una prueba omitida.

## Consecuencias y límites

### Evolución de la distribución (23/11/2026)

Joaquín publicó la muestra de dos regatas y su checksum dentro del repositorio
privado en el [PR #14](https://github.com/Jo4quin/Sail-Data/pull/14), commit `c27f606`.
Esta rama conserva ese paquete sin modificar sus bytes. La guía de arranque usa
`data/poc/sail-data-poc-v1.zip`; ya no depende de una transferencia manual de esa
muestra. Se mantienen el formato, hashes, verificación y preparación desde entradas.
El histórico y los datos de entrenamiento siguen separados; dos regatas no
reproducen el entrenamiento del piloto. Esta actualización registra la decisión
publicada por Joaquín y no cambia las reglas de procesamiento ni el punto 4.

### Límites conservados

El paquete puede almacenarse en un bucket privado de S3 y distribuirse mediante
un enlace temporal; el consumidor no necesita AWS para una copia descargada.
El SHA-256 fija identidad e integridad, no otorga derechos de redistribución.
Debe conservarse y entregarse el ZIP correspondiente al commit evaluado.

El registro de ejecución distingue código, inputs, artefactos, runtimes y prueba
de navegador. Repetir con otra salida permite contrastar los hashes de resultados.
La prueba de dos regatas no demuestra capacidad del histórico ni exactitud de
los indicadores, y un clon nuevo en la misma computadora no es una prueba en
otra computadora. F005/F006 documentan el despliegue privado, diagnóstico y respaldo
implementados después. La integración del modelo, la verificación final y una
eventual arquitectura multiusuario siguen fuera del alcance de este ADR.
