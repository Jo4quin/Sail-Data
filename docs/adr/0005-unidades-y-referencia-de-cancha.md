# ADR 0005: separar unidades físicas de coordenadas relativas a la cancha

Fecha: 2026-10-28. Estado: adoptado para unidades; geometría completada en ADR 0006.

## Contexto

Queremos comparar regatas de distinta longitud, ubicación y orientación sin
perder los valores físicos que un entrenador puede interpretar. La fuente usa
km/h, grados WGS84, rumbo con signo y Unix ms. Ya existen features temporales,
de piernas y de desplazamiento GPS. Normalizar no garantiza que sean correctas.

## Alternativas

1. Reemplazar originales por valores convertidos: ocupa menos columnas, pero
   dificulta auditar la fuente y distinguir limpieza de conversión.
2. Escalar todas las columnas por mínimo/máximo de cada regata: elimina unidades,
   pero extremos y errores determinan la escala; latitud/longitud escaladas no
   definen el eje de navegación y el rango completo puede usar datos futuros.
3. Conservar originales, agregar unidades explícitas y definir por separado
   features geométricas respecto de cada pierna: exige más columnas, pero deja
   claras la procedencia y la interpretación.

## Decisión

Adoptar la tercera opción. Una función pura de normalización se integra al final
del procesamiento, después de la reconstrucción. Convierte velocidad tratada y
GPS por separado; conserva nulos y calidad. UTC procede del timestamp entero y
el rumbo reportado se expresa módulo 360. No agrega umbrales de limpieza.

Los hashes, parámetros y conteos se incorporan al informe existente. Se versiona
el esquema como `silver-partial-3-units`. No se añade una dependencia ni un CLI
separado. Los tests se ejecutan con el pytest y Ruff ya usados por CI.

La normalización por longitud y orientación de pierna se separó en un bloque
posterior, ahora implementado y registrado en
[ADR 0006](0006-geometria-temporal-de-piernas.md).
El entrenador aprobó usar el punto medio de líneas y puertas como referencia
del eje de la pierna, conservando los extremos para medir distancia a la línea.
La propuesta y preguntas de dominio están en [normalization.md](../normalization.md).
Escaladores para ML y elección de referencia de velocidad no forman parte de
esta decisión; las velocidades físicas siguen disponibles para interpretarlas.
