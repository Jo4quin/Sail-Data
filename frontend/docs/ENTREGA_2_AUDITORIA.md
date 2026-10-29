# Entrega 2: revisión de alcance y pendientes

Fecha de revisión: 28/10/2026. Este documento es un diagnóstico y una propuesta
de orden de trabajo; no modifica el PRD aprobado ni acredita tareas pendientes.

**Estado vigente:** ver [PLAN_ENTREGA_2.md](PLAN_ENTREGA_2.md). Después de publicar
`7f15ea5` se prepararon un [SRD](SRD_ENTREGA_2.md), contratos y ADRs para revisión
conjunta, y se corrigió localmente el formato que fallaba en Ruff. La rama actual
solo contiene el bloque inicial de `sail_data/`; el pipeline GPS de `c5cf97c`
usado por el front todavía debe integrarse. No confundir los 56 tests de esta
rama con la suite de ese snapshot posterior. Los hallazgos históricos de abajo
no acreditan cambios remotos ni cierre de entrega.

## Actualización del 29/10/2026: análisis descriptivo y controles

El front ahora muestra ganancias/pérdidas calculadas sobre las dos regatas,
candidatos de giro GPS y posiciones temporales de boyas, largada y llegada.
El nuevo módulo `frontend/scripts/analytics.py` opera después del backend de
Joaco, cuyos módulos siguen intactos. La definición de ganancia y sus filtros
están documentados en [el contrato actualizado](INTEGRACION_DATOS.md).

Hay 40.928 ventanas barco/instante de ganancia calculadas, 858 candidatos de
giro y 100 estimaciones de eje aceptadas entre 520 ventanas pierna/instante
con muestras. El eje tiene ambigüedad de 180° y **no valida la dirección del
viento**. Su dispersión no es confianza calibrada; faltan referencia independiente,
error angular y evaluación de utilidad. El predictor sigue pendiente.

Pasaron 20 pruebas locales y el build. Se verificaron 83.014 posiciones de barcos
y 10.494 referencias de posiciones de controles contra sus fuentes. Después del
pull, la rama de trabajo quedó en `6180b7a`; el snapshot GPS utilizado sigue siendo
`c5cf97c`. El front se recuperó de la copia de cambios de GitHub Desktop. No se
hicieron commits, push ni cambios de backend por parte del asistente.

Los paquetes 3 y 5 avanzan en su parte descriptiva; todavía requieren revisión de
dominio. No se consideran cerrados el riesgo del viento, el predictor, el SRD,
la distribución de datos, CI remoto ni la entrega final. Las secciones anteriores
al 29/10 se conservan como historial del diagnóstico.

## Actualización: conexión real del frontend

El 28/10/2026 se conectaron dos regatas del histórico local mediante el pipeline
sin modificar de `c5cf97c`, una salida `silver-partial-2-gps` y un adaptador en
`frontend/scripts/`. Race 6 y Junior R9 reúnen 124 barcos y 83.014 posiciones
para visualización, a partir de 137.636 observaciones conservadas. Julia eligió
mantener este subconjunto para la POC; no procesar las 100 regatas por ahora.

La interfaz abre esos datos automáticamente, permite reproducir y comparar barcos,
y distingue piernas confirmadas del registro GPS completo. Ganancias, viento,
maniobras, geometría de boyas y predictor siguen pendientes. Se conserva la demo
sintética como opción explícita. La integración no resuelve el riesgo del viento
ni acredita el flujo táctico completo del PRD.

El paquete 5 de la lista inferior queda cubierto **para recorrido, tiempo,
velocidad y piernas**; se incorporarán las ganancias cuando existan. Hay pruebas
locales de adaptador, contrato y navegador. Todavía falta integrar esas pruebas
al CI compartido y acordar distribución/versionado del dataset, SRD y cierre.
Ver [instrucciones actuales](../README.md) y [contrato](INTEGRACION_DATOS.md).

La revisión original de abajo se conserva como diagnóstico inicial; esta
actualización sustituye sus afirmaciones de que el front usa solo mocks o no
tiene adaptador/tests. Los otros faltantes no se consideran cerrados.

## Conclusión

Hay una base importante de ingeniería de datos: diagnóstico, limpieza, revisión
de GPS, asignación de piernas, persistencia en archivos y trazabilidad. Todavía
no se verifica el flujo táctico completo comprometido para la Entrega 2, ni que
el riesgo principal —la dirección del viento— esté resuelto.

La interfaz puede ser mínima. La prioridad es demostrar un caso completo con
datos reales, con una ejecución repetible, decisiones documentadas y evidencia
del riesgo técnico. Una demo sintética de pantallas no reemplaza esa prueba.

## Fuentes y límite de la revisión

