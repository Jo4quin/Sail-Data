# Primera prueba predictiva: ganancia relativa a 30 segundos

Experimento independiente del replay y del PR #9. No modifica `sail_data/`, la
biblioteca publicada ni las reglas de Joaco. Predice un resultado de movimiento;
no recomienda una maniobra ni mide su efecto causal.

Los [resultados de la reevaluación exploratoria](results/README.md) incluyen el
filtro de ceñida corregido y la VMG atenuada como referencia principal.

## Objetivo y alcance fijados para el piloto

- Ganancia relativa en metros durante `[t, t + 30 s]`, reutilizando **sin
  recalcular** los labels del backend publicados en la biblioteca. La ganancia
  mostrada al final de la ventana se alinea al instante inicial para entrenar.
- Solo primera ceñida, confirmada en la configuración del histórico. Se conserva
  un label si el barco estaba en la pierna 0 clasificada como ceñida en `gainStartMs`.
  Ese es el tipo que usa el backend para calcular la ganancia. Se requiere una sola
  clase por regata.
- El horizonte de 30 s conserva el que usa hoy el backend; la propuesta anterior
  del protocolo era 60 s. Es una decisión de este experimento que debe revisar
  Joaco, no una modificación de la definición de ganancia.
- Las 10 regatas sin análisis no aportan labels. Tampoco se rellenan objetivos
  faltantes ni se relaja el requisito de que estén todos los rivales del grupo.

## Entradas y auditoría temporal

Las entradas se reconstruyen desde `telemetry.csv.gz`, posiciones reportadas de
controles y pasos originales. No se usan los puntos limpiados/interpolados,
puestos, ganancias, tipos de pierna ni viento del JSON de replay como features.
Los JSON se usan para el objetivo y para el origen de la grilla temporal.

A cada instante de decisión:

- Usar únicamente GPS con timestamp `<= t`; máximo 10 s de antigüedad y máximo
  10 s entre posiciones. No interpolar ni consultar el GPS posterior.
- Exigir al menos tres posiciones, 20 s de historia y coordenadas válidas.
  Duplicados con coordenadas incompatibles y saltos por encima de 15 m/s
  invalidan la ventana. Este último límite es un filtro del piloto, no un
  reemplazo de la limpieza de Joaco ni una validación de precisión GPS.
- Derivar velocidad y rumbo de desplazamientos entre posiciones originales.
  Usar promedio/desvío de velocidades y cambio de rumbo de los últimos 30 s,
  antigüedad/intervalo GPS y contexto de velocidad y cobertura de la flota.
- Identificar primera ceñida por el último paso disponible hasta `t`: salió y
  todavía no registró un control posterior. No exigir el paso futuro por boya.
- Obtener el eje inicial con los controles reportados disponibles a la largada,
  respetando el límite existente de 10 s. No usar marcas estimadas a posteriori.
  Progreso/separación se normalizan por la longitud inicial. Son entradas del
  experimento, no una nueva fórmula para calcular los puestos.
- Para la variante con viento, reutilizar `update_upwind_wind` sin modificarlo:
  bisectriz si hay dos bordadas, conservar calibración previa si no, eje inicial
  antes de calibrar. Se actualiza en la grilla independiente de 30 s desde el
  inicio; cada barco aporta su último rumbo disponible. **No es el experimento
  de promediar viento cada 5 s**, ni equivale al viento retrospectivo del replay.

La grilla se fija independientemente de qué targets resulten disponibles. Después
se unen entradas y labels. IDs de barco/regata/campeonato, registros fuente y
timestamps quedan para trazabilidad y particiones; no son entradas del modelo.
Las pruebas alteran GPS y pasos futuros y comprueban que no cambien las features
ni el viento pasado. Se trata el timestamp de fuente como disponibilidad: el
histórico no permite validar el retraso real de recepción.

## Entrenamiento y evaluación

- Separación cronológica por **campeonato completo**, no por filas: primeros
  60% para entrenamiento, siguientes 20% para validación, últimos 20% para test.
  Se fija antes de consultar los labels. Todas las regatas de un evento quedan
  juntas; no se permiten fechas superpuestas entre particiones.
- Dos regresiones Ridge: GPS y GPS + viento. `StandardScaler` se ajusta solo en
  entrenamiento. Se comparan `alpha = 1, 10, 100` usando validación.
- Se elige variante y alpha por MAE promedio por regata en validación. El test
  no se usa para cambiar parámetros ni elegir después otra variante.
- Referencia principal: VMG relativa atenuada. Se multiplica la VMG respecto de la
  mediana de la flota disponible por 30 s y por un factor entre 0 y 1. El factor
  minimiza el MAE promedio por regata en entrenamiento. Se conservan como
  referencias adicionales la extrapolación completa de VMG, ganancia cero y
  mediana de entrenamiento.
- Se informa MAE por ejemplo y promedio de MAE por regata, resultados individuales,
  dispersión entre regatas e intervalos descriptivos frente a VMG atenuada y cero,
  por remuestreo de campeonatos. Menos error es mejor. Con pocos campeonatos de
  prueba, la incertidumbre es alta.

Documentación técnica de los componentes:
[Ridge](https://scikit-learn.org/1.7/modules/generated/sklearn.linear_model.Ridge.html)
y [Pipeline](https://scikit-learn.org/1.7/modules/compose.html#pipeline-chaining-estimators).

## Ejecutar desde la raíz del repositorio

El dataset y la biblioteca previamente calculada se distribuyen por separado.
No se ejecuta el predictor al abrir la aplicación.

```sh
python3 -m venv .venv
# macOS / Linux:
source .venv/bin/activate
# Windows PowerShell: .\.venv\Scripts\Activate.ps1
python -m pip install -r requirements-dev.txt -r experiments/predictor/requirements.txt
python experiments/predictor/run.py --library frontend/.local --output output/predictor-pilot-30s
python -m pytest tests/test_predictor_features.py experiments/predictor/tests -q
```

Usar una carpeta de salida nueva. El comando verifica los hashes de la fuente y
las sesiones. Puede indicarse una biblioteca en otra copia local del proyecto.
No hace falta regenerar la aplicación ni los análisis para ejecutar este piloto.
La corrida inicial usa Python 3.11; CI comprueba también Python 3.12.

Se guardan `split.json`, `examples.jsonl.gz`, `test_predictions.csv`, dos modelos
JSON con coeficientes y escaladores, y `report.json` con métricas, versiones,
hashes, cobertura y causas de exclusión. `predict_saved` aplica el modelo JSON
sin cargar un pickle. Estos archivos permiten revisar y reproducir la prueba.
Los ejemplos con identificadores y las predicciones individuales quedan locales,
fuera de Git. El resumen, los modelos y el informe se versionan en `results/`.

## Qué significa completar esta prueba

Completar el entrenamiento y la evaluación no implica que el modelo sea útil.
El target sigue siendo una estimación retrospectiva del backend, no una medición
independiente de ventaja táctica. Las ventanas sin target válido quedan fuera;
los resultados son condicionales a esa disponibilidad y al filtro de calidad.
El viento tampoco está validado contra un instrumento. Estos límites deben
acompañar cualquier resultado compartido con Joaco.

La comparación contra el test se conserva aunque sea negativa. Para una nueva
iteración que use lo aprendido de este test, hará falta otra evaluación final
reservada; no ajustar y volver a presentar el mismo test como independiente.
