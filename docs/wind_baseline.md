# Referencia de viento de Melilla después del PR 8

Fecha: 2026-11-10. Pasos 1 y 2 del piloto completados localmente.
Base: `a0a1523`, merge del PR 8 (`feat/viento-promedio-piernas`).

## Ajuste del plan

El plan del 6 de noviembre precedía a dos decisiones nuevas:

- [ADR 0016](adr/0016-viento-sin-seguimiento-de-una-bordada.md): una sola
  bordada ya no desplaza el viento. Sin bisectriz nueva se conserva el anterior;
  antes de la primera bisectriz se usa el eje provisional de esa ceñida.
- [ADR 0017](adr/0017-promedio-de-viento-para-etiquetar-piernas.md): el promedio
  circular acumulado de bisectrices (AVG) clasifica las piernas y selecciona las
  candidatas para el viento siguiente. El viento instantáneo (INS) sigue
  determinando los escalones de puestos en ceñida. AVG no es una ventana de 5 s.

Se conserva el recorrido confirmado como referencia de evaluación:
**ceñida → reach → popa → ceñida → popa → reach**. No se fuerza esa secuencia
en el estimador de la corrida base: hacerlo cambiaría el comportamiento que se
quiere medir y no reproduciría la selección dinámica aprobada en el PR 8.
Si después se necesita aislar el efecto de esa selección, una corrida con tipos
fijos deberá identificarse como experimento separado.

## Caso y datos

- Race 6, VI Trofeo Club Marítimo Melilla, 16/08/2026.
- Regata: `d336b280-786c-013f-5e61-04421a259aad`.
- Recorrido: `d32f0740-786c-013f-5e59-04421a259aad`.
- Flota: 68 Optimist seleccionados mediante el identificador de clase.
- Largada: 14:19:15 UTC. Ceñida inicial confirmada: pierna 0.

Se encontró la extracción original de **100 regatas** en la carpeta local de
descargas usada por el frontend. Se leyó únicamente el bloque de Melilla; no se
usó la regata excluida Memorial ni se cambió la selección activa de 99 regatas.
El informe conserva el manifiesto de esa extracción, hashes de archivos y
números de registro originales. No se deben mezclar esos números con los de
la extracción filtrada de 99 regatas.

Se regeneró la preparación desde 63.403 observaciones originales con el código
actual, incluida la referencia de largada fija. Se conservaron 49.260 filas;
14.143 quedaron excluidas por la ventana de prelargada. No se reutilizó la
silver antigua del frontend, que carecía de esa corrección.

El segundo ensayo sincronizó esas mismas observaciones: 49.260 posiciones
observadas, 67.686 interpoladas y 64.727 filas sin posición. No se reconstruyen
pasos por boya ni huecos mayores a 10 s. Ambos ensayos arrancan sin estado
previo y reproducen el tiempo desde el inicio.

## Resultados medidos

| Métrica | Tiempos originales | Grilla de 1 s |
| --- | ---: | ---: |
| Filas de entrada | 49.260 | 181.673 |
| Instantes procesados | 2.725 | 2.725 |
| Instantes con bisectriz nueva | 1.099 | 1.295 |
| Soporte mediano en bisectrices, barcos | 15 | 47 |
| Instantes con eje provisional | 27 | 36 |
| Instantes con viento conservado | 1.570 | 1.365 |
| Instantes sin referencia de viento | 29 | 29 |
| Posiciones clasificadas | 34.191 | 101.877 |
| Posiciones con tipo incorrecto | 0 | 0 |
| Cambios de tipo dentro de una pierna | 0 | 0 |
| P95 del cambio absoluto de INS entre instantes | 8,72° | 3,25° |
| Máximo cambio absoluto de INS entre instantes | 32,35° | 27,52° |

Los cambios angulares se calculan por el arco corto, incluyendo cambios de
fuente y ceros por viento conservado. No son una medida de error contra viento
instrumental ni una comparación controlada de ventanas: la interpolación cambia
la cobertura, los rumbos derivados y las muestras que entran al promedio.

La mayor antigüedad del viento es 968 s en ambos ensayos, al final del registro.
Ese valor incluye períodos sin ceñidas utilizables y datos posteriores a los
pasos finales; no significa 968 s de error durante una ceñida. El informe guarda
los episodios completos con fechas y antigüedad.

Dos momentos de la grilla para revisar con Joaquín, medidos desde la largada:

| Instante | INS | AVG | Apoyo nuevo |
| --- | ---: | ---: | ---: |
| +15:12 | 67,28° | 50,88° | 11 barcos |
| +27:00 | 32,74° | 51,57° | 2 barcos |

Eran momentos asociados a errores de etiquetas en versiones anteriores. Con
AVG las etiquetas coinciden con el recorrido revisado; sigue pendiente validar
si los cambios de INS reflejan viento, maniobras o composición del soporte.

## Reproducción y archivos

Desde la raíz, con el entorno de desarrollo y una copia del dataset:

```sh
python -m sail_data.wind_baseline /ruta/al/dataset /ruta/nueva/al/diagnostico
```

La herramienta usa los módulos vigentes de preparación, sincronización y
ranking. No modifica sus reglas. Rechaza salidas existentes o dentro del dataset.
Lee el bloque contiguo seleccionado; no valida el resto del histórico.

Salida local de esta ejecución, excluida de Git:
`output/diagnostics/wind-baseline-melilla-pr8/`.

- `report.json`: identidad de caso/flota, manifiesto, hashes de datos/código,
  preparación, sincronización, conteos, mayores cambios y episodios conservados.
- `original-timeline.json.gz`: viento INS/AVG, fuente, soporte, miembros de
  bordadas y clasificaciones por instante original.
- `synchronized-timeline.json.gz`: la misma evidencia en la grilla de un segundo.

Los tipos revisados solo puntúan los resultados. Los timestamps y referencias
del informe distinguen evidencia nueva de un valor conservado; los miembros de
una estimación retenida siguen siendo su evidencia histórica.

Verificación local: 367 tests pasaron; Ruff check y format check pasaron. El
intérprete disponible fue Python 3.11.2 y queda registrado en el informe; el
README del proyecto recomienda Python 3.12 o posterior. La comprobación local
no sustituye esa ejecución de CI.

## Próximo paso

Probar, por separado, una actualización cada 5 s con los rumbos originales de
la ventana precedente. Primero un promedio circular por barco, después las
reglas de bordadas vigentes: bisectriz o conservación, sin reintroducir el
seguimiento de una sola bordada. Conservar AVG para las etiquetas y el método
de distancia al control en popa.

Comparar soporte, saltos, duración de valores conservados y respuesta a cambios
sostenidos sobre tiempos comunes. Revisar ventanas que incluyan viradas o pasos
por boya antes de interpretar una curva más suave como una mejora física.
Este bloque no implementa todavía esas ventanas, no estima viento en popa y
no extiende la ejecución a las otras regatas.