- `Consigna de Trabajo Integrador .pdf`: Entrega 2, p. 2; Entrega 3, entregables
  comunes y commit de entrega, p. 3; ADRs y criterios de evaluación, p. 4;
  privacidad del repositorio y acceso a videos, p. 5.
- `Entrega1_PRD_Roadmap_revisado_Google_Docs.pdf`: producto y componentes,
  pp. 1–2; criterios y riesgos, p. 3; Fase 0, POC y contingencias, p. 4.
- Observaciones docentes compartidas por Julia: métricas cuantitativas, alternativa
  si falla el viento, persistencia, automatización, cloud y monolito modular.
- Referencia local `origin/feat/preprocesamiento-datos`:
  `c5cf97cd9ee46fd5b7e0d2a5c66d3d36184b8a39`.
- Referencia local `origin/develop`:
  `6180b7a6a9e70bd5294514e45f6de6513f539e03`.
- `main` y referencia local `origin/main`:
  `353fe44f19ef72776deb4104d58652f46b243fb9` (primer commit).
- Archivos de trabajo locales `sail_poc/`, `docs/`, `tests/` y `frontend/`.
- Histórico local en `Downloads/tp_soft_poc/extras/dataset/tractrac_raw_optimist_history`:
  el archivo `races.csv` contiene 100 filas de regatas; se consultó su manifest.

**Actualidad remota no verificada:** el conector GitHub no encontró el repositorio
y la consulta Git por HTTPS no dispuso de autenticación. Las referencias `origin/*`
anteriores son las disponibles en la copia local; podrían existir cambios posteriores.
No se hicieron pull, merge, commit ni push. No se ejecutó en esta revisión la suite
del backend de Joaco ni se verificaron ejecuciones remotas de GitHub Actions.

## Tres líneas de trabajo que no se deben confundir

| Línea | Estado comprobable | Cómo usarla en la revisión |
| --- | --- | --- |
| `sail_data/` de Joaco, commit `c5cf97c` | Diagnóstico, limpieza, piernas y pipeline GPS `silver-partial-2-gps`; cuatro ADRs y tests Pytest | Base actual a considerar para la integración |
| `sail_poc/` de la sesión anterior | Experimento local con otra muestra de ocho regatas, un solo Optimist, SQLite y un predictor exploratorio que no superó su referencia | Antecedente independiente; no acredita el pipeline actual ni resultados sobre las 100 regatas |
| `frontend/` | Prototipo aislado con escenarios sintéticos, pantallas y contrato de importación inicial; build estático comprobado | Trabajo visual en curso; no está integrado a silver ni validado todavía en navegador |

El diagnóstico anterior de «solo una regata Optimist» describe la muestra vieja,
no el corpus actual. Tampoco corresponde trasladar sus errores de predicción ni
sus 10 pruebas a la implementación nueva.

## Qué pide cada fuente

| Exigencia | Fuente | Implicación para esta entrega |
| --- | --- | --- |
| Flujo principal de extremo a extremo con datos reales, aun reducido | Consigna p. 2, Entrega 2 | Una o pocas regatas pueden alcanzar para demostrar el recorrido técnico |
| Mayor riesgo técnico resuelto | Consigna p. 2; PRD pp. 3–4 | Hace falta evidencia de utilidad de la dirección del viento, o una revisión de alcance con la cátedra |
| Interfaz mínima o inexistente permitida | Consigna p. 2 | No es necesario terminar un producto web completo |
| Prácticas colaborativas, CI y testing operativos | Consigna p. 2 | Workflow y tests deben ejecutarse sobre el código que se entrega |
| Ejecución local simple y documentada | Consigna p. 2 | Otro integrante/docente debe conseguir el subconjunto y repetir el flujo |
| Mocks y simplificaciones identificados en README | Consigna p. 2 | Declarar la demo sintética, módulos pendientes y límites; no mostrarlos como evidencia real |
| SRD: arquitectura/patrón/diagrama, stack justificado, modelo de datos, contratos y estrategia de datos | Consigna p. 2 | Requiere un documento coherente con la implementación elegida |
| El SRD aún no incluye componentes ML, entrenamiento, serving y monitoreo | Consigna p. 2; ampliación en p. 3 | El diseño completo de ML se desarrolla para Entrega 3 |
| Primer predictor con dirección de viento y recorrido coloreado | Roadmap p. 4, Fase 1 | Compromiso propio para POC; la simplificación del SRD no lo elimina |
| Arquitectura justificada, persistencia, integración/despliegue automatizados y cloud readiness | Consigna p. 1; concreción del ciclo completo en Entrega 3 p. 3 | Diseñar estas bases ahora y demostrar automatización completa/readiness al cerrar el MVP; no dejar el diseño desacoplado de ese destino |
| Video de 5–12 minutos y enlace al commit en rama principal | Consigna pp. 3–4 | Son parte de la entrega, no tareas opcionales de presentación |

