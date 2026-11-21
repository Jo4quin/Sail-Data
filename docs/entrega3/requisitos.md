# PRD original: trazabilidad y diferencias para Entrega 3

Fecha: 21/11/2026. Fuente: `Entrega1_PRD_Roadmap_revisado_Google_Docs.pdf`,
cuatro páginas, equipo Joaquín Tarasido y Julia Pantin; fecha impresa 15/09/2026.
Se leyó el texto y se inspeccionaron visualmente las tablas de alcance/RNF.
El archivo original permanece en Descargas; no se publica otra copia del PRD.

Esta matriz distingue implementación, evidencia y aceptación de alcance.
«En PR» significa que el código todavía no está integrado en `main`.
Versiones y tareas: [seguimiento de los siete puntos](README.md).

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
| RF08 | Dirección del viento con confianza | Estimador separado, INS/AVG, fuente/soporte/antigüedad; verificadas 747 salidas del backend | Validación de dirección y definición/evaluación de confianza. Soporte y edad no acreditan calibración |
| RF09 | Predictor que use viento como estado | #11: Ridge GPS y GPS+viento, referencia VMG; entrenamiento offline | Ubicar árboles, acordar modelo/alcance, integrar inferencia. PRD 3.5 también pide estado+acción y comparación de acciones, ausentes del piloto |
| RF10 | Evaluación sobre regatas completas no usadas al entrenar | Split por campeonatos. #11 declara exploratoria la reevaluación del test histórico | Nueva evaluación independiente si se usaron esos resultados para elegir cambios; registrar resultado aunque sea negativo |
| RF11 | Recorrido verde-rojo y detalle de eventos | Replay integrado; #10/#12 amplían detalles y debrief | Integrar cambios y mostrar predicción cuando esté disponible, con versión y contexto |

## No funcionales (PRD, páginas 2–3)

| Requisito | Evidencia disponible | Pendiente verificable |
| --- | --- | --- |
| Reproducibilidad | Dos corridas independientes de datos en macOS, mismo código/runtime, cuatro artefactos con hashes idénticos; entrenamiento offline versionado | Repetir ML definitivo; fijar dataset/configuración/runtimes y tolerancias si se admite variación entre plataformas |
| Trazabilidad | Registros fuente, hashes, versiones y evidencia del backend; detalles de eventos/maniobras | Llevar esa procedencia hasta cada predicción servida y revisión de la versión final |
| Variables comparables | Progreso/separación normalizados y variables relativas; ganancias en metros con definición explícita | Documentar qué sigue siendo absoluto y límites de comparación entre recorridos, clases y condiciones |
| Incertidumbre explícita | UI distingue estimación GPS, ausencias y fuentes; no inventa viento instrumental | Calibrar/validar la confianza requerida o documentar el recorte acordado |
| Explicabilidad | Analítica auditable; pilotos con inputs y modelos versionados | El PRD pide comparar acciones y reconocer variables influyentes: no está resuelto por un MAE agregado |
| Rendimiento | En esta Mac, ~60 s sumando tres etapas de preparación de dos regatas; carga por regata | Medir tiempo/memoria de la muestra objetivo y documentar máquina, denominadores y límites |
| Modularidad | Python de dominio, adaptadores y UI separados; estimador de viento separado del piloto | Contratos de modelo/features/inferencia que permitan reemplazar el modelo sin alterar cálculo náutico |

La consigna de E3 agrega demostración de operación y observabilidad: estado de
salud/disponibilidad, versiones activas, errores/tiempos, recuperación y reversión.
No se encontró implementado el circuito completo en las ramas revisadas.

## Diferencias que el equipo debe acordar

| Diferencia | Motivo que puede documentarse con la evidencia actual | Situación |
| --- | --- | --- |
| Predictor de ganancia en lugar de comparación de acciones | Se construyó primero una prueba acotada con labels ya implementados; no hay acción explícita ni contrafactual | Recorte aún no aprobado; no atribuirle esa decisión a Joaquín ni a la cátedra |
| Primera ceñida y 30 s | Conserva el horizonte del backend y limita el piloto a un tramo conocido | Alcance del experimento documentado; confirmar alcance de la entrega |
| Dos regatas para abrir la app | Paquete pequeño permite corregir/reproducir el flujo | Muestra de corrección; no reemplaza las 50–100 regatas ni el dataset de entrenamiento |
| Revisión humana de maniobras | Detectores GPS generan candidatos; no hay validación independiente completa | Implementado y explícito; falta medir calidad y acordar suficiencia |
| Confianza del viento sin calibrar | Hay procedencia/soporte/antigüedad; no se obtuvo evidencia de calibración | Pendiente de validación o de recorte expresamente aceptado |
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
