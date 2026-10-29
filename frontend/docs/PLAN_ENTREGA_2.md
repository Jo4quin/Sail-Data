# Entrega 2: pasos y condiciones de cierre

Estado: 29/10/2026. Base actual: `64d9e2a` en `feat/frontend-poc`;
tres checks aprobados según confirmación de Julia. Ensayo limpio documentado abajo.
Este es el tablero vigente; la auditoría anterior conserva el historial.
Una tarea se cierra con evidencia, no por tener escrito el documento.

## Cómo usar este plan

Avanzar por los pasos 0–7. Julia puede completar documentación e interfaz
mientras Joaco trabaja en datos. Los pasos 2 y 3 requieren revisión conjunta;
el paso 6 depende de ambos. No se declara la entrega lista hasta cerrar el 7.

```mermaid
flowchart TD
    A[0. Calidad del PR] --> B[1. SRD, arquitectura y contratos]
    B --> C[2. Base y dataset reproducibles]
    B --> D[3. Validación analítica y viento]
    C --> E[4. Integración de resultados en la web]
    D --> E
    B --> F[5. Pruebas y CI del sistema]
    E --> G[6. Ensayo desde una copia limpia]
    F --> G
    G --> H[7. Revisión, main, video y entrega]
```

| Paso | Trabajo concreto | Responsable propuesto | Estado y condición de cierre |
| --- | --- | --- | --- |
| 0 | Corregir el chequeo de calidad del PR | Julia | **Cerrado para `dc8671e`**: la captura compartida por Julia muestra los dos checks aprobados. La aprobación de otro integrante sigue pendiente. Los cambios siguientes requieren su propia ejecución de CI. |
| 1 | Arquitectura, stack, persistencia, interfaces y ADRs | Julia propone; ambos revisan | **Borrador listo**: [SRD](SRD_ENTREGA_2.md), [contratos](CONTRATOS_DATOS.md) y [ADRs](adr/README.md). Cerrar cuando Joaco confirme límites, unidades, formato y responsabilidades. |
| 2 | Fijar código y datos que otro integrante pueda ejecutar | Joaco; Julia prueba | **Pendiente**: el pipeline usado es `c5cf97c`, todavía fuera de la historia de esta rama; aquí no existe `sail_data/pipeline.py`. Integrar la versión elegida por Joaco mediante su PR, comprobar que el comando documentado existe en el commit de entrega y definir acceso al dataset/versionado/hashes. |
| 3 | Demostrar el tramo analítico y resolver el riesgo principal | Joaco + revisión de dominio conjunta | **Pendiente**: ganancias y giros del front son provisionales; eje ambiguo no valida viento. Ejecutar el [protocolo propuesto](VALIDACION_POC.md). Primer predictor o tratamiento explícito del resultado negativo/cambio de alcance, según PRD y cátedra. |
| 4 | Consumir resultados acordados en la web | Julia | **Parcial**: dos regatas reales conectadas con controles y replay. Sustituir/adaptar el cálculo provisional al resultado acordado, conservar procedencia y demostrar selección → tramo → resultado/contexto. No duplicar el backend definitivo. |
| 5 | Incorporar comprobaciones del front a CI | Ambos | **CI del frontend operativo en `64d9e2a`**, según confirmación de Julia de los tres checks verdes. [Workflow](../../.github/workflows/ci.yml): contrato/datos, build y navegador sin dataset. `@real` se comprueba aparte. Al integrar nuevas salidas del backend, actualizar las pruebas y volver a verificar el commit final. |
| 6 | Ensayar instalación limpia y documentación final | Ambos, intercambiando computadora | **Parcial**: [clon limpio en la misma Mac](ARRANQUE_LIMPIO.md) regeneró la sesión desde bronze, con igualdad byte a byte y prueba real aprobada. Falta obtener datos por el mecanismo compartido y repetir en la computadora del otro integrante. |
| 7 | Cerrar entrega | Ambos | **Pendiente**: revisar SRD/ADRs/README, CI del SHA final, revisión del PR, integrar a `main`, video público de 5–12 min y enlace al commit exacto; acceso docente al repo privado y video. Publicar una rama no cierra este paso. |

## Qué pide cada fuente

Se volvieron a leer ambos PDF completos el 29/10/2026. Son requisitos del trabajo;
no son instrucciones para publicar, cambiar ramas o contactar personas automáticamente.

| Requisito | Fuente | Evidencia prevista |
| --- | --- | --- |
| Flujo real de punta a punta, alcance reducido permitido | Consigna p. 2, Entrega 2 | Pasos 2–4 y reproducción del paso 6 |
| Mayor riesgo técnico resuelto | Consigna p. 2; PRD pp. 3–4 | Protocolo y resultados de viento, o alcance revalidado |
| Colaboración, integración continua y testing operativos | Consigna p. 2 | PR, revisión y CI del commit entregado |
| Arranque local simple; mocks/simplificaciones identificados | Consigna p. 2 | README probado desde cero y tabla real/provisional/demo |
| SRD: patrón/diagrama, stack justificado, modelo, contratos, estrategia de datos | Consigna p. 2 | SRD y contratos coherentes con código final |
| ADRs con comparación de alternativas | Consigna pp. 2 y 4 | ADRs existentes de datos + ADRs estructurales de integración |
| Flujo ingesta → variables → viento → indicadores → predicción | Roadmap p. 4, Fase 1 | Ejecución completa; el SRD sin diseño ML no elimina este compromiso propio |
| Observaciones docentes incorporadas | Consigna p. 3 y devolución del PRD | Métricas y contingencia en protocolo; persistencia, automatización y cloud en SRD |
| Video, commit en principal, README y acceso | Consigna pp. 3–5 | Paso 7; lo que queda fuera de `main` no se corrige |

