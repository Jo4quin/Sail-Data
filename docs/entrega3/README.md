# Entrega 3: seguimiento de los siete puntos

Auditoría del 21/11/2026. Esta lista conserva el orden acordado por Joaquín y
Julia. Es un registro de evidencia y trabajo pendiente; no declara terminada la
entrega ni aprueba cambios de alcance.

## Lista para ir cerrando de a un punto

- [x] **1. Revisar el PRD y explicar la evolución:** matriz y registro de cambios
  documentados. Los requisitos faltantes conservan su estado pendiente.
- [ ] **2. Ciclo de vida y preparación cloud:** empaquetado y ensayo local
  implementados; faltan CI remoto e integración del producto completo.
- [ ] **3. Requisitos no funcionales, observabilidad y operación.**
- [ ] **4. Entrenamiento reproducible, actualización y serving del modelo.**
- [ ] **5. Arranque local del sistema completo.**
- [ ] **6. ADRs de las decisiones de esta etapa.**
- [ ] **7. SRD con ML, serving y monitoreo.**

El cierre del punto 1 es documental: se revisaron todos los requisitos y se
explicaron las decisiones existentes. No significa que todos esos requisitos
ya estén implementados. Los cambios técnicos tienen sus fuentes; los alcances
limitados de los pilotos y los faltantes no se convierten en recortes del MVP.

La prioridad siguiente es el punto 2. Si necesita un componente aún no entregado
(por ejemplo el modelo definitivo), se avanza con lo independiente y se conserva
la dependencia explícita, sin marcar el punto completo.

## Versiones revisadas

