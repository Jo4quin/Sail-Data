# Entrega 3: seguimiento de los siete puntos

Auditoría iniciada el 21/11/2026, actualizada el 23/11/2026.
Esta lista conserva el orden acordado por Joaquín y
Julia. Es un registro de evidencia y trabajo pendiente; no declara terminada la
entrega ni aprueba cambios de alcance.

## Lista para ir cerrando de a un punto

- [x] **1. Revisar el PRD y explicar la evolución:** matriz y registro de cambios
  documentados. Los requisitos faltantes conservan su estado pendiente.
- [ ] **2. Ciclo de vida y preparación cloud:** empaquetado y ensayo local
  verificados también en CI Linux; integración con predictor probada localmente,
  nuevos checks remotos pendientes.
- [ ] **3. Requisitos no funcionales, observabilidad y operación:** diagnóstico HTTP
  y respaldo implementados, escala de 99 regatas medida; validación náutica y
  evaluación predictiva independiente pendientes; monitoreo del PR #17 integrado.
- [ ] **4. Entrenamiento reproducible, actualización y serving del modelo.**
- [ ] **5. Arranque local:** guía unificada y clon nuevo descriptivo verificados;
  predictor integrado y probado en Docker/Chrome; falta validar el commit final
  en otra computadora.
- [ ] **6. ADRs:** evolución y trazabilidad del sistema descriptivo documentadas;
  implementación ML publicada localizada; falta consolidar sus decisiones formales.
- [ ] **7. SRD:** anexo técnico preparado para el documento de Joaquín;
  ML publicado incorporado al anexo, consolidación final pendiente.

El cierre del punto 1 es documental: se revisaron todos los requisitos y se
explicaron las decisiones existentes. No significa que todos esos requisitos
ya estén implementados. Los cambios técnicos tienen sus fuentes; los alcances
limitados de los pilotos y los faltantes no se convierten en recortes del MVP.

La infraestructura del punto 2 pasó CI. La operación y medición del punto 3
ya tienen evidencia. Joaquín publicó su integración en #17 y se probó su combinación
con Docker/observabilidad. Las dependencias
se conservan explícitas, sin marcar completos los puntos que aún las tienen.

## Versiones revisadas

