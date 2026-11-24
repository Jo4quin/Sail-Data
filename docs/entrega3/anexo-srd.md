# Insumos técnicos para el SRD de Entrega 3

Actualización: 23/11/2026. **Anexo de integración para consolidar con el SRD de
Joaquín.** Incluye el predictor publicado en #17 y su combinación probada con
#15/#16. Complementa el [SRD de E2](../../frontend/docs/SRD_ENTREGA_2.md); no lo
sobrescribe ni reemplaza las decisiones de Joaquín.

## 1. Alcance y trazabilidad

Sail-Data analiza regatas de Optimist retrospectivamente: prepara GPS y recorridos,
estima viento y puestos por pierna, calcula ganancia relativa y detecta candidatos
a maniobras. El replay permite comparar barcos, resumir piernas y guardar revisión
humana local. No determina el mérito causal de una decisión ni reemplaza resultados
oficiales. La predicción es un componente separado, integrado en la preparación y el replay.

La [matriz del PRD](requisitos.md) conserva once imprescindibles y siete RNF;
el [registro de evolución](cambios-prd.md) explica las diferencias. No se aprobó
automáticamente un recorte por documentar un faltante. El PRD incluye estado y
acción para comparar alternativas: el piloto publicado solo predice ganancia.
Resolver esa diferencia corresponde al punto 4 y al acuerdo de alcance del equipo.

