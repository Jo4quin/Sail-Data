# F007 — Predictor reproducible, publicación batch y monitoreo

Fecha: 23/11/2026. Estado: decisión implementada, registrada a partir del código
de Joaquín del PR #17 (`9ef5f39`, integrado en `28e6218`). Este ADR documenta la
implementación; no afirma motivos personales no registrados ni cambia el modelo.

## Contexto

El producto analiza regatas retrospectivamente. Necesita asociar una estimación
de ganancia a la misma ventana y grupo que su ganancia observada. Entrenar con
datos interpolados futuros o mezclar sesiones/modelos impediría interpretar esa
comparación. La entrega también debe permitir preparar, repetir y operar el modelo.

## Decisión implementada

- Objetivo: ganancia relativa del backend a 30 s en primera ceñida. Se conserva
  su definición náutica y se separa el label futuro de las features iniciales.
- Entradas: GPS y controles originales disponibles hasta el instante, filtros de
  antigüedad/cobertura, contexto de flota y variante con viento. El detalle está en
  [features y entrenamiento](../../../experiments/predictor/README.md).
- Entrenamiento: `StandardScaler` y Ridge GPS/GPS+viento, ajuste solo con train;
  selección de variante y alpha por MAE medio por regata en validación. Partición
  cronológica por campeonatos completos. Dependencias numéricas fijadas.
- Referencias: cero, media/mediana de entrenamiento, VMG y VMG atenuada ajustada
  exclusivamente en entrenamiento. Los artefactos son JSON de parámetros y
  escalas, con hashes; la inferencia no carga pickle ni ejecuta código del modelo.
- Serving batch: Python publica `predictor/runs/<id>/` y cambia `current.json`
  atómicamente con bloqueo. Node sirve `/api/predictions/:raceId`; el contrato
  incluye modelo, regata, barco, final de ventana y horizonte. Fuentes/sesiones
  deben ser compatibles; se verifica el hash de la predicción antes de servirla.
- Actualización: esperar cinco regatas utilizables de dos campeonatos nuevos y
  posteriores; entrenar con historia anterior y seleccionar en validación. El
  candidato se activa si mejora el MAE por regata frente al activo y referencias.
  Los campeonatos evaluados se registran también cuando se rechaza el candidato.
- Monitoreo: `/api/catalog` informa versión, cobertura, MAE por regata, última
  evaluación reservada, acumulación de datos e intento fallido. El MAE operativo
  puede incluir entrenamiento y no es una evaluación independiente.
- Recuperación: un intento fallido conserva la publicación anterior. Para una
  regresión desplegada se restaura la pareja completa de imagen/datos preservada,
  incluyendo `predictor/`; no se mezclan parámetros de un modelo con predicciones
  de otro. Se conservan aparte los eventos ya evaluados para evitar reusarlos como
  test nuevo después de una reversión. Véase el [SRD](../../../docs/entrega3/SRD.md).

## Alternativas y consecuencias

Ridge GPS y GPS+viento y las referencias tienen comparación publicada. No hay un
artefacto de árboles en #17; no se lo presenta como seleccionado. Una API Python
en vivo y un registro externo de modelos no son necesarios para el contrato batch
implementado. Esto reduce servicios que levantar, pero la actualización requiere
ejecutar preparación; el navegador no entrena ni recalcula al mover el reloj.

El residuo observado menos estimado describe rendimiento frente a una expectativa.
Las etiquetas de la UI no prueban efecto causal de una maniobra. No hay entrada
de acción ni comparación de alternativas del PRD 3.5; esa diferencia se conserva
en la matriz de alcance. Tampoco se acredita precisión instrumental del viento.

## Evidencia

- [Pipeline y tests](../../../experiments/predictor/tests/test_predictor_update.py):
  promoción/rechazo, retención ante fallo y alineación de ventanas.
- [API y recuperación](../../tests/catalog.test.mjs): compatibilidad, ausencia,
  puntero dañado y restauración de la publicación conocida.
- [Integración real](../../../deployment/evidence-predictor-operations.json):
  2.843 predicciones de dos regatas, Docker, API, navegador y operación.
- [Reproducción de entrenamiento](../../../docs/entrega3/entrenamiento.md):
  insumos transportables, versiones, dos corridas y comparación numérica.
