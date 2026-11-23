# Documentación — Entrega 2

> Para E3, consultar el [seguimiento de los siete puntos](../../docs/entrega3/README.md),
> el [índice de decisiones](../../docs/entrega3/decisiones.md) y los
> [insumos técnicos para el SRD](../../docs/entrega3/anexo-srd.md).
> El modelo nuevo de Joaquín y la integración final siguen pendientes de publicación.

> Actualización 10/11/2026: el flujo vigente de Melilla, sus métricas y comandos
> están en [Integración de puestos](INTEGRACION_PUESTOS.md). Este documento
> conserva el alcance y las decisiones de la POC anterior.

Sail-Data transforma telemetría histórica en una sesión de análisis de regatas.
La POC implementa procesamiento GPS, replay, controles del recorrido, comparación
de barcos y análisis descriptivo experimental sobre dos regatas Optimist.

## Documentos

| Documento | Contenido |
| --- | --- |
| [SRD](SRD_ENTREGA_2.md) | Arquitectura, stack, modelo de datos, persistencia, requisitos y límites de la versión |
| [Contratos de datos](CONTRATOS_DATOS.md) | Interfaces de procesamiento, sesión JSON y servidor; unidades, errores y compatibilidad |
| [Procesamiento y análisis](INTEGRACION_DATOS.md) | Muestreo y definiciones de ganancias, controles, giros y eje experimental |
| [Protocolo de validación](VALIDACION_POC.md) | Método de evaluación analítica, criterios propuestos y contingencias |
| [Evidencia de la POC](EVIDENCIA_POC.md) | Versiones evaluadas, resultados de pruebas, trazabilidad y reproducción |
| [Guía de ejecución](ARRANQUE_LIMPIO.md) | Instalación, obtención de dependencias, preparación de datos y verificaciones |
| [ADRs](adr/README.md) | Decisiones estructurales, alternativas y consecuencias |

## Revisión conjunta del equipo

La revisión entre Julia Pantin y Joaquín Tarasido debe concentrarse en estos
documentos, en este orden:

1. **SRD:** confirmar los límites de los módulos, el almacenamiento efectivo y
   la versión del pipeline que se integrará al código de entrega. Revisar los
   ADRs F001–F003 como justificación de esas decisiones.
2. **Contratos de datos:** confirmar entradas y salidas, IDs, unidades, reloj,
   valores ausentes y compatibilidad con el esquema del procesamiento definitivo.
3. **Procesamiento y análisis + protocolo de validación:** acordar la definición
   de ganancia y maniobra, el uso del análisis provisional, la referencia del
   viento y los umbrales antes de ejecutar la evaluación. Determinar cómo se
   cumple el primer predictor comprometido o cómo se trata su resultado negativo.
4. **Guía de ejecución + evidencia:** definir el acceso al dataset y reproducir
   el procedimiento en una segunda computadora, registrando el commit utilizado.

## Alcance acreditado y límites de entrega

La [evidencia](EVIDENCIA_POC.md) acredita el flujo GPS hasta la visualización y la
reproducción local de la sesión. La validación de dirección del viento, las
maniobras confirmadas y el predictor todavía no están acreditados. Los umbrales
del protocolo son propuestas, no resultados alcanzados ni criterios docentes.

La consigna de Entrega 2 requiere flujo real de punta a punta, resolución del
principal riesgo técnico, SRD, ADRs, CI, pruebas y ejecución local documentada
(p. 2). El roadmap aprobado incluye además una primera versión predictiva con
viento (p. 4). La exclusión del diseño ML detallado del SRD de E2 no elimina ese
compromiso. Un cambio de alcance debe revalidarse con la cátedra.

La presentación final también requiere README accesible, commit exacto integrado
a la rama principal, acceso docente al repositorio privado y video público de
5–12 minutos (consigna pp. 3–5). Esta edición documental no acredita por sí sola
el cumplimiento de esos requisitos.
