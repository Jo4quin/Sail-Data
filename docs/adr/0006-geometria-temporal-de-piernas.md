# ADR 0006: geometría temporal y normalización por pierna

Fecha: 2026-10-28. Estado: adoptado; antigüedad máxima de boyas experimental.
Completa la parte geométrica pendiente en ADR 0005.
La interpretación de identidades crudas se corrige posteriormente en
[ADR 0007](0007-identidades-de-controles-y-estimacion-por-pasos.md); los aparentes
conflictos y ausencias originales no eran todos errores de coordenadas.

## Problema

Comparar coordenadas absolutas mezcla ubicación, orientación y tamaño de cancha.
El entrenador aprobó usar el punto medio de líneas/puertas como referencia del eje
de cada pierna, conservando extremos para medir la distancia al control.
La fuente contiene boyas móviles, elementos compartidos entre controles,
referencias ausentes y claves elemento/tiempo con coordenadas conflictivas.

## Alternativas

- Una cancha fija por regata (primera posición o promedio de boyas) es sencilla,
  pero puede mezclar traslados o ajustes durante la regata; el promedio global usa
  posiciones posteriores y puede ocultar conflictos.
- Interpolar siempre entre mediciones de boyas permite posiciones continuas,
  pero incorpora futuro y exige decidir cómo reconstruir sus huecos y saltos.
- Usar la última posición anterior, con antigüedad acotada y flags, respeta la
  evidencia temporal disponible sin reconstruir la geometría ausente.

Adoptamos la tercera opción. Mediana de muestreo 3 s y P99 5 s sustentan un límite
inicial de 10 s configurable, independiente de la regla de interpolación del barco.
Una medición conflictiva no se sustituye silenciosamente por otra anterior.

## Decisiones estructurales

- Un índice por regata y elemento, construido una vez y compartido entre barcos,
  evita joins por `control_id` ambiguos. Las secuencias identifican visitas repetidas.
- Se procesan ambas tablas en bloques por regata siguiendo `races.csv`. Frente
  a cargar todos los controles en memoria o introducir una base de datos temporal,
  esto mantiene el procesamiento acotado y sin dependencias nuevas. El orden es
  un contrato explícito validado; un bloque ausente no toma datos de otra regata.
- Un plano local esférico reutiliza distancia/rumbo existentes. Frente a sumar
  una librería geodésica, permite una primera implementación comprobable, con la
  aproximación documentada. No se aplican fórmulas euclidianas directamente a
  grados de latitud/longitud.
- Se conservan metros y proporciones. Avance y separación lateral se dividen por
  longitud del eje entre centros; no se recortan. La distancia al centro y la
  distancia mínima al segmento finito son columnas distintas.
- El reporte incluye los controles como nueva fuente con hash, parámetros,
  motivos de indisponibilidad y referencias. Las funciones no alteran bronze ni
  eliminan observaciones por ausencia de geometría.

## Límites

La calidad de pasos y boyas condiciona los resultados. Resolver identificadores
inconsistentes o limpiar GPS de boyas requiere evidencia adicional. No se infiere
viento, VMG, maniobras, ranking ni ganancias. La asignación temporal de piernas
sigue siendo retrospectiva. Ver [reglas y resultados](../course_geometry.md).
