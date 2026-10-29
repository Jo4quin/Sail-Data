# Sail-Data · Frontend

Interfaz local para revisar regatas. El código, pruebas y documentación del front
están dentro de `frontend/`; su job de CI está en `.github/workflows/ci.yml`.
El procesamiento usa una copia exacta del código de Joaco; no cambia su rama ni
sus módulos.

Para preparar la entrega, empezar por el [plan de pasos y criterios de cierre](docs/PLAN_ENTREGA_2.md).
El [SRD](docs/SRD_ENTREGA_2.md) y los [contratos de datos](docs/CONTRATOS_DATOS.md)
están escritos como borradores para revisar con Joaco. Las decisiones se registran
en [ADRs de integración](docs/adr/README.md). Esto todavía no acredita cierre de E2.

**Estado al 29/10/2026:** conectado a dos regatas reales del histórico TracTrac:
Race 6 (68 barcos) y Junior R9 (56 barcos). La página abre los datos reales por
defecto, con boyas, ganancias descriptivas, momentos y un eje de viento experimental. Las otras 98 regatas todavía no están preparadas para esta POC.

## Abrir en esta computadora

Los datos de esas dos regatas ya están preparados en `.local/`:

```bash
cd /Users/juliapantin/Documents/GitHub/Sail-Data/frontend
npm run dev
```

Abrí **http://127.0.0.1:5173**. Si tenías el servidor iniciado antes de agregar
la conexión, detenelo con Ctrl+C y volvé a ejecutar `npm run dev`. Recargá la
página. En **Regatas** podés elegir cualquiera de las dos.

Requiere Node.js 22.16 o posterior; probado con 24.15. No hace falta instalar
paquetes para abrir la interfaz. El servidor escucha solo en esta computadora.

## Preparar los datos desde otra copia del proyecto

Ver [el procedimiento completo y el registro del ensayo limpio](docs/ARRANQUE_LIMPIO.md),
con comandos para macOS/Linux y PowerShell, dependencia del commit GPS y límites
de la verificación. La distribución del dataset sigue pendiente de acuerdo.

El README de Joaco especifica que el dataset se distribuye **por separado de
Git**. Clonar el repo no descarga los CSV. Hay que conseguir el paquete completo
`tractrac_raw_optimist_history`; la ubicación compartida sigue pendiente de
acordar con el equipo. En esta Mac está en
`/Users/juliapantin/Downloads/tp_soft_poc/extras/dataset/tractrac_raw_optimist_history`.
No es el paquete anterior de ocho regatas.

Desde `frontend/`, con Python 3.12 recomendado por el backend (esta integración
también se ejecutó correctamente con 3.11.2):

```bash
npm run connect -- --dataset /ruta/al/tractrac_raw_optimist_history --max-races 2 --backend-ref c5cf97cd9ee46fd5b7e0d2a5c66d3d36184b8a39
npm run dev
```

El commit debe existir en la copia local de Git. El comando toma sus módulos
`sail_data/`, ejecuta su pipeline y exporta una sesión para la web. No hace
checkout, merge, descarga de datos ni cambios al dataset original. Sin
`--backend-ref`, usa la referencia local `origin/feat/preprocesamiento-datos`.
Sin `--max-races`, prepara una regata. Para esta POC usar una o dos: el archivo
para el navegador está limitado a 32 MiB y 300.000 posiciones.

Si ya existe una salida silver completa, se puede reutilizar sin reprocesar:

```bash
npm run connect -- --dataset /ruta/al/dataset --silver /ruta/a/la/silver
```

## Qué es real y qué falta

| Disponible | Alcance |
| --- | --- |
| Regatas, barcos y recorrido | Datos reales del histórico, conservando IDs y referencias a registros |
| Velocidad | `speed_kmh_clean` del pipeline, convertida a nudos |
| Rumbo | Derivado del GPS corregido por el backend; ausente si no está disponible |
| Piernas | Asignación retrospectiva confirmada por pasos de controles |
| Replay y comparación | Mismo reloj para todos los barcos; hasta tres seleccionados |
| Ganancias y pérdidas | Acercamiento a la próxima marca en los últimos 60 s frente a la mediana de una cohorte en la misma pierna; mínimo tres barcos |
| Momentos | Mayores ganancias/pérdidas y candidatos de cambio de rumbo GPS; no identifican maniobras confirmadas |
| Viento | Eje experimental inferido de grupos de rumbos; ambiguo en 180°, con abstención. **Dirección e intensidad no validadas** |
| Boyas, largada y llegada | Posiciones temporales reales unidas por los identificadores de los elementos del recorrido |
| Predictor | **Pendiente** |

Se muestran **83.014 posiciones**, muestreadas de 137.636 observaciones
conservadas por el pipeline. El adaptador elige una observación existente por
intervalo de cinco segundos y conserva los cambios de pierna y segmento.
No inventa puntos entre observaciones. Estadísticas y exportación CSV describen
las muestras visualizadas, no un agregado sobre todo el histórico.

