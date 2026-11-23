# Entrega 3: seguimiento de los siete puntos

Auditoría iniciada el 21/11/2026, actualizada el 23/11/2026.
Esta lista conserva el orden acordado por Joaquín y
Julia. Es un registro de evidencia y trabajo pendiente; no declara terminada la
entrega ni aprueba cambios de alcance.

## Lista para ir cerrando de a un punto

- [x] **1. Revisar el PRD y explicar la evolución:** matriz y registro de cambios
  documentados. Los requisitos faltantes conservan su estado pendiente.
- [ ] **2. Ciclo de vida y preparación cloud:** empaquetado y ensayo local
  verificados también en CI Linux; falta integración del producto completo.
- [ ] **3. Requisitos no funcionales, observabilidad y operación:** diagnóstico HTTP
  y respaldo implementados, escala de 99 regatas medida; validación náutica y
  monitoreo del modelo definitivo pendientes.
- [ ] **4. Entrenamiento reproducible, actualización y serving del modelo.**
- [ ] **5. Arranque local:** guía unificada y clon nuevo descriptivo verificados;
  integrar y probar el modelo cuando Joaquín lo publique.
- [ ] **6. ADRs:** evolución y trazabilidad del sistema descriptivo documentadas;
  decisiones del modelo pendientes de su publicación.
- [ ] **7. SRD:** anexo técnico preparado para el documento de Joaquín;
  consolidación y ML definitivo pendientes.

El cierre del punto 1 es documental: se revisaron todos los requisitos y se
explicaron las decisiones existentes. No significa que todos esos requisitos
ya estén implementados. Los cambios técnicos tienen sus fuentes; los alcances
limitados de los pilotos y los faltantes no se convierten en recortes del MVP.

La infraestructura del punto 2 pasó CI. La operación y medición del punto 3
ya tienen evidencia; se prepara el cierre documental mientras Joaquín publica
el modelo definitivo. Las dependencias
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
| Ciclo de vida | [PR #15](https://github.com/Jo4quin/Sail-Data/pull/15), `5b84b43` | Abierto; base corregida a `develop`, CI aprobado |
| Operación y diagnóstico | [PR #16](https://github.com/Jo4quin/Sail-Data/pull/16), publicado `db63863` | Abierto hacia `main`; el ensayo CI citado más abajo corresponde a `89fb3eb` |

Los cambios están repartidos entre `main`, `develop` y las ramas pendientes;
no constituyen todavía una versión única verificada del producto.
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
completados; validación náutica y monitoreo del modelo definitivo pendientes.**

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

**Estado: piloto offline publicado; Joaquín trabaja en la actualización del punto 4,
todavía sin push según confirmó Julia el 23/11/2026.**

No se reemplaza ni se duplica ese trabajo. Los pendientes siguientes describen
lo que aún no se pudo verificar en el repositorio, no lo que Joaquín tiene o no
tiene resuelto en su copia local. El cierre de 5–7 necesita revisar su publicación.

- [x] Revisar el #11: features desde GPS previo, partición por campeonatos,
  entrenamiento, evaluación, modelos JSON, dependencias y hashes.
- [x] Ejecutar sus 375 pruebas y verificar los hashes de los dos modelos JSON.
- [x] Buscar el modelo de árboles en todas las ramas remotas disponibles: no se
  encontró una implementación o artefacto identificable en esta revisión.
- [x] Confirmar con Joaquín dónde está la actualización: Julia informó el
  23/11 que todavía debe hacer el push.
- [ ] Revisar esa rama/commit y sus resultados cuando la publique. No reemplazarla
  ni seleccionar otro modelo en su nombre.
- [ ] Fijar el modelo candidato, su objetivo, alcance, features, semilla cuando
  corresponda, partición, dependencias y comparación de referencia.
- [ ] Cubrir la entrada de acción y comparación de alternativas del PRD 3.5,
  o registrar expresamente un cambio de alcance acordado. Comparar predicciones
  condicionadas a acciones no acredita por sí solo causalidad.
- [ ] Entregar el conjunto de entrenamiento o un acceso reproducible, con hashes,
  además de la muestra pequeña para abrir la app.
- [ ] Repetir entrenamiento con la misma configuración y verificar predicciones,
  métricas y artefactos según el criterio de reproducibilidad documentado.
- [ ] Definir aprobación/promoción, registro de versiones y reversión del modelo.
- [ ] Implementar inferencia y su consumo por la aplicación, con pruebas de
  contrato, faltantes y compatibilidad entre features y modelo.
- [ ] Conservar una evaluación final nueva si el test histórico ya se utilizó
  para elegir mejoras. La reevaluación publicada se declara exploratoria.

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

**Estado: guía unificada y clon independiente descriptivo verificados; falta ML.**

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
- [ ] Incorporar instalación/configuración del modelo y serving al arranque final,
  reutilizando primero lo que publique Joaquín.
- [ ] Ejecutar el flujo completo en otra computadora y desde el commit final;
  registrar comandos, versiones, resultados y limitaciones.

El ensayo del clon produjo 30.072 puntos, 19.484 ganancias, 747 cuadros de viento,
1.770 candidatos a maniobra y 447 pasos de control; ambos casos tienen análisis.
Los tiempos de preparación excluyen instalación, verificadores y navegador.
La [evidencia de arranque](evidencia-arranque.md) distingue este clon del worktree
usado anteriormente y del ensayo Windows del #13. Ninguno acredita el modelo
que Joaquín todavía no publicó.

## 6. Actualizar ADRs junto con el código

**Estado: decisiones descriptivas/operativas enlazadas; modelo pendiente de publicación.**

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
colisionar con su trabajo local. No se modificaron viento, selección de rivales,
puestos, ganancias ni detección de maniobras.

## 7. Completar el SRD con ML, serving y monitoreo

**Estado: anexo técnico preparado; consolidación con el SRD de Joaquín pendiente.**

- [x] Preparar [insumos técnicos para el SRD](anexo-srd.md) sin sobrescribir el
  documento E2 ni reemplazar el que Joaquín estaba preparando.
- [x] Vincular matriz del PRD, evolución y pendientes sin aprobar recortes implícitos.
- [x] Documentar arquitectura descriptiva, datos, publicación, interfaces, revisión
  humana, configuración, despliegue, observabilidad y recuperación implementados.
- [x] Describir el piloto ML publicado como antecedente, separado del modelo nuevo.
- [x] Precisar qué evidencia del punto 4 se debe incorporar: datos, entrenamiento,
  evaluación, artefacto, compatibilidad, serving, actualización y monitoreo.
- [x] Enlazar instrucciones y evidencia de los ensayos ya ejecutados.
- [ ] Consolidar este contenido con su SRD/ADRs cuando publique el punto 4,
  completando modelo y operación con los contratos reales.
- [ ] Registrar la ejecución del sistema completo y dejar una única referencia
  vigente al SRD, correspondiente al commit de entrega.

## Cómo avanzar y tachar

El bloque técnico del punto 3 y la preparación independiente de 5–7 están hechos.
Permanecen abiertas la validación náutica/confianza del viento y la integración
con el modelo. Julia confirmó el 23/11 que Joaquín todavía debía hacer ese push;
no se duplica su implementación para cerrar casillas.

Después del push: revisar primero su diff y documentación, integrar los cambios
compatibles, fijar un commit y ejecutar arranque, pruebas de inferencia y operación.
Los puntos completos se marcan al contar con esa evidencia, no sumando checks de
ramas diferentes. La rama documental se mantiene separada durante esta revisión.