La consigna no exige React, FastAPI, PostgreSQL, Kubernetes, múltiples bases ni
microservicios. CSV/GZ y JSON sí son persistencia. Se debe justificar el modelo,
las claves, el acceso y sus límites; incorporar otro motor solo si resuelve una
necesidad concreta.

## Evidencia ya disponible

- `sail_data/diagnostics.py`: inspección por bloques de regata y perfiles de calidad.
- `sail_data/cleaning.py`: orden temporal, huecos y reconstrucción de velocidades.
- `sail_data/gps.py`: diagnóstico de desplazamientos y revisión de saltos aislados.
- `sail_data/legs.py`: asignación de piernas con pasos consecutivos confirmados.
- `sail_data/pipeline.py:180`: ejecución integrada, CSV/GZ de conservados y
  excluidos, informe y hashes. El esquema activo se declara en las líneas 224–225.
- `docs/adr/0001...0004`: alternativas y decisiones de procesamiento; la regla
  de mediana de flota del ADR 0002 fue sustituida por el ADR 0004.
- `tests/test_cleaning.py`, `test_diagnostics.py`, `test_legs.py`, `test_gps.py`
  y `test_pipeline.py`: existen pruebas, incluidas integración y reproducibilidad.
- `.github/workflows/ci.yml` del commit `c5cf97c`: Pytest y Ruff sobre Python 3.12.

La presencia de pruebas/workflows no acredita por sí sola un resultado verde.
Los conteos de ensayos publicados en documentos históricos no equivalen a una
nueva ejecución de la versión actual.

## Diez paquetes de trabajo pendientes

Las prioridades indican orden de resolución, no una estimación de horas. Los
responsables son una propuesta de reparto para discutir entre Julia y Joaco.

| # | Prioridad y trabajo | Evidencia del faltante | Criterio de cierre | Reparto propuesto |
| --- | --- | --- | --- | --- |
| 1 | P0 — Fijar la base de entrega y un subconjunto reproducible | `c5cf97c` agrega pipeline/GPS respecto de `develop`; archivos locales viejos y nuevos sin commit. `docs/dataset.md:97` deja pendiente el acceso a datos; líneas 110–114 referencian scripts ausentes del árbol revisado | Elegir base, forma de obtener datos, versión y checksums. Un compañero reproduce una o pocas regatas con los recursos realmente entregados. Incluir scripts si la extracción es parte de la promesa, o declarar comienzo en paquete predescargado | Ambos; Joaco para datos |
| 2 | P0 — Resolver y documentar la validación del viento | Backend actual sin estimador. PRD exige dirección; el eje de la POC anterior es ambiguo en 180° y no está validado | Selección de regatas aptas, referencia o protocolo defendible, error angular, cobertura, abstención y umbral de utilidad. Si no se alcanza, revisar alcance con cátedra antes de afirmar POC completa | Joaco + revisión de dominio del equipo |
| 3 | P0 — Completar el mínimo analítico comprometido | `docs/pipeline.md:118` deja geometría/progreso/ganancias/maniobras pendientes; README:87 declara que no calcula ganancias tácticas | Definir y generar progreso relativo, ventanas de ganancia/pérdida y candidatos/maniobras con límites explícitos, trazables a posiciones reales. Mostrar un ejemplo verificable por pierna | Joaco; Julia consume resultados |
| 4 | P0 — Primer predictor o cambio de alcance validado | Roadmap Fase 1 exige predictor con viento; el backend nuevo no lo contiene | Prototipo acotado y referencia simple, prueba en regatas no usadas para entrenar, entradas disponibles en el instante de decisión. No usar como input datos futuros de la silver retrospectiva. Si se difiere, documentar y revalidar el cambio | Ambos, foco analítico de Joaco |
| 5 | P1 — Conectar un único caso real al front | `frontend/src/demo.js` genera escenarios; falta el adaptador desde silver. El front actual no prueba extremo a extremo | Un contrato pequeño y estable, exportación de una regata real y pantalla de barco/recorrido/tiempo/velocidad/ganancias disponibles. Ausentes como null, sin inventar viento o maniobras | Julia + acuerdo de contrato con Joaco |
| 6 | P1 — Consolidar SRD de Entrega 2 | Hay documentación modular, pero no un SRD integrado en `c5cf97c`; `docs/SRD.md` local describe la POC anterior | Patrón y diagrama actuales, stack razonado, entidades y claves, esquema persistido, contratos, estrategia de datos y errores. Diseño completo de ML reservado para Entrega 3 | Julia propone; ambos revisan |
| 7 | P1 — Completar y alinear ADRs estructurales | Cuatro ADRs de procesamiento sí existen; arquitectura global, persistencia/intercambio con front y camino de ejecución aún no están unificados | Decisiones con contexto, alternativas, razones y consecuencias. Identificar decisiones sustituidas y no presentar SQLite de la POC vieja como elección ya integrada | Ambos |
| 8 | P1 — Verificar pruebas y CI de la versión final | Workflow presente, ejecución remota no verificada; el workflow local viejo usa unittest y el nuevo usa Pytest. Front sin suite todavía | Backend y contrato/frontend cubiertos por checks apropiados; integración real mínima; verificar que CI recolecta los tests correctos y corre sobre el commit seleccionado | Ambos |
| 9 | P1 — Probar arranque limpio y actualizar README | Instrucciones nuevas mayormente PowerShell; datasets externos sin ubicación acordada; front y backend desacoplados | Desde una copia limpia: prerequisitos, instalación, datos, pipeline y visualización con comandos concretos. Tabla de real/mock/pendiente, límites y arquitectura persistente. Decidir empaquetado/cloud ahora; no afirmar contenedor probado si no lo fue | Julia documenta; ambos prueban |
| 10 | P1 — Preparar evidencia y cierre de entrega | No se encontró evidencia de video/commit final; main local sigue en el primer commit | Video público de 5–12 min, demo funcional real, explicación de decisiones y observaciones docentes atendidas; cambios revisados e integrados a main, SHA exacto y URL informados. Verificar acceso del equipo docente al repositorio privado | Ambos |