La vista inicial usa **Piernas confirmadas**. **Todo el GPS** incluye también
registro previo/posterior y tramos sin pierna confirmada: por eso puede extenderse
mucho más allá de la regata. El tiempo cero es la primera observación conservada,
no necesariamente la largada; debajo del timeline aparece también la hora UTC.
El mapa es una proyección local con norte hacia arriba, sin cartografía de costa.
Las líneas punteadas muestran el recorrido completo del filtro seleccionado.
Las boyas y los extremos de largada/llegada se actualizan al mover el tiempo.
El mapa puede colorear ganancias; cada momento permite saltar al instante.
Los controles de reproducción están encima del mapa y «Ver gráfico» lleva al gráfico.

La demo sintética sigue disponible **solo al pedirla** en
`http://127.0.0.1:5173/?demo=1`. Si falta la conexión real, aparece un mensaje de
error y opciones de recuperación; nunca se cambia silenciosamente a la demo.

## Organización y persistencia

```text
src/                 pantallas, gráficos, validación y carga de sesión
scripts/             servidor local, build y adaptador al pipeline
.local/              snapshot del backend, silver, sesión y registro de conexión
                     (generado, ignorado por Git)
docs/                auditoría de entrega y contrato de integración
tests/               pruebas de datos, contrato y navegador
```

`GET /api/session` entrega `.local/session.json`. `.local/connection.json`
registra los archivos usados, el commit y los hashes. Los directorios privados no
se sirven como archivos estáticos. El navegador puede importar otro JSON de
sesión; esa importación dura hasta recargar la página.

```bash
npm run build
npm run preview
```

El build deja los archivos estáticos en `dist/`; excluye los datos y el backend.
`preview` usa el mismo servidor local y lee la sesión de `.local/`. Copiar solo
`dist/` a un hosting no conecta los datos: esta entrega todavía no es un despliegue
cloud ni una API de producción.

## Verificación

```bash
npm test
npm run test:data
python3 scripts/verify_connection.py
npm ci
npm run test:browser
```

Las pruebas de navegador usan Chrome instalado y el puerto 5174, separado de tu
sesión en 5173. Sin datos preparados, la prueba de integración real se omite y se
informa como tal. Para comprobar la entrega real sin permitir esa omisión:

```bash
python3 scripts/verify_connection.py
npm run test:browser:real
```

El último comando falla si falta `.local/session.json`; no prepara ni descarga
datos automáticamente. Requiere las dos regatas enriquecidas de la POC actual.

El workflow compartido ahora incluye un job **Frontend**: instala con `npm ci`,
ejecuta los 6 tests JavaScript y 11 Python, construye el sitio y prueba con Chrome
la demo explícita, recuperación ante falta de sesión y acceso de lectura. Usa
`npm run test:browser:ci`, que excluye explícitamente la prueba `@real` porque
el dataset no está en Git. El resumen del job declara esa limitación.

La prueba real se ejecuta por separado en el entorno con datos autorizados. Un
CI verde no acredita validación del viento ni integración real. Julia confirmó
que los tres checks remotos pasaron en `64d9e2a`; el asistente no pudo consultar
sus logs directamente con el conector disponible.

## Guardar el avance en Git

La rama de trabajo es `feat/frontend-poc`. El pipeline GPS se sigue tomando del
commit `c5cf97c` indicado arriba; todavía debe integrarse la versión definitiva
de Joaco. Para cambios habituales de documentación e interfaz, preparar solo
`frontend/`. Si se cambia el workflow, seleccionarlo también de forma explícita.

Desde la raíz del repo, revisar y preparar **solo** esta carpeta:

```bash
git status --short
git add frontend/
git diff --cached --stat
```

Antes de hacer commit, la lista debe contener solo código, tests, documentación,
`package.json` y `package-lock.json` del front. No incluir `artifacts/`, `.local/`,
`dist/`, `node_modules/` ni resultados de pruebas. `.gitignore` no retira archivos
que ya se habían agregado al staging: en ese caso hay que desmarcarlos sin
borrarlos del disco. En GitHub Desktop, seleccionar únicamente los archivos del
front. El asistente no realizó commits ni pushes; los publicados fueron hechos
por Julia.

El cambio de automatización de `.github/workflows/ci.yml` ya está incluido en
`64d9e2a`; no hace falta seleccionarlo si no aparece modificado. Mantener excluidos
`artifacts/` y datos generados.

Julia publicó el avance inicial (`7f15ea5`), la documentación y corrección de
formato (`dc8671e`) y el job de frontend (`64d9e2a`) en `feat/frontend-poc`.
La guía de arranque limpio es documentación local posterior. La aprobación
del PR y su integración siguen pendientes.

- [Contrato, procedencia y límites](docs/INTEGRACION_DATOS.md).
- [Auditoría y pendientes de Entrega 2](docs/ENTREGA_2_AUDITORIA.md).
- [Prompt reutilizable de revisión](docs/PROMPT_REVISION_ENTREGA_2.md).

Referencias de interacción: [SailViewer](https://ib-sailing.com/sailviewer/) y
[Vakaros RaceSense Player](https://www.vakaros.com/blogs/news/introducing-the-new-racesense-player-view-racing-differently).
El diseño y los recursos de esta interfaz se construyeron para Sail-Data.
