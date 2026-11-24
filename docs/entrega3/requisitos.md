# PRD original: trazabilidad y diferencias para Entrega 3

Fecha: 21/11/2026. Fuente: `Entrega1_PRD_Roadmap_revisado_Google_Docs.pdf`,
cuatro páginas, equipo Joaquín Tarasido y Julia Pantin; fecha impresa 15/09/2026.
Se leyó el texto y se inspeccionaron visualmente las tablas de alcance/RNF.
El archivo original permanece en Descargas; no se publica otra copia del PRD.

Esta matriz distingue implementación, evidencia y aceptación de alcance.
«En PR» significa que el código todavía no está integrado en `main`.
Versiones y tareas: [seguimiento de los siete puntos](README.md).

El [registro de evolución y justificaciones](cambios-prd.md) completa el punto 1.
Los requisitos originales se mantienen: una fila pendiente describe trabajo por
hacer, no un recorte aprobado. Los motivos de diseño proceden de los ADRs y las
ramas identificadas en la auditoría; las razones del modelo de árboles quedan
pendientes de verificar cuando se publique.

## Imprescindibles (PRD, página 2)

Los IDs RF01–RF11 son identificadores de esta auditoría, no numeración del original.

| ID | Requisito | Estado y evidencia | Falta para cerrarlo |
| --- | --- | --- | --- |
| RF01 | Ingesta reproducible de 50–100 regatas aptas | Histórico local de 99 regatas; preparación y hashes implementados. #13/#14 reproducen dos regatas | Reproducción/acceso de la muestra objetivo y registro de descartes; no acreditar 99 con una prueba de dos |
| RF02 | Esquema unificado por regata/barco/tiempo | `sail_data/normalization.py`, contratos y verificadores | Comprobar compatibilidad de la versión final, también para predicciones |
| RF03 | Identificación del recorrido y piernas | Pipeline, pasos y geometría; ejemplo real reproducido | Conservar estados de indisponibilidad y revisar los casos sin referencias |
| RF04 | Variables relativas al recorrido y flota | Geometría, puestos por pierna y ganancia frente a rivales fijos | Validación de dominio de los casos representativos y sus límites |
| RF05 | Detección automática de viradas/trasluchadas | #10: detector y revisión humana; prueba real de UI en #13 | Integración y evaluación con ejemplos anotados; detección no equivale a confirmación |
| RF06 | Costo de cada maniobra | #10: velocidades, recuperación y cambio relativo; definición documentada en `MANIOBRAS.md` | Acordar qué indicador satisface «costo», validar y conservar abstenciones; no atribuir causalidad automáticamente |
| RF07 | Ventanas de ganancia/pérdida | Backend integrado, rivales fijos, horizonte del replay de 30 s; verificadas 19.484 ganancias en la muestra | Revisión de dominio, alcance explícito; no es puesto general ni efecto causal |
| RF08 | Dirección del viento con confianza | Estimador separado, INS/AVG, fuente/soporte/antigüedad; verificadas 747 salidas del backend | Validación de dirección y definición/evaluación de la medida de confianza. Soporte y edad no demuestran exactitud física |
| RF09 | Predictor que use viento como estado | #11: Ridge GPS y GPS+viento, referencia VMG; entrenamiento offline | Ubicar árboles, acordar modelo/alcance, integrar inferencia. PRD 3.5 también pide estado+acción y comparación de acciones, ausentes del piloto |
| RF10 | Evaluación sobre regatas completas no usadas al entrenar | Split por campeonatos. #11 declara exploratoria la reevaluación del test histórico | Nueva evaluación independiente si se usaron esos resultados para elegir cambios; registrar resultado aunque sea negativo |
| RF11 | Recorrido verde-rojo y detalle de eventos | Replay integrado; #10/#12 amplían detalles y debrief | Integrar cambios y mostrar predicción cuando esté disponible, con versión y contexto |

## No funcionales (PRD, páginas 2–3)

