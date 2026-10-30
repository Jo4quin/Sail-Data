# ADR 0002: reconstrucción temporal acotada y comparación por pierna

Estado: adoptado para el bloque inicial; delta del detector experimental.

## Contexto

El entrenador autorizó reconstruir velocidades sospechosas y faltantes,
conservando proporcionalidad frente a las condiciones de la flota. Precisó
que se deben comparar barcos en la misma pierna. Acordó hasta 5 segundos,
extensibles hasta 10, y excluir participaciones con huecos mayores a 20 horas.

## Alternativas y decisión

- Eliminar toda posición sospechosa simplifica el análisis pero pierde datos
  que aún pueden servir para otras variables. Elegimos conservar el original
  y generar una velocidad tratada, su calidad y los apoyos de reconstrucción.
- Promediar vecinos por índice ignora el espaciado irregular. Elegimos
  interpolación lineal por tiempo; en el punto medio coincide con el promedio.
  No encadenamos estimaciones ni rellenamos huecos de más de 10 segundos.
- Descartar los extremos sin ambos vecinos pierde datos potencialmente útiles.
  Por decisión del entrenador, allí copiamos el original válido más cercano,
  limitado también a 10 segundos y con una marca distinta de interpolación.
- Comparar toda la flota puede confundir velocidades propias de piernas
  distintas con errores. Elegimos misma regata, recorrido, pierna e instante
  exacto. Los datos sin asignación confiable no habilitan el detector.
- Promedio de flota es sensible a velocidades extremas. Elegimos mediana más
  un porcentaje configurable (50 % inicial). No adoptamos el delta por observar
  pocas marcas: primero se deberá evaluar con las piernas correctamente asignadas.

## Consecuencias

La asignación de piernas se vuelve requisito previo para detectar sospechosos
por comparación. No se deriva esa asignación a partir de velocidades ni giros,
evitando una dependencia circular. La identificación usa secuencia del recorrido
y no solo identidad de la marca. La prelargada y estados sin pierna necesitan
una política posterior explícita.

Un mínimo técnico de tres barcos y mediana positiva evitan referencias
degeneradas, pero no prueban igualdad de condiciones de viento ni ausencia de
maniobras. No hay detección de viradas todavía. Las estimaciones que usan un
apoyo posterior son retrospectivas y se identifican para evitar tratarlas como
features disponibles en vivo. Los resultados no reconstruibles permanecen
nulos, con motivo; no se sustituyen por cero para alimentar un modelo.

La exclusión por hueco largo se calcula ordenando toda la trayectoria disponible
de la participación antes del recorte de prelargada. Se separa de bronze y se
documenta; no elimina el competidor de otras regatas ni borra los originales.