### Precaución técnica concreta para el predictor

`docs/pipeline.md:87` declara que la asignación de piernas y la revisión GPS son
retrospectivas. Se usa el paso por un control posterior y, para ciertas correcciones,
puntos futuros y cuantiles del barco-regata completo. Por eso una separación por
regata en entrenamiento/prueba no basta para volver causales las variables.
Antes de entrenar, definir qué información existiría en el instante de decisión;
separar esa construcción de las etiquetas/descripciones que sí miran el futuro.

## Orden recomendado: de a pasos

### Paso 1 — Acordar el caso único y sus entradas/salidas

Una regata Optimist apta, un barco seleccionado, su recorrido y ventanas relativas.
Fijar el commit base de Joaco y cómo consigue los datos quien corrige. Escribir
qué produce el backend y qué consume el front. No ampliar pantallas todavía.

Entregable de este paso: alcance de una página, esquema JSON/tabla de intercambio
y un ejemplo real mínimo. Todavía no equivale a aprobar el viento o el predictor.

### Paso 2 — Cerrar el riesgo y el tramo analítico

Validar recorrido y dirección del viento; construir las variables e indicadores
necesarios para ese caso. Implementar el primer predictor comprometido o tramitar
la revisión de alcance. Registrar resultados negativos como tales.

### Paso 3 — Mostrar el recorrido técnico completo

Conectar el caso real al front mínimo; ejecutar desde entrada hasta visualización
y resultados. Mocks explícitos para componentes accesorios. La demo sintética
puede seguir sirviendo para diseño, sin presentarse como evidencia analítica.

### Paso 4 — Cerrar documentación y evidencia

Actualizar SRD/ADRs/README con lo construido; correr checks; comprobar arranque
desde una copia limpia; grabar el video y acordar el commit de main de la entrega.
La integración final no debe borrar ni mezclar silenciosamente las líneas viejas.

## Qué se puede posponer a Entrega 3

- Experiencia completa de producto, catálogo avanzado, filtros extensos y pulido
  de todas las vistas. Para Entrega 2 alcanza la interfaz del caso elegido.
- Robustecimiento y escalamiento del análisis a toda la muestra. Ya tener 100
  regatas no obliga a procesarlas todas para demostrar el flujo de la POC.
- Pipeline completo de actualización/serving/monitoreo de modelos y su diseño
  completo en el SRD; observar el sistema y operar el MVP con evidencia.
- Automatización completa del ciclo de vida y readiness cloud demostrable del MVP.
  Las decisiones de arquitectura, persistencia y empaquetado deben anticiparlo.
- Viento local/intensidad, mejoras deseables del PRD. No se vuelven bloqueantes
  porque el prototipo de pantalla tenga espacio para mostrarlas.

No posponer en silencio el primer predictor con viento: está en el roadmap de
Entrega 2. No sustituir la validación del viento por una interfaz que dibuje flechas.

## Alcance mínimo recomendado para el front de Julia

Ahora: seleccionar regata/barco, visualizar GPS real, controlar el tiempo, ver
velocidad y calidad, colorear ganancias cuando el backend las entregue y abrir
un tramo con su contexto. Un archivo de intercambio local alcanza para empezar;
no es obligatorio crear una API HTTP solo por tener una página web.

Después: biblioteca completa, comparación avanzada, informes y refinamiento visual.
Las referencias SailViewer/Vakaros ayudan a organizar las vistas, pero no agregan
requisitos a la consigna ni habilitan simular resultados como si fueran reales.