| Requisito | Evidencia disponible | Pendiente verificable |
| --- | --- | --- |
| Reproducibilidad | Dos corridas independientes de datos en macOS, mismo código/runtime, cuatro artefactos con hashes idénticos; entrenamiento offline versionado | Repetir ML definitivo; fijar dataset/configuración/runtimes y tolerancias si se admite variación entre plataformas |
| Trazabilidad | Registros fuente, hashes, versiones y evidencia del backend; detalles de eventos/maniobras | Llevar esa procedencia hasta cada predicción servida y revisión de la versión final |
| Variables comparables | Progreso/separación normalizados y variables relativas; ganancias en metros con definición explícita | Documentar qué sigue siendo absoluto y límites de comparación entre recorridos, clases y condiciones |
| Incertidumbre explícita | UI distingue estimación GPS, ausencias y fuentes; no inventa viento instrumental | Definir y verificar la medida de confianza, su interpretación y sus límites |
| Explicabilidad | Analítica auditable; pilotos con inputs y modelos versionados | El PRD pide comparar acciones y reconocer variables influyentes: no está resuelto por un MAE agregado |
| Rendimiento | 99 regatas: 49 min 35 s incluyendo verificadores; máximo observado 4,44 GiB RSS, Mac M2 Pro / 16 GiB. [Evidencia](../../deployment/evidence-history.json) | Medir entrenamiento/serving del modelo definitivo y verificar la versión final integrada; no extrapolar esta medición a otras plataformas |
| Modularidad | Python de dominio, adaptadores y UI separados; estimador de viento separado del piloto | Contratos de modelo/features/inferencia que permitan reemplazar el modelo sin alterar cálculo náutico |

El PRD pide una medida/nivel de confianza y validación del estimador. No fija una
forma probabilística, un intervalo calibrado, un porcentaje mínimo de mejora del
modelo ni un umbral numérico de error angular. Las metas de `VALIDACION_POC.md`
son propuestas identificadas como tales, no nuevas obligaciones docentes.

La consigna de E3 agrega demostración de operación y observabilidad: estado de
salud/disponibilidad, versiones activas, errores/tiempos, recuperación y reversión.
Los puntos 2 y 3 agregaron empaquetado, salud, logs, métricas y recuperación
verificados. Sigue pendiente combinar las ramas publicadas con el punto 4 de
Joaquín y verificar el circuito de la versión final.

## Diferencias del estado actual, sin recortes implícitos

| Diferencia | Motivo que puede documentarse con la evidencia actual | Situación |
| --- | --- | --- |
| Piloto de ganancia aún sin comparación de acciones | Se construyó primero una prueba acotada con labels ya implementados; no hay acción explícita | Capacidad original pendiente en el punto 4; no se elimina del MVP ni se exige prueba causal como requisito nuevo |
| Primera ceñida y 30 s | Conserva el horizonte del backend y limita el piloto a un tramo conocido | Alcance del experimento documentado; confirmar alcance de la entrega |
| Dos regatas para abrir la app | Paquete pequeño permite corregir/reproducir el flujo | Muestra de corrección; no reemplaza las 50–100 regatas ni el dataset de entrenamiento |
| Revisión humana de maniobras | Complementa la detección automática y distingue candidatos de confirmaciones | Añadir revisión humana no elimina la detección automática; falta medir su calidad |
| Medida de confianza del viento sin validación suficiente | Hay procedencia/soporte/antigüedad; no se obtuvo evidencia suficiente de validación | Pendiente del punto 3, no retirado del alcance |
| Predictor todavía offline | Permite evaluar sin introducir predicciones no validadas en la UI | Falta serving, monitoreo y un flujo final único |

## Elementos que no son pendientes obligatorios del PRD

- Intensidad y estimaciones locales de viento son deseables condicionados a datos.
- Recomendaciones en tiempo real, navegación autónoma, ruta óptima, video, móvil,
  soporte universal de clases y procesamiento de todo TracTrac están fuera.
- No se exige una API de inferencia en vivo: el producto es de análisis
  retrospectivo. La modalidad de serving debe satisfacer el uso elegido.

El roadmap contempla entregar analítica descriptiva y documentar una hipótesis
predictiva no validada si el predictor no supera la referencia. Esa contingencia
debe explicarse junto con el estado real y el alcance aceptado; no permite afirmar
que un modelo es útil solo por estar entrenado.

## Dónde se resuelve lo pendiente

| Pendiente de esta matriz | Puntos de la lista de siete |
| --- | --- |
| Acceso/reproducción de la muestra objetivo, integración y artefacto único | 2 y 5 |
| Calidad de viento, confianza, validación de maniobras, rendimiento y trazabilidad | 3, con definiciones/resultados registrados en 7 |
| Modelo definitivo, acción/alternativas, evaluación independiente, entrenamiento y serving | 4 |
| Predicción visible junto con el contexto del replay y arranque completo | 4 y 5 |
| Versionado, despliegue, reversión, registros, salud y recuperación | 2, 3 y 4 |
| Decisiones adoptadas y descripción técnica del sistema integrado | 6 y 7 |

La revisión del punto 1 queda completada con esta asignación. Las tareas anteriores
siguen abiertas hasta tener implementación y evidencia; no se vuelven a contar
como cumplidas por aparecer en un documento.
