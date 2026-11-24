# Protocolo de validación de la POC

Nota de vigencia (22/11/2026): este documento conserva las propuestas y el estado
del prototipo de octubre, incluidas sus heurísticas iniciales. Para el estimador
actual por bisectriz, su respaldo observable y la evidencia de Entrega 3, consultar
[el punto 3](../../docs/entrega3/no-funcionales.md) y [la política de viento](../../docs/wind.md).
El estimador vigente expresa dirección desde donde viene el viento, módulo 360°;
las referencias al eje módulo 180° de abajo describen el prototipo anterior.
Las metas numéricas propuestas aquí no se convirtieron en requisitos aprobados.

Fecha: 29/10/2026. **Propuesta para acordar antes de evaluar**. No contiene
resultados de precisión ni aprobación del equipo/docente. Los umbrales siguientes
son metas iniciales de ingeniería a revisar con alguien del dominio, no estándares
de vela ni requisitos numéricos impuestos por la consigna.

## 1. Separar tres preguntas

1. ¿El software funciona y el dato llega bien? Tests, hashes, trazabilidad y demo.
2. ¿El indicador describe lo que dice describir? Definición matemática y ejemplos
   revisados por pierna, sin presentar acercamiento a boya como ranking oficial.
3. ¿Sirve el viento inferido para el objetivo predictivo? Referencia independiente,
   error, cobertura y comparación de modelos. Una flecha dibujada no responde esto.

## 2. Preparar los casos

Se seleccionan regatas Optimist con recorrido identificable, suficientes
barcos y cobertura GPS. Registrar dataset/commit, IDs, intervalos, controles,
reglas de exclusión y motivos de descarte. Race 6 y Junior R9 son demostraciones
actuales; no asumir que alcanzan para validar científicamente o entrenar/probar.

Separar un conjunto de desarrollo y regatas completas reservadas para evaluación
antes de ajustar parámetros. Si faltan casos o referencia, registrar la limitación
y continuar el análisis descriptivo sin declarar resuelto el riesgo del viento.

## 3. Dirección del viento

**Dato necesario:** dirección de referencia independiente de los rumbos GPS usados
para estimar. Registrar sensor/fuente, posición, altura cuando esté disponible,
frecuencia, calibración conocida y distancia temporal/espacial a la regata. Una
referencia meteorológica lejana puede no representar el viento del campo: justificar
su adecuación y declarar esa incertidumbre. No usar el propio eje GPS como verdad.

El eje actual es módulo 180°: dos sentidos opuestos son compatibles. Para evaluar
dirección meteorológica hay que resolver esa ambigüedad con evidencia independiente
y declarar si se expresa **de dónde viene** el viento, grados desde norte verdadero.
No confundir rumbo del barco, eje del recorrido, eje GPS y dirección del viento.

| Medida | Definición | Meta inicial propuesta, pendiente de acuerdo |
| --- | --- | --- |
| Error angular absoluto | `abs(((estimado - referencia + 180) mod 360) - 180)` | Mediana ≤20° y percentil 90 ≤40°, por regata y agregado |
| Cobertura | Ventanas con estimación válida / ventanas elegibles predefinidas | ≥60%; informar también cantidad total y descartes |
| Abstención | Ventanas sin señal o confianza suficiente / ventanas elegibles | Reportar motivo y error según umbral; nunca ocultar las abstenciones |
| Soporte | Regatas, ventanas, barcos y muestras usados | Mostrar denominadores y distribución por regata; evitar inflar evidencia con ventanas solapadas |
| Incertidumbre | Relación entre medida de confianza y error observado | Definir medida/calibración; `spreadDeg` actual no es confianza calibrada |

No elegir la dirección entre los dos sentidos según cuál coincida mejor con la
referencia de evaluación: sería usar la respuesta correcta para construir la salida.
Si solo se evalúa error de eje módulo 180°, etiquetarlo como tal; no cierra dirección.

La cifra actual de 100 ventanas aceptadas sobre 520 con muestras describe aceptación
de una heurística, **no cobertura validada de viento ni su precisión**. No se compara
automáticamente con la meta propuesta porque el denominador todavía no está acordado.

## 4. Ganancias y momentos

Revisar al menos cinco ventanas por regata: ganancia positiva, negativa, cero,
abstención por datos insuficientes y cambio de pierna/hueco. Guardar IDs, intervalos,
registros fuente, cohorte, posición de marca y cálculo reproducible.

