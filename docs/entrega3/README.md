# Entrega 3 — seguimiento de los siete puntos

Actualizado el 24/11/2026. Candidato integrado en el [PR #18](https://github.com/Jo4quin/Sail-Data/pull/18).
Este registro separa trabajo técnico comprobado de requisitos cuya validación o
aceptación de alcance sigue pendiente. No equivale a una aprobación docente.

## Estado por punto

| Punto de Joaquín | Trabajo completado | Límite o pendiente concreto |
| --- | --- | --- |
| **1. PRD y cambios** | Matriz de imprescindibles/RNF, evolución y motivos documentados | No se declara aceptada la reducción de estado+acción a predicción de ganancia |
| **2. Ciclo de vida y cloud** | Preparación automatizada, imágenes, CI, despliegue privado, persistencia, respaldo, recuperación y reversión probados; modelo integrado | Cloud readiness demostrada con contenedores; no se dejó un servicio público permanente |
| **3. RNF, observación y operación** | Salud, logs, métricas, versiones, fallos, recuperación, histórico de 99 regatas y 12 casos de viento revisados | Falta validación independiente de dirección/confianza del viento y calidad de las detecciones de maniobras |
| **4. ML reproducible, actualización y serving** | Implementación publicada por Joaquín integrada; dos entrenamientos completos equivalentes, insumos transportables, promoción/rechazo y monitoreo documentados/probados | Test histórico exploratorio; no hay campeonatos nuevos ni comparación de acciones. El modelo no supera la referencia VMG atenuada |
| **5. Arranque local** | Guía única, muestra incluida, reproducción desde entradas y navegador en Windows/Ubuntu; Docker probado localmente | El paquete de entrenamiento de 328 MB se distribuye por separado y por canal privado |
| **6. ADR** | Índice actualizado y F007 con entrenamiento, serving, actualización y recuperación del ML realmente publicado | No atribuye motivos no documentados ni cambia las reglas de Joaquín |
| **7. SRD** | Documento técnico E3 consolidado con datos, arquitectura, ML, interfaces, operación y límites | La matriz mantiene visibles los requisitos sin evidencia suficiente |

Los puntos 1, 2, 5, 6 y 7 tienen su trabajo técnico/documental completado. Los
puntos 3 y 4 tienen infraestructura y pruebas, pero no se marcan íntegramente
cumplidos: las validaciones de dominio y el alcance funcional descritos arriba
siguen abiertos. No se fabricó una medida de viento ni se cambió el modelo para
presentar como aprobado un resultado exploratorio.

## Para ejecutar y revisar

- **Abrir el producto:** [arranque limpio](../../frontend/docs/ARRANQUE_LIMPIO.md).
  Recalcula dos regatas desde entradas incluidas, con maniobras y predicciones.
- **Entrenar de nuevo:** [procedimiento e insumos](entrenamiento.md).
  Reconstruye 149.965 ejemplos de 84 regatas; incluye verificación de dos corridas.
- **Operar y recuperar:** [despliegue](../../deployment/README.md) y
  [operación](../../deployment/OPERACION.md).
- **Documento de entrega:** [SRD E3](SRD.md), [matriz PRD](requisitos.md),
  [justificación de cambios](cambios-prd.md) e [índice ADR](decisiones.md).

La muestra de dos regatas sirve para corregir el producto. El histórico procesado
contiene 99: 89 con análisis y diez con GPS/motivo de indisponibilidad. El paquete
ML conserva ocho archivos fuente y las 89 sesiones analizadas; 84 aportan ejemplos
utilizables. No son tres conteos intercambiables.

## Versiones revisadas

- PR #15: correcciones Docker, aislamiento de archivos locales y salud del informe
  de maniobras; integrado en `develop` en `8372f5b`.
- PR #17: implementación de Joaquín e integración de `develop`; integrado en
  `main` en `58ccc20`.
- PR #16: observabilidad, conciliada con el modelo, `7a02280`; integrada en
  `main` en `780d078` y contenida también en este candidato.
- PR #18: incluye lo anterior y el cierre documental/verificación; actualizado con
  `main` antes de cerrar. Conserva las reglas náuticas, el modelo, el entrenamiento
  y la UI de Joaquín. La corrección del 24/11 verifica todos los archivos de
  predicciones antes de reutilizar una publicación: si falta alguno o no coincide
  su SHA-256, ejecuta la regeneración existente. Dos casos de regresión comprueban
  archivo faltante/corrupto en la segunda regata, sin cambiar el modelo activo.

Los ocho checks de `c01ff31` pasaron, incluida la reproducción real con navegador
en Windows y Ubuntu, Docker, backend, frontend, ML y UTF-8 en Windows.
[Registro con enlaces](evidencia-ci-cierre.json). Ese registro identifica el commit
ensayado; cada actualización del PR vuelve a ejecutar CI y su estado vigente se
consulta en GitHub.

## Evidencia por tema

| Tema | Evidencia |
| --- | --- |
| Reproducción y arranque | [Ensayo de clon independiente](evidencia-arranque.md), [CI integrado](evidencia-ci-cierre.json) |
| Preparación y serving del predictor | [Ensayo de integración](../../deployment/evidence-predictor-integration.json), [operación integrada](../../deployment/evidence-predictor-operations.json) |
| Entrenamiento | [Dos corridas completas](evidencia-entrenamiento.json): modelos, ejemplos y predicciones idénticos; parámetros/métricas históricos equivalentes a 1e-9 |
| Escala | [99 regatas](../../deployment/evidence-history.json): 49 min 35 s y máximo observado 4,44 GiB RSS; máquina y alcance registrados |
| Viento | [RNF](no-funcionales.md) y [12 casos revisados](revision-viento.md); no acreditan error angular real |
| Recuperación | [Prueba operativa](../../deployment/evidence-operations.json), tests de retención del pipeline y restauración del puntero del predictor en `frontend/tests/catalog.test.mjs` |

## Límites que debe conocer quien evalúe

El predictor anticipa ganancia relativa a 30 segundos en la primera ceñida. No
recibe una acción ni compara alternativas, capacidad presente en el PRD original.
El roadmap permite documentar una hipótesis predictiva no validada si no supera
la referencia; no permite afirmar utilidad sin evidencia. Los resultados actuales
se conservan: MAE medio por regata de 3,308 m para Ridge GPS+viento y 3,200 m para
VMG atenuada. El test histórico ya fue examinado y no sirve como test nuevo.

La dirección del viento se estima desde GPS con procedencia, soporte y antigüedad.
No se dispone de medición independiente para demostrar su error real. La revisión
identificó además pasos anteriores a la largada registrada en Melilla Race 4;
no se corrigieron tiempos sin una fuente que lo justifique. Las maniobras conservan
detección automática y revisión humana, con su calidad pendiente de validar.

Estas limitaciones se describen también en el SRD y la matriz. Completar documentos
y pruebas de software no elimina requisitos ni inventa acuerdos de alcance.
