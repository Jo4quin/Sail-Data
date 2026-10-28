# ADR 0001: diagnóstico inmutable por bloques de regata

Fecha: 2026-10-27. Estado: adoptado para el primer bloque de diagnóstico.

## Contexto

El histórico tiene cerca de 9,5 millones de posiciones. El manifiesto documenta
una deduplicación previa que conservó la primera fila: entraron 9.529.170 y
quedaron 9.528.955. Es una tabla decodificada y deduplicada, no un original
intacto. No podemos reconstruir ni clasificar las 215 filas eliminadas a partir
de esta tabla. Los recursos locales `config.json`, `decoded.json` y `race.mtb`
de la caché histórica se preservan sin usarlos como implementación analítica.

El usuario pidió avanzar en bloques pequeños con revisión como entrenador.
El primer bloque mide tipos, completitud, claves y continuidad en el orden
de origen. Las reglas físicas, relaciones completas, silver y features siguen
pendientes. No se incorporan decisiones ni código del repositorio viejo.

## Alternativas

1. Cargar toda la telemetría en memoria: sencillo, pero retiene millones de
   claves y strings simultáneamente y dificulta su uso en una computadora común.
2. Indexar todas las observaciones en SQLite: permite un orden arbitrario,
   a costa de escrituras temporales, índices y una etapa de preparación adicional.
3. Procesar un bloque contiguo de regata a la vez, con diccionarios por barco:
   conserva el orden original y limita las claves retenidas a una regata.
   Requiere comprobar que una regata no reaparezca más adelante.

## Decisión

Elegimos la tercera alternativa, usando biblioteca estándar, CSV/gzip y salida
JSON. Una regata que reaparece causa un error explícito sin publicar informe.
No se supone que las filas de cada barco sean contiguas. No se ordenan ni
eliminan filas antes de medir inversiones temporales y duplicados. Si aparece
una versión con regatas intercaladas, se deberá revisar esta decisión; no
ignorar el error. El subconjunto solo verifica los bloques que examina.

Se conserva SHA-256 del archivo comprimido, manifiesto, diccionario e informe
histórico. Se comprueban nuevamente al terminar, y se registra el hash del
módulo ejecutado. No hay timestamps de ejecución dentro del JSON, de modo que
la misma entrada, ruta, código y parámetros producen el mismo informe.

La igualdad de duplicados compara todos los valores textuales de las columnas
mediante SHA-256 de su representación JSON ordenada; no equipara `1` con `1.0`.
La clave temporal usa el entero en milisegundos. Una clave con cualquier variante
distinta se clasifica completa como conflictiva: A/B/B son tres filas en
conflicto, no una selección de la primera o última variante. La probabilidad
residual de colisión del digest no constituye una comparación byte a byte.

## Consecuencias

El diagnóstico no cambia bronze, no es silver y no genera etiquetas tácticas.
Las referencias usan número de registro CSV (encabezado = 1), no línea física
del archivo ni posición en el MTB. Se guardan hasta cinco ejemplos por regla
y barco; los conteos son completos, los ejemplos no son un ledger de rechazos.
Memoria proporcional al mayor bloque de regata y a los histogramas del informe.
Los histogramas son exactos, sin muestreo estadístico ni límites de velocidad.
Si una ejecución falla puede dejar una carpeta vacía; se debe elegir una nueva
salida para reintentar. No se sobrescriben informes existentes.
