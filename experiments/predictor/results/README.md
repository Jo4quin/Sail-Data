# Reevaluación exploratoria del predictor a 30 s · 20/11/2026

Se volvió a ejecutar el piloto con la biblioteca local `1795188566361772900` y con los mismos campeonatos que ya se habían evaluado. La [corrida original](https://github.com/Jo4quin/Sail-Data/blob/e8c0e02662f5df42ca9c09643f6c6af12329ae66/experiments/predictor/results/README.md) queda como antecedente.

## Datos y separación

El objetivo es la ganancia relativa en metros a 30 s. Se conservan labels de la pierna 0 cuando el backend clasificó el inicio de la ventana como ceñida. El filtro retiró **3.000 ejemplos de test** de «Gold Race 7 - primer intento». Esa regata conserva 451 ejemplos. Los conjuntos de entrenamiento y validación conservaron sus recuentos.

| Uso | Ejemplos | Regatas | Campeonatos con ejemplos |
| --- | ---: | ---: | ---: |
| Entrenamiento | 85.700 | 48 | 12 |
| Validación | 30.652 | 17 | 4 |
| Test histórico | 33.613 | 19 | 4 |

El filtro inicial de controles excluyó tres regatas de Torrevieja. Dos regatas por equipos quedaron sin ventanas con entrada elegible y label. El informe conserva las 89 regatas con análisis de las que partió el piloto y el detalle de cada exclusión.

## Resultado

El criterio principal es el MAE promedio por regata. La última columna calcula el MAE de todos los ejemplos de test juntos. Menor es mejor.

| Método | Validación, MAE por regata (m) | Test, MAE por regata (m) | Test, MAE por ejemplo (m) |
| --- | ---: | ---: | ---: |
| Predecir cero ganancia | 3,408 | 3,381 | 3,032 |
| Mediana de entrenamiento | 3,408 | 3,381 | 3,032 |
| Extrapolación completa de VMG | 4,670 | 4,885 | 4,493 |
| **VMG relativa atenuada** | **3,221** | **3,200** | **2,842** |
| Ridge con GPS | 3,346 | 3,270 | 2,913 |
| Ridge con GPS + viento | 3,313 | 3,308 | 2,939 |

La VMG atenuada conservó el **22,07 %** de la extrapolación a 30 s, ajustado solo con entrenamiento. Obtuvo el menor MAE en validación y en el test histórico. Su mejora en el criterio principal frente a predecir cero fue del **5,35 %** en test.

Entre las dos variantes Ridge, validación eligió GPS + viento (`alpha=100`). En el test histórico, esa variante registró **0,107 m más de MAE por regata** que la VMG atenuada. El intervalo descriptivo del 95 % para la reducción de MAE de Ridge frente a esa referencia va de −0,210 a −0,004 m, con 2.000 remuestreos de los cuatro campeonatos. Una comparación confirmatoria requiere campeonatos reservados nuevos.

## Evidencia

- Pasaron 375 pruebas, incluidas las del tipo de tramo al inicio de la ventana y el ajuste de VMG con igual peso por regata.
- Se verificaron el conjunto de 33.613 ejemplos de test, sus valores objetivo, las predicciones de ambos modelos y de la VMG atenuada, los MAE por regata y los hashes de código y archivos generados.
- Quedaron versionados el [informe completo](report.json), el [modelo GPS](gps_model.json) y el [modelo GPS + viento](gps_wind_model.json). Los ejemplos y las predicciones individuales se conservan en la salida local, con hashes en el informe.

Los comandos, supuestos y límites están en el [protocolo del experimento](../README.md).

## Gradient boosting con GPS y viento

Entrenado con los mismos 85.700 ejemplos de Ridge y los parámetros fijados en
la comparación exploratoria. Se comprobó que las 33.613 predicciones de test
del [modelo JSON](gradient_boosting_model.json) coinciden con las de scikit-learn.

| Método | Validación, MAE por regata (m) | Test, MAE por regata (m) |
| --- | ---: | ---: |
| Gradient boosting con GPS y viento | 3,194 | 3,154 |
| VMG relativa atenuada | 3,221 | 3,200 |
| Ridge con GPS y viento | 3,313 | 3,308 |

El conjunto de árboles redujo el MAE de Ridge un 4,63 % y el de la VMG
atenuada un 1,43 %. Mejoró en 19 de 19 regatas frente a Ridge y en 17 de 19
frente a VMG. El [informe del modelo inicial](gradient_boosting_report.json)
enlaza el artefacto con el informe histórico y conserva las métricas por regata.
Se usa como modelo inicial del replay y queda pendiente confirmarlo con
campeonatos nuevos.
