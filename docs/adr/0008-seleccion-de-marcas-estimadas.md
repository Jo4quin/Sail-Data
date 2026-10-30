# ADR 0008: aplicar referencias estimadas a marcas puntuales

Fecha: 2026-10-29. Estado: adoptado como política experimental configurable.
Completa la integración pendiente de ADR 0007, autorizada por el usuario.

## Contexto

Resolver identidades recuperó gran parte de la geometría, pero algunos trackers
se alejan de la zona en que se concentran los pasos de la flota. Ya hay referencias
por control y visita con soporte, dispersión y comprobación sobre barcos reservados.
Se necesita que esas referencias mejoren las features sin perder la evidencia original.

## Alternativas

1. Sustituir todas las posiciones por medianas de pasos simplifica la geometría,
   pero cambia controles consistentes y no recupera extremos de líneas/puertas.
2. Mantener las estimaciones solo en informes permite revisión manual, pero deja
   sin corregir las features que motivaron el análisis.
3. Aplicar una selección condicionada a soporte, dispersión, estabilidad temporal
   y discrepancia permite integrar estimaciones conservando el reporte original.

Se adopta la tercera opción para marcas de un elemento. Las puertas y líneas
conservan sus extremos. No se interpreta su nube de pasos como punto medio físico.

## Decisión

Una función `qualify_control_references` separa estimación y aceptación. Exige
cinco barcos, ambos P90 <=20 m y separación entre centros de mitades temporales
<=20 m. Estos límites son experimentales y configurables, respaldados por la
distribución medida en el histórico; no son límites físicos universales.

La selección por fila se integra en `add_course_features`, después de consultar
el control reportado: usar la referencia elegible si falta una posición utilizable
o si la discrepancia excede `max(límite, 3 × mayor P90)`. Conservar reportes dentro
de ese margen. Los motivos, coordenadas y referencias reportadas quedan separados
de los utilizados.

El pipeline prepara toda la flota antes de estimar; evita estimaciones por barco
aislado. Los errores de pasos deshabilitan a esa participación como soporte.
Las referencias se guardan una vez por regata y cada fila las enlaza por un ID
que incluye regata, recorrido y secuencia. Se versiona como
`silver-partial-6-estimated-marks` y se incluyen parámetros y hashes.

## Consecuencias y límites

Se recalculan las features de cancha, conservando telemetría y exclusiones previas.
Puede cambiar la fuente geométrica entre filas; no se suaviza ni se infiere por
ello una maniobra o ganancia. La estimación usa información de toda la visita y
sigue siendo retrospectiva. No hay garantía de precisión independiente ni se
entrenan modelos. Reconstruir extremos y tratar cambios minoritarios de cancha
requiere otro bloque. Ver [reglas, uso y resultados](../estimated_marks.md).