Para la definición provisional, reproducir distancia inicial/final a la misma
marca fija, avance de cada barco, mediana de cohorte y diferencia. Meta técnica:
100% de los ejemplos concuerdan con la definición, dentro del redondeo del cálculo
independiente acordado. Esto valida implementación, no utilidad táctica ni ranking.

Los tests numéricos pequeños ya cubren ganancias conocidas, ceros y abstenciones.
La evaluación sobre ejemplos reales y la revisión de dominio no están completadas.

Un giro GPS candidato no acredita virada/trasluchada. Para etiquetar maniobras,
definir un conjunto anotado y regla de coincidencia temporal antes de medir precisión
y recall. Fase 1 del roadmap compromete detección de maniobras; Fase 2 completa sus
costos. No cerrar ese punto solamente porque aparecen candidatos en la interfaz.

## 5. Primera prueba predictiva

El roadmap aprobado incluye una primera versión en E2. El diseño ML detallado
del SRD corresponde a E3; esta sección define únicamente el protocolo de la
prueba inicial.

- Acordar objetivo y horizonte (propuesta inicial: ganancia relativa en próximos
  60 s, con definición estable y población comparable).
- Definir baseline simple (por ejemplo predecir cero ganancia relativa) y comparar
  el prototipo con viento y una variante sin viento bajo el mismo protocolo.
- Separar por regatas completas. No usar observaciones posteriores para construir
  features del instante de decisión. La silver retrospectiva actual requiere
  auditoría específica; particionar regatas no elimina esa fuga de información.
- Reportar MAE en metros, cantidad de ejemplos y resultados por regata; indicar
  varianza/incertidumbre y límites de una muestra pequeña. Meta inicial a acordar:
  reducción relativa de MAE ≥10% frente a baseline y mejora frente a variante sin
  viento. Es un objetivo propuesto, no condición de aprobación docente conocida.
- Conservar configuración, datos/commit, split y salida. Un predictor que no mejore
  debe registrarse como resultado negativo; no ajustar el test hasta que pase.

La comparación observacional de acciones no prueba que una acción cause la ganancia.
No afirmar una recomendación causal a partir de correlaciones del histórico.

## 6. Decisión según resultados

| Resultado | Qué permite afirmar | Acción |
| --- | --- | --- |
| Referencia/validación de dirección no disponible | Replay y análisis descriptivo; objetivo predictivo pendiente | Buscar datos/método adecuado; si se cambia alcance aprobado, revalidar con cátedra |
| Dirección no alcanza utilidad | Hipótesis de viento no validada en esos casos | Revisar selección/geometría/método y documentar resultado; no eliminar el requisito silenciosamente |
| Solo intensidad no disponible | No bloquea según PRD | Mantener dirección/confianza si están validadas; intensidad como futuro |
| Predictor no supera baseline | Primera prueba ejecutada con resultado negativo | Aplicar contingencia del roadmap, documentar límites y confirmar tratamiento con cátedra si afecta el alcance |
| Flujo funciona y criterios acordados se cumplen | Evidencia técnica limitada al alcance evaluado | Consolidar resultados en README/SRD/video, sin extrapolar a todo el catálogo |

## 7. Ensayo reproducible y evidencia final

En una copia nueva, sin `.local/` previa: obtener commit integrado y paquete de
datos por el mecanismo acordado, instalar versiones documentadas, correr pipeline,
conexión, verificación y web. Repetir generación y comparar SHA-256 de sesión.
El tiempo/rutas de `connection.json` pueden cambiar: no compararlo byte a byte.

Registrar fecha, sistema, CPU/RAM, runtimes, comando exacto, dataset/manifiesto,
duración de proceso, tamaño de sesión, tests ejecutados/omitidos y capturas de:
recorrido/control, ganancia con evidencia, abstención, comparación y contexto.
La prueba de navegador real debe ejecutarse, no quedar como `skipped`.

## 8. Estado de la evaluación

Las verificaciones funcionales y de trazabilidad están documentadas en
[EVIDENCIA_POC.md](EVIDENCIA_POC.md). No se dispone todavía de una referencia de
viento seleccionada, métricas de error angular ni resultados del predictor.
Los umbrales propuestos requieren justificación de dominio antes de su adopción.

El informe de evaluación deberá identificar regatas e intervalos, referencia,
parámetros, exclusiones, métricas por regata y agregadas, cobertura, abstenciones
y resultados negativos. El resultado se interpretará según las contingencias
de la sección 6 y el alcance aprobado.