Las [versiones revisadas](README.md#versiones-revisadas) están repartidas entre
`main`, `develop` y PR pendientes. Esta rama reúne #13, #14 y el trabajo operativo
de #15/#16 y el predictor/replay de #17. El ensayo integrado del commit
`fca3f6a` está registrado en [la evidencia operativa](../../deployment/evidence-predictor-operations.json).

## 2. Componentes y flujo descriptivo implementado

```mermaid
flowchart LR
    ZIP[ZIP de entradas y checksum] --> CLI[reproduce.py]
    CLI --> DOM[Dominio Python: GPS, piernas, geometría]
    DOM --> ANA[Viento, puestos, ganancias, resumen y maniobras]
    ANA --> GEN[Generación de JSON y evidencia]
    GEN --> VER[Verificadores de contratos y hashes]
    VER --> HTTP[Servidor Node privado]
    HTTP --> UI[Replay y revisión en navegador]
    UI --> REV[Revisiones JSON separadas]
    HTTP --> OPS[Salud, logs y métricas HTTP]
```

| Componente | Responsabilidad y frontera |
| --- | --- |
| `sail_data/` | Reglas de datos, geometría y analítica; no depende del navegador |
| `frontend/scripts/connect_library.py` | Prepara GPS/piernas y catálogo a partir de las entradas |
| `analyze_library.py` / `backend_replay.py` | Ejecutan el backend y adaptan su salida a sesiones con procedencia; no calculan una segunda versión de las reglas en JavaScript |
| `prepare_maneuvers.py` | Publica análisis de maniobras y pasos por control, verificable contra sus entradas |
| `verify_library.mjs` / `verify_library_analysis.py` | Verifican esquema, límites, hashes y correspondencia con evidencia del backend |
| `reproduce.py` | Orquesta instalación, extracción, preparación, verificación, build y navegador opcional; registra etapas y permite reanudar la misma ejecución |
| `serve.mjs` y APIs | Sirven UI/artefactos y persisten revisiones; no recalculan la flota al mover el reloj |
| `frontend/src/` | Valida contratos, presenta replay/resumen y edición local de revisiones |
| `deployment/` | Empaquetado, ensayo, diagnóstico, respaldo y medición de escala |

No se agregaron microservicios, una base de datos externa ni procesamiento por
solicitud. Python batch, Node y navegador son procesos diferentes del mismo
repositorio modular. Las responsabilidades y alternativas están en
[ADRs F001–F006](decisiones.md#arquitectura-distribución-y-operación).

## 3. Datos, persistencia y faltantes

La muestra incluida contiene dos regatas completas y ocho archivos de entrada,
con [checksum y regatas versionados](../../frontend/config/reproduction-bundle.json).
No contiene sesiones ni un modelo entrenado. El histórico activo de 99 regatas
de 22 campeonatos se distribuye por separado; una regata fue excluida explícitamente.
La ingesta conserva fuente, hashes, parámetros, calidad y referencias de fila del
subconjunto usado; esas filas no se confunden con las del dataset padre.

El procesamiento guarda datos de trabajo y cachés bajo la salida elegida. Publica
`library/<generation>/` y reemplaza el puntero `catalog.json` después de completar
la generación. Las cachés se reescriben a través de temporales y reemplazo atómico:
los hardlinks publicados no se truncan al recalcular. JSON de intercambio se
escribe explícitamente como UTF-8. Esto incluye la corrección de interrupciones
y Windows revisada en #9. Véase [contrato del catálogo](../../frontend/docs/CATALOGO_REGATAS.md).

Cada entrada distingue `analysis_ready`, `gps_ready` o `unavailable`, con motivo.
Si todas son no disponibles, se conserva el catálogo sin intentar abrir una
sesión predeterminada inexistente. La medición actual dejó 89 con análisis y diez
con GPS: se conservan por falta de geometría utilizable, sin relajar silenciosamente
los controles ni generar viento o puestos ficticios.

El frontend recibe vistas muestreadas de los resultados. Una sesión no supera
32 MiB; la API de maniobras limita su archivo a 64 MiB. El análisis de flota usa
una grilla de 1 s y la visualización cuadros de 5/10/15/30 s según volumen:
**muestrear para mostrar no promedia el viento en ventanas de 5 s**.

Las revisiones humanas se guardan fuera de las generaciones, en `SAIL_REVIEWS_DIR`
o `datos/reviews` por defecto. Una escritura usa temporal, reemplazo y revisión
optimista para evitar sobreescrituras concurrentes dentro del proceso. Los nombres
de autor son etiquetas, no cuentas autenticadas. El despliegue usa un solo proceso
Node; no ofrece coordinación entre réplicas ni migraciones automáticas.

## 4. Semántica analítica que se conserva

- El viento es una **estimación desde rumbo GPS sobre fondo**, no una medición
  instrumental del rumbo de proa, dirección o intensidad. Antes de la bisectriz
  se admite el eje provisional utilizable de la ceñida. Dos bordadas aportan una
  bisectriz; sin bisectriz nueva se conserva el valor y su antigüedad. Reach y popa
  no actualizan. Una nueva ceñida mantiene su propio estado.
- INS determina la proyección para puestos de ceñida; AVG circular acumulado
  clasifica piernas. AVG anterior permite clasificar la siguiente ceñida mientras
  aún no tiene promedio propio. Esto no significa inicializar INS con ese promedio.
- La largada usa los controles previos utilizables en la señal, con antigüedad
  máxima de 10 s. No se completa con posiciones posteriores.
- Los puestos se calculan entre barcos comparables de la misma pierna. En popa
  se usa distancia al control; en ceñida, avance respecto del viento. No se
  presentan como posición general entre barcos en piernas distintas.
- La ganancia a 30 s compara el mismo grupo de rivales seleccionado al inicio:
  20 % de los rivales de la flota declarada, mínimo ocho y limitado a los existentes,
  incluyendo empates del corte. Mantiene viento/controles iniciales y usa la
  mediana de diferencias individuales en metros. Un rival seleccionado faltante
  al final deja el resultado no disponible. Cambio de puesto del grupo y metros
  son medidas distintas; ninguno demuestra que una decisión causó la ganancia.
- El resumen por pierna y los candidatos a maniobra provienen del #10. La revisión
  humana distingue detección de confirmación; los vecinos de maniobras son un
  contexto diferente del grupo usado para ganancia relativa.

Las definiciones y sus pruebas se enlazan en el [índice de decisiones](decisiones.md).
La auditoría documental no modifica esas reglas ni los resultados de Joaco.

## 5. Interfaces y configuración del servicio

Las respuestas de datos son JSON UTF-8, sin caché HTTP. La UI y el servicio
conservan contratos explícitos y generación para evitar mezclar publicaciones.

| Interfaz | Uso y fallos relevantes |
| --- | --- |
| `GET/HEAD /api/catalog` | Catálogo, estados y motivos; no expone reportes internos ni rutas fuente |
| `GET/HEAD /api/races/:id` | Sesión de una regata disponible; 404 si no existe/excluida, 409 si no disponible o cambia la generación solicitada |
| `GET/HEAD /api/maneuvers/:id` | Evidencia de maniobras; verifica hash del archivo contra el reporte de generación |
| `GET/HEAD/PUT /api/reviews/:id` | Revisión local; PUT valida origen/contenido y tamaño, devuelve 409 si cambió la revisión y 400 si el contrato no es válido |
| `/health/live` | Proceso activo y versión; no implica datos disponibles |
| `/health/ready` | UI, catálogo y archivos requeridos; 503 si no están listos. En esta rama informa `model: not_integrated` |
| `/health/metrics` | Contadores HTTP, tiempos y memoria actuales; no métricas de calidad ML |

`/api/session` permanece como compatibilidad con la POC anterior; el flujo nuevo
prioriza el catálogo. Los errores internos quedan en logs con ID de solicitud y
código técnico; no se responde con detalles de rutas o contenido privado.

| Configuración | Propósito |
| --- | --- |
| `SAIL_DATA_DIR` | Salida preparada independiente del código |
| `SAIL_REVIEWS_DIR` | Escrituras humanas persistentes, separadas de datos de lectura |
| `SAIL_RELEASE` | Identificación de versión; sin configurar aparece `development` |
| `SAIL_HOST`, `--port` | Dirección y puerto; uso local por defecto `127.0.0.1:5173` |
| `SAIL_TEST_PORT` | Puerto exclusivo de la prueba real, por defecto 5188 |

No se debe exponer el servicio a Internet con las etiquetas de revisión como si
fueran autenticación. El acceso remoto elegido es privado, mediante SSH y túnel,
con el puerto del host en loopback; los detalles están en [F005](../../frontend/docs/adr/F005-contenedores-y-despliegue-privado.md).

## 6. Predictor publicado, serving y actualización

La implementación de Joaquín está en el [PR #17](https://github.com/Jo4quin/Sail-Data/pull/17),
commit `28e6218`. Conserva el objetivo de ganancia relativa a 30 s en primera
ceñida y el Ridge GPS + viento histórico. Las features causales, las reglas de
viento, los labels y los criterios de promoción no se modifican al empaquetarlo.

- [Entrenamiento y features](../../experiments/predictor/README.md): entradas
  originales anteriores al instante, partición por campeonatos, referencias,
  dependencias fijadas y artefactos JSON con hashes. La muestra de dos regatas
  sirve para abrir el producto; no reproduce el entrenamiento histórico.
- [Publicación](../../experiments/predictor/pipeline.py): inferencia batch,
  ejecuciones versionadas y puntero `predictor/current.json` reemplazado
  atómicamente. Los archivos por regata enlazan modelo, barco y final de ventana;
  los hashes de fuentes y sesión determinan compatibilidad.
- [API](../../frontend/scripts/library_api.mjs): `/api/predictions/:raceId`
  sirve estimaciones verificadas; `/api/catalog` incluye versión, cobertura,
  MAE por regata, última evaluación y fallos. El replay muestra observado,
  estimado y diferencia según el contrato de Joaquín.
- Actualización: exige al menos cinco regatas utilizables de dos campeonatos
  nuevos posteriores. Validación selecciona la variante y regularización; el
  candidato se activa solo si mejora el MAE por regata frente al activo y las
  referencias. Los campeonatos evaluados quedan registrados aun si se rechaza.
- Fallos: el pipeline conserva la publicación anterior y registra diagnóstico.
  El servidor permite predicciones anteriores solo con fuentes/sesiones
  compatibles. La preparación de una entrega exige que el predictor termine
  correctamente; un fallo permite reintentar con `--resume`.

La [integración Docker](../../deployment/README.md) instala las dependencias al
construir `prepare`. El servicio Node lee las salidas; no necesita Python ni una
API externa en ejecución. El ensayo real sirvió 2.843 ventanas y Chrome verificó
la tarjeta. El MAE operativo puede incluir entrenamiento: no demuestra
rendimiento en campeonatos nuevos ni mérito causal de decisiones. Siguen pendientes
esa evaluación, acceso reproducible al histórico y consolidación de ADR/SRD.

## 7. Operación, calidad y evidencia

Las imágenes separan preparación Python y servicio Node. Los datos se montan en
solo lectura, las revisiones en almacenamiento persistente aparte. Compose usa
límites de recursos, rotación de logs y comprobación de salud. El ensayo automatizado
construye, levanta, provoca un fallo de catálogo, verifica detección/recuperación,
persistencia, respaldo/restauración y reversión. No requiere dejar cloud encendido.

Cada solicitud emite un ID y registro JSON con versión, ruta agrupada, estado,
duración y generación cuando se conoce. No se registran nombres, notas, cuerpos,
credenciales ni IPs. Los contadores se reinician con el proceso: no son percentiles
ni tasas históricas. El backup exige detener el servicio y restaura en un destino
nuevo con hashes; no es un snapshot de escrituras concurrentes. Procedimiento:
[OPERACION.md](../../deployment/OPERACION.md).

| Verificación | Evidencia y límite |
| --- | --- |
| Despliegue local y CI Linux | [Local](../../deployment/evidence-local.json), [CI](../../deployment/evidence-ci.json); ensayos previos al predictor; la [prueba integrada](../../deployment/evidence-predictor-operations.json) usa `fca3f6a` |
| Diagnóstico y recuperación | [Ensayo operativo](../../deployment/evidence-operations.json); prueba también lectura de una revisión restaurada |
| Escala del histórico | [99 regatas](../../deployment/evidence-history.json): 49 min 35 s, máximo observado 4,44 GiB RSS del árbol de procesos, M2 Pro/16 GiB; no representa otras máquinas ni entrenamiento |
| Cobertura de análisis | 89 regatas con análisis y diez GPS con motivo, verificadas; no se eliminan fallos de cobertura para mejorar el reporte |
| Viento | [Auditoría](no-funcionales.md) y [12 casos](revision-viento.md); sin violaciones de invariantes básicas, pero sin medición independiente de error angular |
| Etiquetas de Melilla | 101.877 filas sincronizadas coinciden con la secuencia revisada; caso conocido de desarrollo, no generalización ni validación instrumental |
| Arranque | [Clon independiente y repetición](evidencia-arranque.md), paquete incluido y prueba real; el ensayo con ML se registra por separado |

La revisión técnica de los 12 casos de viento está hecha; falta contrastar los
pasos de Melilla Race 4 con la fuente y una medición independiente de dirección. Los conteos, dispersión y antigüedad permiten inspeccionar respaldo, pero
no son probabilidades de acierto calibradas. Calidad/confianza de viento, detección
de maniobras y generalización del modelo requieren su validación específica.

## 8. Consolidación y cierre del punto 7

Joaquín publicó la implementación de #17; Julia integra empaquetado, operación,
arranque y evidencia. Ambos deben consolidar el alcance y el documento final:

1. Comparar lo que cambió en arranque/ADRs/SRD y reutilizarlo antes de integrar
   este anexo. Resolver diferencias explícitamente, sin reemplazar sus razones.
2. Consolidar esta sección ML con el SRD y los ADRs de Joaquín, conservando
   sus motivos y los límites de evaluación.
3. Fijar un único commit con código, paquete, configuración y documentación;
   ejecutar arranque completo y pruebas de operación/ML en ese commit.
4. Enlazar el run y sus artefactos, acceso al dataset necesario y limitaciones.
   Marcar los puntos 5–7 solo después de esta comprobación conjunta.

No se declara completa la entrega por sumar resultados de ramas diferentes.