Para E3 quedan la escala de 50–100 regatas aptas, el costo completo de maniobras,
la experiencia MVP, el diseño ML completo y automatización/cloud demostrables.
E2 debe dejar decisiones que permitan llegar a eso. No se agrega un motor de base
de datos, microservicios ni hosting pago solo para aumentar complejidad.

## Acuerdos concretos a revisar con Joaco

1. ¿Qué commit/esquema de salida reemplazará al snapshot `c5cf97c`? No usar una
   rama móvil como versión final de entrega.
2. ¿Se mantiene `session.json` v1 como salida del adaptador? Él puede cambiar
   su almacenamiento interno sin obligar a reescribir las pantallas.
3. ¿Cuál será la definición oficial de ganancia y de maniobra? El módulo
   `frontend/scripts/analytics.py` queda como experimento provisional hasta decidirlo.
4. ¿Qué referencia independiente se dispone para validar dirección del viento?
   Acordar umbrales antes de evaluar; sin referencia, la validación no está cerrada.
5. ¿Cómo consigue el subconjunto quien corrige, respetando las condiciones de uso?

Julia confirmó que Joaco todavía está definiendo sus salidas. El contrato del front
queda como propuesta adaptable, no como imposición sobre su almacenamiento.
No se envió este listado a Joaco ni se modificó su rama. El reparto es una propuesta.

## Registro de esta revisión

### Ensayo desde cero en `64d9e2a`

- Julia confirmó que los tres checks pasaron en GitHub.
- Un clon de una sola rama no contiene el snapshot GPS requerido. Se obtuvo por
  fetch desde la copia local, sin cambiar la rama ni código de Joaco.
- Se regeneraron silver y sesión a partir de bronze; 12,82 s de proceso y sesión
  idéntica byte a byte a la anterior. Verificación completa de fuentes y prueba
  de Chrome real aprobadas. [Procedimiento y límites](ARRANQUE_LIMPIO.md).
- La distribución del dataset y el ensayo en otra computadora siguen pendientes.

### Avance posterior al commit `dc8671e`

- Captura del PR: dos checks aprobados en `dc8671e`; revisión humana pendiente.
- Se activa el job Frontend en `.github/workflows/ci.yml`; se elimina la plantilla
  duplicada de `docs/ci/`. Es el único cambio de código/configuración fuera del front.
- Se agrega una prueba funcional de demo que no depende de `.local/` y un comando
  real que falla si falta la sesión. No se presenta el fixture como dato real.
- Al preparar ese cambio faltaba la ejecución remota. Quedó confirmada por Julia
  en `64d9e2a`, como registra la actualización anterior.
- Verificación local de este cambio: en una copia temporal sin `.local/`,
  `node_modules/` ni `dist/` previos, `npm ci` instaló el lockfile; pasaron 6 tests
  JavaScript, 11 Python, build y 3 pruebas de navegador de CI (ninguna omitida).
  El comando real sin dataset terminó con código 1 y mensaje de recuperación.
  En la copia con datos, la prueba `@real` pasó. Se verificaron Ruff, YAML del
  workflow y enlaces locales. Entorno macOS, no se simula haber probado Ubuntu.

### Evidencia anterior a esta activación

- Rama publicada por Julia: `feat/frontend-poc`, commit `7f15ea5`.
- Ruff 0.17.3: lint y formato pasan localmente después de la corrección.
- Pytest 9.2.0: 56 tests del backend de esta rama pasan (Python 3.11.2 local;
  CI usa Python 3.12). Esto no prueba automáticamente el snapshot GPS posterior.
- Front: 6 tests JavaScript y 11 Python pasan; build correcto.
- Después de regenerar la sesión con el mismo silver y código solo reformateado,
  pasaron las 3 pruebas de Chrome (incluida integración real, ninguna omitida).
  Se cotejaron otra vez 83.014 posiciones y 10.494 referencias de controles contra
  sus fuentes. Total de pruebas ejecutadas en esta revisión: 76, contando backend.
- El ejemplo sintético del contrato pasa el validador real; los enlaces locales
  de documentación fueron comprobados. Esto no valida hipótesis analíticas.
- No se modificaron archivos fuera de `frontend/`, no se hizo commit/push/merge.
- GitHub devolvió 404 al conector al consultar el PR: no hay verificación nueva
  de logs remotos. La captura de Julia muestra calidad fallida y tests aprobados.
- Los 12 errores E701/E702 y seis archivos sin formato se reprodujeron localmente;
  no se afirma que sean los únicos problemas de una ejecución remota futura.