| Parte | Versión publicada | Situación al revisar |
| --- | --- | --- |
| Aplicación integrada | `main` en `4e06e083c89ca798c7edb32d0c945efb70fcf276` | PR #9 integrado |
| Resumen y maniobras | [PR #10](https://github.com/Jo4quin/Sail-Data/pull/10), `c1ba2a6` | Abierto, hacia `develop` |
| Predictor | [PR #11](https://github.com/Jo4quin/Sail-Data/pull/11), `436a07e` | Abierto, hacia `main` |
| Mapa y debrief | [PR #12](https://github.com/Jo4quin/Sail-Data/pull/12), `d669972` | Abierto, hacia `main` |
| Reproducción | [PR #13](https://github.com/Jo4quin/Sail-Data/pull/13), `ca84dfd` | Borrador hacia `develop`; incluye #10 |
| Muestra de datos | [PR #14](https://github.com/Jo4quin/Sail-Data/pull/14), `c27f606` | Abierto, hacia `main` |

Los PR abiertos no constituyen todavía una versión integrada del producto.
Las pruebas individuales tampoco prueban su combinación. Antes de la entrega
hay que elegir un único commit y ejecutar sobre él el procedimiento final.

La [matriz del PRD](requisitos.md) identifica requisitos, evidencia y diferencias.
El [registro de evolución](cambios-prd.md) explica por qué se tomaron las decisiones
ya documentadas y proporciona un texto para incorporar al SRD.
La [revisión técnica](revision-prs.md) registra qué se probó y qué no.

## 1. Revisar el PRD original y justificar los cambios

**Estado: revisión documental completada el 21/11/2026.**

- [x] Localizar y leer el PRD/Roadmap de Entrega 1, de Joaquín y Julia.
- [x] Mapear sus once requisitos imprescindibles y siete no funcionales.
- [x] Identificar diferencias: predicción sin acción, primera ceñida a 30 s,
  muestra de corrección de dos regatas y validación pendiente del viento.
- [x] Explicar las decisiones existentes con sus ADRs/documentación, distinguiendo
  refinamientos técnicos, alcances de piloto y requisitos aún pendientes.
- [x] Mantener los imprescindibles originales mientras no exista un cambio de
  alcance acordado; no declarar recortes en nombre del equipo o la cátedra.
- [x] Asignar cada pendiente a los puntos de ejecución/verificación 2–7.
- [x] Preparar el texto de evolución para el SRD y el formato para documentar
  cualquier cambio de alcance que se acuerde después.

El PRD 3.5 propone relacionar estado **y acción** con ganancia futura y comparar
acciones. El piloto publicado predice ganancia, sin una entrada de acción ni una
comparación de alternativas. Esa capacidad sigue pendiente en el punto 4. El PRD
también pide una medida de confianza y validar el viento; definir y verificar esa
medida queda en el punto 3. No exige literalmente un intervalo probabilístico
calibrado: ese formato no se impone como requisito nuevo.

Si luego se decide retirar un imprescindible, se reabre su fila para registrar
el motivo, el impacto y quién lo acordó, además del tratamiento docente cuando
corresponda. La contingencia del PRD para un predictor sin mejora no equivale por
sí sola a una aceptación docente de la entrega final.

## 2. Completar el ciclo de vida y demostrar preparación cloud

**Estado: empaquetado y ensayo local implementados; CI remoto e integración pendientes.**

- [x] Identificar CI de calidad, backend, adaptadores y navegador, con trabajo de
  Windows; el PR #11 agrega pruebas del piloto.
- [x] Ejecutar preparación de entradas, análisis, build y verificadores del #13.
- [ ] Integrar los PR y fijar un artefacto de entrega versionado.
- [x] Empaquetar preparación y servicio, parametrizar datos/revisiones, host y
  puerto, conservando el arranque local y las reglas del dominio.
- [x] Automatizar build, despliegue de prueba, salud, fallo de datos, persistencia,
  reversión y apagado. Conservar evidencia y comandos de operación.
- [ ] Ejecutar el workflow nuevo en GitHub tras el push y conservar el resultado
  Linux amd64 y las imágenes exportadas; la ejecución local usa Linux arm64.
- [ ] Repetir el circuito sobre el producto integrado, incluido serving del modelo
  cuando esté listo. No se requiere dejar un servicio permanentemente hosteado.

La [guía de despliegue](../../deployment/README.md) extiende el #13 con Docker y
Compose; el [ADR F005](../../frontend/docs/adr/F005-contenedores-y-despliegue-privado.md)
registra el diseño. Los datos se preparan desde el ZIP, se sirven en solo lectura
y las revisiones persisten aparte. El puerto del host sigue en `127.0.0.1`; en una
VM se accede por SSH. No se habilitó un servicio público ni se cambió el origen
permitido de las revisiones. El workflow permite una demostración efímera en un
runner cloud de GitHub; hasta ejecutarlo no se declara evidencia remota.

Ensayo local completado: dos regatas, 30.072 puntos, 19.484 ganancias, 747 cuadros
de viento; persistencia y reversión verificadas, junto con el flujo real en Chrome.
Las imágenes se exportaron y volvieron a cargar correctamente. La
[evidencia del punto 2](../../deployment/evidence-local.json) fija commit, IDs y
plataforma. No se marca el punto entero hasta completar los pendientes anteriores.

## 3. Verificar los no funcionales, observar y operar

**Estado: evidencia parcial; operación y observabilidad pendientes.**

- [x] Registrar criterios originales y evidencia disponible en la matriz.
- [x] Verificar integridad de datos, repetición local y ausencia de resultados
  inventados para las regatas del ensayo.
- [ ] Definir y verificar la medida de confianza del viento y ejecutar su
  protocolo de validación. Registrar qué significa y qué evidencia la sostiene;
  los conteos y la antigüedad no demuestran por sí solos exactitud física.
- [ ] Medir tiempo y memoria con una muestra representativa de 50–100 regatas;
  los tiempos de dos regatas no acreditan esa capacidad.
- [ ] Agregar salud del proceso y disponibilidad de datos/modelo, errores y
  duración de solicitudes o trabajos, con versión de datos, código y modelo.
- [ ] Definir qué debe hacer el operador ante fallos: consultar registros,
  reintentar, restaurar datos/revisiones y volver a una versión anterior.
- [ ] Probar al menos un fallo de datos y un modelo ausente o incompatible;
  comprobar que el problema se detecte y la recuperación funcione.

**Observar** significa poder saber qué versión corre, si responde, qué falló y
con qué frecuencia/latencia. **Operar** significa poder arrancar, detener,
actualizar, recuperar y revertir usando un procedimiento probado. Los reportes
batch actuales aportan trazabilidad, pero no cubren todo ese circuito.

## 4. Pipeline reproducible de ML, actualización y serving

**Estado: gradient boosting integrado al replay. La evaluación con campeonatos nuevos sigue pendiente.**

- [x] Revisar el #11: features desde GPS previo, partición por campeonatos,
  entrenamiento, evaluación, modelos JSON, dependencias y hashes.
- [x] Ejecutar sus 375 pruebas y verificar los hashes de los dos modelos JSON.
- [x] Versionar el modelo de árboles evaluado y su informe histórico.
- [x] Fijar el modelo candidato, su objetivo, alcance, features, semilla cuando
  corresponda, partición, dependencias y comparación de referencia.
- [ ] Cubrir la entrada de acción y comparación de alternativas del PRD 3.5,
  o registrar expresamente un cambio de alcance acordado. Comparar predicciones
  condicionadas a acciones no acredita por sí solo causalidad.
- [ ] Entregar el conjunto de entrenamiento o un acceso reproducible, con hashes,
  además de la muestra pequeña para abrir la app.
- [ ] Repetir entrenamiento con la misma configuración y verificar predicciones,
  métricas y artefactos según el criterio de reproducibilidad documentado.
- [ ] Definir aprobación/promoción, registro de versiones y reversión del modelo.
- [x] Implementar inferencia y su consumo por la aplicación, con pruebas de
  contrato, faltantes y compatibilidad entre features y modelo.
- [ ] Conservar una evaluación final nueva si el test histórico ya se utilizó
  para elegir mejoras. La reevaluación publicada se declara exploratoria.

El modelo inicial con GPS y viento obtuvo 3,154 m de error medio absoluto por
regata en el test histórico. La publicación reutiliza las fuentes y sesiones
existentes y regenera las predicciones. Antes de reutilizar una publicación
verifica todos los archivos y vuelve a generarlos si faltan o si no coinciden
sus hashes. [Resultados históricos](../../experiments/predictor/results/README.md#gradient-boosting-con-gps-y-viento)

Un pipeline reproducible permite a otra persona obtener el modelo y su evaluación
partiendo de entradas y versiones identificadas; no basta con entregar un archivo
entrenado. **Serving** es usar ese modelo desde el producto para generar/entregar
predicciones. Como el producto es retrospectivo, puede ser inferencia batch
versionada consumida por el replay: no exige por definición una API en tiempo real
ni una arquitectura de microservicios. La elección sigue pendiente de acuerdo.

El paquete del #14 tiene dos campeonatos. `split_events` del #11 exige al menos
cinco y lo rechaza expresamente. Ese ZIP sirve para reproducir el análisis de la
POC; no reproduce por sí solo el entrenamiento publicado sobre 84 regatas.

## 5. Documentar y verificar el arranque local completo

**Estado: arranque descriptivo de dos regatas verificado en macOS; falta integrar ML.**

- [x] Verificar SHA-256 del ZIP del #14 y sus ocho entradas.
- [x] Ejecutar el #13 en un checkout limpio y aislado, con entorno Python y
  dependencias Node nuevos, sin copiar sesiones ni cachés anteriores.
- [x] Preparar dos regatas y comprobar navegador, resumen, maniobras y persistencia
  de una revisión. La prueba eliminó únicamente su propia revisión temporal.
- [x] Repetir el cálculo en una salida inexistente y comprobar los cuatro hashes
  de sesiones/maniobras: idénticos en este entorno.
- [ ] Unificar las guías de los #13/#14 sobre el commit integrado y una ubicación
  inequívoca del paquete.
- [ ] Incluir instalación/configuración del modelo y serving en el arranque final.
- [ ] Ejecutar ese flujo completo en otra computadora y desde un clon del commit
  final; registrar comandos, versiones, resultados y limitaciones.

Evidencia local: Python 3.12.16, Node 24.15.0, macOS ARM64; 30.072 puntos,
19.484 ganancias, 747 cuadros de viento. En la primera corrida, GPS/piernas,
flota y maniobras tomaron 6,26 s, 44,92 s y 8,74 s respectivamente. Son tiempos de
esas etapas; excluyen instalación, build, verificadores y navegador.

La copia de prueba fue un **worktree limpio**, con objetos Git compartidos y
archivos/runtime independientes. No se presenta como un clon remoto nuevo.
El ensayo de Windows del #13 tiene otros runtimes y archivos fuente con CRLF;
no se afirma identidad binaria entre Windows y macOS. La repetición local sí
conserva runtimes, bytes del código y hashes de los cuatro artefactos.

## 6. Actualizar ADRs junto con el código

**Estado: ADRs existentes; nuevas decisiones pendientes de adopción.**

- [x] Identificar ADRs de datos/viento/ganancia y F001–F004 de arquitectura local
  y paquete de reproducción (F004 está en #13).
- [ ] Registrar selección del modelo definitivo y evidencia de comparación.
- [ ] Registrar contrato y modalidad de serving, versionado/promoción/reversión.
- [ ] Registrar empaquetado/despliegue, persistencia, acceso y observabilidad.
- [ ] Vincular cada ADR con su implementación y pruebas. Una alternativa
  propuesta debe figurar como propuesta hasta que el equipo la elija.

Se conservan las decisiones náuticas de Joaquín; esta auditoría no cambia viento,
selección de rivales, puestos, ganancias ni detección de maniobras.

## 7. Completar el SRD con ML, serving y monitoreo

**Estado: SRD de E2 existente; SRD de E3 no localizado entre los PR publicados.**

- [ ] Incorporar matriz del PRD y recortes acordados.
- [ ] Documentar arquitectura real e interfaces: preparación, analítica,
  entrenamiento, inferencia, lectura por la web y persistencia de revisiones.
- [ ] Describir datos de ML, features/target, particiones, evaluación y límites;
  incluir el modelo de árboles cuando esté publicado y verificado.
- [ ] Especificar registro de modelos, promoción, compatibilidad, serving y
  comportamiento sin predicción.
- [ ] Especificar monitoreo operativo y de calidad del modelo, responsables,
  acciones de recuperación y verificación.
- [ ] Enlazar instrucciones de arranque, pruebas y evidencia del commit final.

Joaquín indicó que estaba trabajando en el SRD. Esta auditoría entrega insumos
para ese documento; no crea una segunda especificación que compita con él.

## Cómo avanzar y tachar

Se conserva el orden 1–7. La siguiente tarea es el punto 2: partir del trabajo
de reproducción del #13, preparar el empaquetado y automatizar su verificación.
Lo que dependa de integrar otros PR o del modelo definitivo queda identificado
y abierto hasta verificarlo; no bloquea las tareas independientes.

Al completar implementación y evidencia de un punto, se marca su casilla.
Los ADRs y el SRD reciben los cambios correspondientes durante el trabajo;
los puntos 6 y 7 cierran su revisión conjunta sobre la versión integrada.

La entrega se cierra con una ejecución de punta a punta del commit acordado y
evidencia por requisito, no sumando checks de ramas incompatibles.
