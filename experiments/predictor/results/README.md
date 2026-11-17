# Resultado del piloto de predictor — 17/11/2026

**Primera prueba ejecutada y reproducida. La utilidad del predictor todavía no está validada.**

Objetivo: ganancia relativa en metros en los próximos 30 s, solo en la primera ceñida. Los labels son los del backend de Joaco; sus reglas no se modificaron.

## Datos y separación

152.965 ejemplos de 84 regatas. Los campeonatos se separaron cronológicamente antes de entrenar; ningún evento ni regata aparece en dos particiones.

| Uso | Ejemplos | Regatas | Campeonatos con ejemplos |
| --- | ---: | ---: | ---: |
| Entrenar | 85.700 | 48 | 12 |
| Elegir parámetros | 30.652 | 17 | 4 |
| Evaluación final | 36.613 | 19 | 4 |

Se partió de las 89 regatas con análisis. Tres de Torrevieja no tenían controles reportados utilizables a la largada bajo el filtro del piloto; dos regatas por equipos no aportaron ventanas que combinaran entrada elegible y target. Las otras 10 del catálogo seguían sin análisis y no se utilizaron. El manifiesto conserva también los eventos reservados que terminaron sin ejemplos.

## Resultado en las 19 regatas reservadas

El criterio principal fijado fue el promedio del error absoluto medio de cada regata (MAE por regata). La última columna agrupa todos los ejemplos, dando más peso a regatas con más datos. En ambas, menor es mejor.

| Método | MAE promedio por regata, m | MAE de todos los ejemplos, m |
| --- | ---: | ---: |
| Predecir cero ganancia | 3.069 | 3.080 |
| Mediana de entrenamiento | 3.069 | 3.080 |
| Extrapolación simple de VMG | 4.640 | 4.853 |
| Ridge con GPS | 2.974 | 3.003 |
| Ridge con GPS + viento | 3.015 | 3.095 |

Validación eligió **GPS + viento** (alpha=100). Su mejora en el criterio principal frente a cero es **1.76%**. No alcanza la mejora del 10% propuesta en el protocolo, que no era una condición docente confirmada. Al agrupar todos los ejemplos, esta variante tiene un error ligeramente mayor que cero.

La variante GPS sin viento tuvo menos error en test, pero **no se cambia la selección después de ver el test**. Agregar estas features de viento no mostró una ventaja consistente fuera de validación.

El intervalo descriptivo del 95% para la reducción de MAE del modelo elegido frente a cero es [-0.142, 0.269] m, remuestreando campeonatos completos (2.000 repeticiones, semilla 1729). Solo hay cuatro campeonatos con ejemplos de test: no hay evidencia suficiente para prometer una mejora general.

## Evidencia y límites

- Código, entrenamiento, modelos, predicciones y evaluación completados. La repetición produjo los mismos archivos de modelos, predicciones de test y particiones, byte por byte.
- 373 pruebas locales pasan, incluidas las que alteran datos futuros y las que verifican que cambiar labels de test no afecte modelos, escaladores ni selección.
- Se guardan [informe completo](report.json), [modelo GPS](gps_model.json) y [modelo GPS + viento](gps_wind_model.json). Los ejemplos y predicciones individuales quedan en la carpeta local de salida; sus hashes están en el informe.
- Target retrospectivo estimado por el backend, no resultado náutico independiente; evaluación condicionada a las ventanas con datos y labels disponibles.
- Sin integración al replay ni recomendaciones de maniobra. El experimento no toca el PR #9.
- La aprobación de Joaco y la revisión de dominio siguen pendientes. Para una nueva iteración, reservar otra evaluación final si se usan estos resultados para tomar decisiones.

## Para compartir con Joaco

> Ya hice una primera prueba del predictor a 30 segundos, sin cambiar tus cálculos. Lo entrené y evalué separando campeonatos. Probé GPS solo y GPS con viento; la mejora fue chica y el viento no dio una ventaja consistente. Dejé el código, los modelos y los resultados para revisarlos juntos.

Comandos y decisiones: [protocolo del experimento](../README.md).