| Parte | Versión publicada | Situación al revisar |
| --- | --- | --- |
| Aplicación en `main` | `0aa1605967ed6de5ac7c1d493d76cfa04fade21f` | PR #9 y, desde el 22/11, #11/#12/#14 integrados; #10/#13 están en `develop` |
| Resumen y maniobras | [PR #10](https://github.com/Jo4quin/Sail-Data/pull/10), `c1ba2a6` | Integrado en `develop` el 21/11/2026 |
| Predictor | [PR #11](https://github.com/Jo4quin/Sail-Data/pull/11), `436a07e` | Integrado en `main` el 22/11/2026 |
| Mapa y debrief | [PR #12](https://github.com/Jo4quin/Sail-Data/pull/12), `d669972` | Integrado en `main` el 22/11/2026 |
| Reproducción | [PR #13](https://github.com/Jo4quin/Sail-Data/pull/13), `ca84dfd` | Integrado en `develop` (`058218a`) el 21/11/2026 |
| Muestra de datos | [PR #14](https://github.com/Jo4quin/Sail-Data/pull/14), `c27f606` | Integrado en `main` el 22/11/2026 |
| Ciclo de vida | [PR #15](https://github.com/Jo4quin/Sail-Data/pull/15); corrección local `826d4a4` | Dos errores corregidos; predictor incluido y probado; requiere push y nuevos checks |
| Operación y diagnóstico | [PR #16](https://github.com/Jo4quin/Sail-Data/pull/16); integración local `fca3f6a` | Conflictos resueltos localmente; Docker real y navegador aprobados |
| Predictor y replay integrados | [PR #17](https://github.com/Jo4quin/Sail-Data/pull/17), `28e6218` | Publicado en `develop`; incorporado sin cambiar modelo/features/reglas |

Los cambios están repartidos entre `main`, `develop` y las ramas pendientes;
el commit `fca3f6a` ya prueba su combinación con dos regatas reales y conserva
[la evidencia](../../deployment/evidence-predictor-operations.json). Falta publicar
las correcciones, pasar CI y acordar el commit final de entrega.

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

**Estado: empaquetado, ensayo local y CI Linux verificados; integración completa pendiente.**

- [x] Identificar CI de calidad, backend, adaptadores y navegador, con trabajo de
  Windows; el PR #11 agrega pruebas del piloto.
- [x] Ejecutar preparación de entradas, análisis, build y verificadores del #13.
- [ ] Integrar los PR y fijar un artefacto de entrega versionado.
- [x] Empaquetar preparación y servicio, parametrizar datos/revisiones, host y
  puerto, conservando el arranque local y las reglas del dominio.
- [x] Automatizar build, despliegue de prueba, salud, fallo de datos, persistencia,
  reversión y apagado. Conservar evidencia y comandos de operación.
- [x] Ejecutar el workflow nuevo en GitHub tras el push y conservar el resultado
  Linux amd64 y la identificación de imágenes/artefactos exportados. Se descargó
  y verificó el archivo de evidencia; la ejecución local usa Linux arm64.
- [ ] Repetir el circuito sobre el producto integrado, incluido serving del modelo
  cuando esté listo. No se requiere dejar un servicio permanentemente hosteado.

La [guía de despliegue](../../deployment/README.md) extiende el #13 con Docker y
Compose; el [ADR F005](../../frontend/docs/adr/F005-contenedores-y-despliegue-privado.md)
registra el diseño. Los datos se preparan desde el ZIP, se sirven en solo lectura
y las revisiones persisten aparte. El puerto del host sigue en `127.0.0.1`; en una
VM se accede por SSH. No se habilitó un servicio público ni se cambió el origen
permitido de las revisiones. El workflow pasó en un runner Linux de GitHub; la
[evidencia remota](../../deployment/evidence-ci.json) registra el commit exacto,
la ejecución y los artefactos. Usa entradas sintéticas, sin afirmar validación
náutica o entrenamiento del modelo.

Ensayo local completado: dos regatas, 30.072 puntos, 19.484 ganancias, 747 cuadros
de viento; persistencia y reversión verificadas, junto con el flujo real en Chrome.
Las imágenes se exportaron y volvieron a cargar correctamente. La
[evidencia del punto 2](../../deployment/evidence-local.json) fija commit, IDs y
plataforma. No se marca el punto entero hasta completar los pendientes anteriores.

## 3. Verificar los no funcionales, observar y operar

**Estado: diagnóstico, recuperación, medición del histórico y auditoría técnica
completados; validación náutica y evaluación predictiva independiente pendientes; monitoreo del PR #17 integrado.**

- [x] Registrar criterios originales y evidencia disponible en la matriz.
- [x] Documentar el [respaldo observable y el protocolo de revisión](no-funcionales.md),
  distinguiendo apoyo nuevo de evidencia conservada. Preparar una auditoría por
  regata y casos trazables; no asignar probabilidades ni niveles de confianza validados.
- [x] Verificar integridad de datos, repetición local y ausencia de resultados
  inventados para las regatas del ensayo.
- [ ] Definir y verificar la medida de confianza del viento y ejecutar su
  protocolo de validación. Registrar qué significa y qué evidencia la sostiene;
  los conteos y la antigüedad no demuestran por sí solos exactitud física.
- [x] Medir tiempo y memoria: 99 regatas de 22 campeonatos, sin cachés previas;
  49 min 35 s y máximo observado de 4,44 GiB RSS del árbol de procesos.
  [Equipo, etapas, verificaciones y límites](../../deployment/evidence-history.json).
- [x] Auditar 89 regatas analizadas y conservar los diez casos GPS con motivo.
  Repetir Melilla a resolución completa: 101.877 filas clasificadas coinciden con
  los tipos revisados, sin transiciones internas. No prueba exactitud angular.
- [x] Completar la [revisión técnica de 12 casos de viento](revision-viento.md):
  contexto anterior/posterior, calibración conservada y apoyo por bordada. Se
  explicaron cambios de referencia y se detectaron pasos previos a la señal en
  Melilla Race 4. No se modificaron las reglas; Julia puede continuar esa revisión.
- [ ] Contrastar los pasos/señal de Race 4 con el proveedor: la consulta directa
  respondió 401. La precisión física del viento y su confianza siguen sin validar
  porque no hay una referencia independiente disponible.
- [x] Agregar salud, versión de código/generación, IDs de solicitud, registros
  de errores/duración y contadores/memoria del proceso HTTP. Estado ML explícito:
  `not_integrated`, sin inventar disponibilidad ni métricas del modelo.
- [x] Documentar diagnóstico, reinicio/reversión y respaldo/restauración de
  revisiones en un directorio nuevo, con verificación de hashes.
- [x] Probar catálogo inválido, registros/contadores del fallo, recuperación y
  lectura de una revisión restaurada desde su respaldo.
- [ ] Extender disponibilidad, errores, versiones y calidad al serving del
  modelo definitivo; probar ausencia/incompatibilidad cuando exista su contrato.

**Observar** significa poder saber qué versión corre, si responde, qué falló y
con qué frecuencia/latencia. **Operar** significa poder arrancar, detener,
actualizar, recuperar y revertir usando un procedimiento probado. Los reportes
batch aportan trazabilidad de preparación; el
[procedimiento operativo](../../deployment/OPERACION.md) agrega diagnóstico y
recuperación del servicio y las revisiones. No acredita los pendientes científicos.

El [ensayo operativo](../../deployment/evidence-operations.json) pasó con las dos
regatas reales y el commit limpio `1ed2728`; los cuatro archivos de análisis
mantienen los mismos hashes que en el punto 2. La versión publicada `89fb3eb` pasó
[CI](https://github.com/Jo4quin/Sail-Data/actions/runs/44962395526) y el
[ensayo de contenedor Linux](https://github.com/Jo4quin/Sail-Data/actions/runs/44962395537).
El diagnóstico ya está publicado en `db63863`; la evidencia del histórico y la
revisión de viento se agregan después. La prueba de escala tuvo commit limpio
`f608fda`, entradas verificadas y ambas verificaciones completas. Los detalles
están en [rendimiento y respaldo del viento](no-funcionales.md).

## 4. Pipeline reproducible de ML, actualización y serving

**Estado: implementación de Joaquín publicada en #17 e integrada; evaluación
confirmatoria y cierre del alcance pendientes.**

- [x] Incorporar `28e6218`: inferencia batch de Ridge, publicación versionada,
  actualización condicionada a datos nuevos, monitoreo y consumo por replay.
- [x] Preservar íntegros `sail_data`, `experiments/predictor` y `frontend/src`
  respecto de esa versión; no reemplazar el modelo ni sus reglas.
- [x] Empaquetar dependencias, fuentes y artefactos; hacer obligatoria la
  actualización del predictor al preparar una entrega y permitir reintento.
- [x] Probar API, versión, cobertura, monitoreo y una estimación real en Chrome.
  Dos regatas publican 2.843 ventanas. Pasaron seis pruebas específicas de ML.
- [x] Verificar el mecanismo publicado de promoción: validación elige la variante;
  se exigen cinco regatas utilizables de dos campeonatos nuevos posteriores, y
  el candidato debe reducir MAE por regata frente al activo y las referencias.
- [ ] Completar acceso reproducible al histórico de entrenamiento y repetirlo con
  la configuración documentada; la muestra de dos regatas no reproduce el fit.
- [ ] Evaluar generalización en campeonatos nuevos. El MAE operativo del replay
  puede incluir entrenamiento y no equivale a esa evaluación.
- [ ] Acordar la entrada de acción y comparación de alternativas del PRD 3.5,
  o documentar expresamente el cambio de alcance. No inferir causalidad del residuo.
- [ ] Consolidar ADR/SRD y verificar la reversión del estado/modelo ante una
  actualización real; no confundir rollback de datos con evaluación de calidad ML.

La [guía del predictor](../../experiments/predictor/README.md) explica objetivo,
features, particiones, artefactos y comandos. El modelo actualmente publicado
sigue siendo Ridge; no se encontró un artefacto de árboles. El serving es batch
con JSON servido por Node: no requiere contratar una API ni un servidor Python
permanente. La [integración](../../deployment/README.md) conserva ese diseño.

## 5. Documentar y verificar el arranque local completo

**Estado: guía unificada, clon descriptivo e integración con ML probados; falta
la verificación final remota/en otra computadora.**

- [x] Reunir la reproducción del #13 con la muestra incluida por Joaquín en #14,
  conservando el ZIP y su checksum originales.
- [x] Unificar instrucciones de Windows/macOS/Linux, preparación, apertura,
  reanudación, puertos y diagnóstico en una [guía](../../frontend/docs/ARRANQUE_LIMPIO.md).
- [x] Probar el commit `093fe29` en un clon Git independiente (`--no-local`), con
  `.venv` y dependencias Node nuevos, sin copiar sesiones, cachés de análisis ni
  revisiones. Se usó el Chrome ya instalado en esta computadora.
- [x] Preparar las dos regatas, pasar ambos verificadores, construir el frontend
  y comprobar navegador, resumen, maniobras y persistencia de una revisión.
  La prueba eliminó únicamente su revisión temporal.
- [x] Repetir el cálculo en otra salida nueva: cuatro artefactos con hashes
  idénticos en el mismo entorno y ambos verificadores nuevamente aprobados.
- [x] Agregar workflow de reproducción real Ubuntu/Windows con artefactos de
  evidencia. Su ejecución remota queda pendiente del push/PR; no se declara verde.
- [x] Incorporar instalación/configuración del predictor publicado en #17 y
  probar el flujo integrado con dos regatas en Docker y Chrome.
- [ ] Ejecutar el flujo completo en otra computadora y desde el commit final;
  registrar comandos, versiones, resultados y limitaciones.

El ensayo del clon produjo 30.072 puntos, 19.484 ganancias, 747 cuadros de viento,
1.770 candidatos a maniobra y 447 pasos de control; ambos casos tienen análisis.
Los tiempos de preparación excluyen instalación, verificadores y navegador.
La [evidencia de arranque](evidencia-arranque.md) distingue este clon del worktree
usado anteriormente y del ensayo Windows del #13. La evidencia integrada con
modelo se conserva por separado en deployment.

## 6. Actualizar ADRs junto con el código

**Estado: decisiones descriptivas/operativas enlazadas; implementación ML
publicada localizada, consolidación formal pendiente.**

- [x] Revisar y enlazar los 17 ADRs del dominio con implementación y pruebas,
  conservando las decisiones de Joaquín y las sustituciones explícitas.
- [x] Anotar la evolución real de F001–F004: adaptador vigente, catálogo y
  generaciones, revisión humana, reproducción y muestra incluida del #14.
- [x] Registrar empaquetado/despliegue, persistencia, acceso y observabilidad en
  F005/F006, con evidencia local/CI y límites.
- [x] Entregar el [índice de decisiones y pruebas](decisiones.md).
- [ ] Revisar primero los ADRs que publique Joaquín para selección del modelo,
  contrato/modalidad de serving, versionado/promoción/reversión y monitoreo.
- [ ] Completar sus enlaces a implementación, pruebas y evidencia integrada.

No se creó un ADR de modelo ficticio ni se reservaron números que puedan
colisionar con los ADRs de Joaquín. No se modificaron viento, selección de rivales,
puestos, ganancias ni detección de maniobras.

## 7. Completar el SRD con ML, serving y monitoreo

**Estado: anexo técnico preparado; consolidación con el SRD de Joaquín pendiente.**

- [x] Preparar [insumos técnicos para el SRD](anexo-srd.md) sin sobrescribir el
  documento E2 ni reemplazar el que Joaquín estaba preparando.
- [x] Vincular matriz del PRD, evolución y pendientes sin aprobar recortes implícitos.
- [x] Documentar arquitectura descriptiva, datos, publicación, interfaces, revisión
  humana, configuración, despliegue, observabilidad y recuperación implementados.
- [x] Describir el piloto como antecedente e incorporar el serving, actualización
  y monitoreo efectivamente publicados en #17.
- [x] Precisar qué evidencia del punto 4 se debe incorporar: datos, entrenamiento,
  evaluación, artefacto, compatibilidad, serving, actualización y monitoreo.
- [x] Enlazar instrucciones y evidencia de los ensayos ya ejecutados.
- [ ] Consolidar este contenido con el SRD/ADRs de Joaquín, usando los contratos
  del #17 y la evidencia integrada.
- [ ] Registrar la ejecución del sistema completo y dejar una única referencia
  vigente al SRD, correspondiente al commit de entrega.

## Cómo avanzar y tachar

El bloque técnico del punto 3 y la preparación independiente de 5–7 están hechos.
El predictor ya está publicado e integrado sin duplicar su implementación.
Permanecen abiertas la validación náutica/confianza, la evaluación confirmatoria
y la consolidación de entrega. Publicar las correcciones de #15/#16 y esta rama
permite ejecutar los checks sobre el código combinado.

Después del push: revisar primero su diff y documentación, integrar los cambios
compatibles, fijar un commit y ejecutar arranque, pruebas de inferencia y operación.
Los puntos completos se marcan al contar con esa evidencia, no sumando checks de
ramas diferentes. La rama documental se mantiene separada durante esta revisión.
