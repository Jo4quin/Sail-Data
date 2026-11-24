# Decisiones y evidencia para el punto 6

Actualización: 23/11/2026. Este índice conserva los ADRs de Joaquín y enlaza las
decisiones implementadas con sus pruebas. No selecciona el modelo del punto 4
ni modifica sus ADRs náuticos. F007 documenta el ML publicado tras comprobar
que no existía otro ADR para ese componente.
Su implementación ML ya está publicada en #17 e integrada sin cambios al modelo.

Los estados siguientes describen el código revisado, no la aprobación de una
entrega. Las [versiones revisadas](README.md#versiones-revisadas) se combinan en #18;
el [registro CI](evidencia-ci-cierre.json) identifica el commit integrado ensayado.

## Procesamiento y reglas náuticas conservadas

| ADR | Decisión vigente o evolución | Implementación y pruebas |
| --- | --- | --- |
| [0001](../adr/0001-diagnostico-inmutable.md) | Inspección sin modificar las entradas y trazabilidad por regata | [diagnostics.py](../../sail_data/diagnostics.py), [tests](../../tests/test_diagnostics.py) |
| [0002](../adr/0002-reconstruccion-y-comparacion-por-pierna.md) | Reconstrucción acotada; la comparación de flota original es histórica y evoluciona en 0004 | [cleaning.py](../../sail_data/cleaning.py), [tests](../../tests/test_cleaning.py) |
| [0003](../adr/0003-piernas-confirmadas-y-salida-parcial.md) | Piernas confirmadas por pasos, sin inventar tramos ausentes | [legs.py](../../sail_data/legs.py), [tests](../../tests/test_legs.py) |
| [0004](../adr/0004-saltos-gps-en-lugar-de-flota.md) | Revisar saltos GPS en lugar de descartar velocidades por comparación de flota | [gps.py](../../sail_data/gps.py), [tests](../../tests/test_gps.py) |
| [0005](../adr/0005-unidades-y-referencia-de-cancha.md) | Unidades físicas separadas de geometría relativa | [normalization.py](../../sail_data/normalization.py), [tests](../../tests/test_normalization.py) |
| [0006](../adr/0006-geometria-temporal-de-piernas.md) | Controles disponibles en el instante y geometría por pierna | [course_geometry.py](../../sail_data/course_geometry.py), [tests](../../tests/test_course_geometry.py) |
| [0007](../adr/0007-identidades-de-controles-y-estimacion-por-pasos.md) | Identidades de controles y estimaciones de zonas de paso auditables | [control_estimation.py](../../sail_data/control_estimation.py), [identidades](../../tests/test_control_identity.py), [estimación](../../tests/test_control_estimation.py) |
| [0008](../adr/0008-seleccion-de-marcas-estimadas.md) | Aplicación explícita y configurable de referencias estimadas | [control_review.py](../../sail_data/control_review.py), [tests](../../tests/test_apply_control_references.py) |
| [0009](../adr/0009-puestos-explicitos-por-pierna.md) | Puestos según el tipo de pierna; no clasificación general entre piernas | [ranking.py](../../sail_data/ranking.py), [tests](../../tests/test_ranking.py) |
| [0010](../adr/0010-viento-por-bisectriz-de-bordadas.md) | Bisectriz de rumbos representativos de ambas bordadas | [wind.py](../../sail_data/wind.py), [tests](../../tests/test_wind.py) |
| [0011](../adr/0011-ganancia-relativa-con-rivales-fijos.md) | Grupo y referencias fijos al inicio; ganancia mediana en metros | [relative_gain.py](../../sail_data/relative_gain.py), [tests](../../tests/test_relative_gain.py) |
| [0012](../adr/0012-seguimiento-temporal-del-viento.md) | Antecedente histórico: el seguimiento con una bordada fue sustituido por 0016 | [wind.py](../../sail_data/wind.py), pruebas de retención en [test_wind.py](../../tests/test_wind.py) |
| [0013](../adr/0013-tipo-de-pierna-por-viento.md) | Clasificación geométrica; 0017 determina qué referencia de viento consume | [leg_types.py](../../sail_data/leg_types.py), [tests](../../tests/test_leg_types.py) |
| [0014](../adr/0014-referencia-de-largada.md) | Largada congelada en la señal con posiciones previas utilizables; no completar con datos futuros | [course_geometry.py](../../sail_data/course_geometry.py), [tests](../../tests/test_course_geometry.py) |
| [0015](../adr/0015-sincronizacion-temporal.md) | Grilla de 1 s con interpolación acotada y procedencia | [synchronization.py](../../sail_data/synchronization.py), [tests](../../tests/test_synchronization.py) |
| [0016](../adr/0016-viento-sin-seguimiento-de-una-bordada.md) | Sin nueva bisectriz se conserva el viento; no seguir una sola bordada | [wind.py](../../sail_data/wind.py), [tests](../../tests/test_wind.py) |
| [0017](../adr/0017-promedio-de-viento-para-etiquetar-piernas.md) | AVG circular acumulado para etiquetas, INS para puestos; reach y popa no actualizan | [fleet_ranking.py](../../sail_data/fleet_ranking.py), [tests](../../tests/test_fleet_ranking.py) |

El promedio del 0017 no es una ventana de cinco segundos. La documentación nueva
no cambia ese algoritmo, los umbrales ni la selección de rivales. La evidencia
posterior está en [rendimiento y viento](no-funcionales.md); no transforma un
estimador experimental en una medición instrumental validada.

## Arquitectura, distribución y operación

| ADR | Estado en esta rama | Evidencia y límites |
| --- | --- | --- |
| [F001](../../frontend/docs/adr/F001-modulos-y-adaptador.md) | Separación de dominio Python, adaptadores y UI conservada | [backend_replay.py](../../frontend/scripts/backend_replay.py), [tests](../../frontend/tests/test_backend_replay.py); la analítica antigua sigue como compatibilidad explícita |
| [F002](../../frontend/docs/adr/F002-persistencia-local.md) | Evolucionó de sesión única a catálogo/generaciones y revisiones separadas | [catálogo](../../frontend/docs/CATALOGO_REGATAS.md), [interrupciones/caché](../../frontend/tests/test_library_analysis.py), [API de revisiones](../../frontend/tests/review-api.test.mjs) |
| [F003](../../frontend/docs/adr/F003-ejecucion-y-cloud.md) | Arranque local conservado; empaquetado privado implementado en F005 | [reproducción](../../frontend/scripts/reproduce.py), [despliegue](../../deployment/README.md); no servicio público multiusuario |
| [F004](../../frontend/docs/adr/F004-paquete-reproducible-de-entrada.md) | Formato y verificación conservados; muestra incluida por Joaquín en #14 | [configuración](../../frontend/config/reproduction-bundle.json), [tests del paquete](../../frontend/tests/test_data_bundle.py), [flujo real](../../frontend/tests/reproduction.e2e.mjs); no contiene el dataset de entrenamiento |
| [F005](../../frontend/docs/adr/F005-contenedores-y-despliegue-privado.md) | Preparación y web separadas, datos de lectura, revisiones persistentes, acceso privado | [ensayo local](../../deployment/evidence-local.json), [CI Linux](../../deployment/evidence-ci.json); [ensayo integrado con ML](../../deployment/evidence-predictor-operations.json) |
| [F006](../../frontend/docs/adr/F006-observabilidad-y-respaldo-local.md) | Salud, logs, métricas HTTP y respaldo/restauración implementados | [ensayo operativo](../../deployment/evidence-operations.json), [operación](../../deployment/OPERACION.md); no acredita calidad del modelo ni del viento |
| [F007](../../frontend/docs/adr/F007-predictor-reproducible-y-publicacion.md) | Entrenamiento, selección, publicación batch, promoción, recuperación y monitoreo del ML publicado | [Dos corridas](evidencia-entrenamiento.json), [transporte](entrenamiento.md), tests del pipeline y API; test histórico exploratorio |

Se anotó la evolución en los ADRs originales sin borrar su contexto ni presentar
alternativas antiguas como decisiones actuales. La publicación atómica conserva
generaciones anteriores; no equivale a una base de datos transaccional multiusuario.

## Consolidación

F007 enlaza el objetivo, features, partición, comparación realmente ejecutada,
serving, compatibilidad, promoción/rechazo y recuperación. El [SRD E3](SRD.md)
consolida esa implementación con el resto del sistema. No registra árboles ni
nuevas razones de selección ausentes de la evidencia de Joaquín.

Los detalles de resumen y maniobras se conservan en
[resumen por pierna](../leg_summary.md) y en la implementación/pruebas del #10.
Los pendientes de validación y alcance permanecen en la [matriz PRD](requisitos.md);
la aceptación científica no se infiere de que pasen las pruebas de software.
