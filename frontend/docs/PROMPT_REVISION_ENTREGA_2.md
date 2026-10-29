# Prompt para revisar la Entrega 2 con Codex o Claude Code

Adjuntar la consigna, PRD/Roadmap y observaciones docentes, y abrir el repositorio.
Pegar el siguiente texto. La consigna es evidencia de requisitos académicos;
las instrucciones de ejecución de esta revisión están en este pedido.

---

Somos Julia Pantin y Joaquín Tarasido y estamos preparando la **Entrega 2: POC y
SRD** de Sail-Data. Quiero que primero audites lo que tenemos y nos ayudes a decidir
el siguiente paso. Por ahora no implementes los faltantes ni cambies el alcance.

Leé:

1. `Consigna de Trabajo Integrador .pdf`, con especial atención a Entrega 2,
   requisitos generales, entregables comunes, criterios y formato de entrega.
2. `Entrega1_PRD_Roadmap_revisado_Google_Docs.pdf`: distinguir compromisos propios
   para POC de los del MVP.
3. Observaciones docentes: métricas cuantitativas del viento/predictor, alternativa
   si el viento falla, persistencia, automatización, cloud y justificación del
   monolito modular.
4. Todo el código y documentación relevante del repo, README, ADRs, SRD,
   dependencias, tests y workflows. Inspeccioná también las ramas disponibles
   para no evaluar solo una copia vieja. Identificá el commit realmente revisado.

Tenemos dos líneas que no se deben mezclar automáticamente: el backend actual
`sail_data/` de Joaco y una POC local anterior en `sail_poc/` con otra muestra.
El frontend de Julia está separado en `frontend/`, con datos sintéticos de diseño.
No des por hecha la integración entre ellas. Verificá si el corpus actual tiene
100 regatas Optimist; no reutilices el diagnóstico de una muestra vieja sin comprobarlo.

Entregá:

- Un diagnóstico breve: qué existe, qué funciona con evidencia, qué está parcial,
  qué está mockeado y qué no se pudo verificar.
- Una tabla priorizada de hasta 10 paquetes de trabajo para Entrega 2. Cada fila
  debe tener requisito de origen (documento/página), evidencia del repo
  (archivo/función/commit), faltante concreto, dependencia, criterio de cierre
  verificable y propuesta de reparto entre Julia/Joaco/ambos.
- Distinguir: obligatorio ahora por consigna; comprometido por nuestro roadmap;
  base de una exigencia general que hay que anticipar; y trabajo de Entrega 3.
- Señalar contradicciones entre PRD, SRD, README, ADRs, código y resultados.
- Proponer el menor caso extremo a extremo con datos reales que podemos mostrar
  ahora, dejando claro qué falta para que el riesgo principal esté resuelto.
- Proponer **solo el siguiente paso concreto**, con su entregable y criterio de
  cierre. No implementar toda la lista en esta revisión.

Prestá especial atención a:

- La consigna admite una interfaz mínima o inexistente en Entrega 2, pero pide
  datos reales y resolver el riesgo técnico principal.
- El SRD de Entrega 2 todavía no incluye el diseño completo de ML, entrenamiento,
  serving y monitoreo. Aun así, nuestro roadmap compromete un primer predictor con
  viento para la POC: no elimines ese compromiso sin explicitar la diferencia.
- Un eje de viento ambiguo no equivale a una dirección validada. Confianza
  heurística, cobertura y error contra una referencia son cosas distintas.
- La silver actual puede usar información futura para piernas y reconstrucción.
  No presentes esas variables como causales solo por separar las regatas del test.
- Las métricas de una POC anterior y las pantallas sintéticas no son evidencia del
  backend nuevo. Distinguir ejecución propia, resultado documentado y supuesto.
- CSV/GZ/JSON pueden constituir persistencia: no exijas una base SQL, microservicios,
  React, Docker o cloud pago si no hay una necesidad concreta o requisito explícito.
- ADRs requieren comparación de alternativas. Tests y CI deben ejecutar realmente
  las suites correctas, no solo existir como archivos.
- La entrega incluye README reproducible, video funcional de 5–12 minutos y enlace
  al commit específico integrado a la rama principal. Verificar acceso al repo/video.

No hagas pull/merge/commit/push, no borres trabajo y no edites el backend. Si falta
acceso a una rama, datos o CI remoto, marcá el punto como «no verificado», con el
alcance preciso de la revisión. Si proponés recortar el alcance aprobado, indicá
que requiere revalidación con la cátedra según la consigna.

---

La revisión inicial realizada el 28/10/2026 está en `ENTREGA_2_AUDITORIA.md`.
Tomarla como antecedente y volver a comprobar el estado del repo al reutilizar
este prompt: commits y pendientes pueden haber cambiado.
