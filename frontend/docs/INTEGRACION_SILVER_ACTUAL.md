# Integración del frontend con la silver actual

> Actualización 10/11/2026: el flujo vigente de Melilla, sus métricas y comandos
> están en [Integración de puestos](INTEGRACION_PUESTOS.md). Este documento
> conserva el alcance y las decisiones de la POC anterior.

## Estado y alcance

La rama `codex/integracion-frontend-silver` combina `develop` (`92feb1d`)
con `feat/frontend-poc` (`f5eb4f6`). Conserva el procesamiento de `develop`
y agrega el frontend y su job de CI. No cambia las reglas del pipeline.

El adaptador admite explícitamente `silver-partial-2-gps` (POC anterior) y
`silver-partial-6-estimated-marks` (pipeline actual). Otras versiones se rechazan.
Se conservan coordenadas limpias, velocidad tratada convertida a nudos, rumbo
derivado del GPS corregido, piernas, discontinuidades y referencias de origen.
Se verifica el hash de la telemetría silver, de regatas y manifiesto y, si el
informe los registra, de recorridos, posiciones de controles y pasos. Un fallo
de validación no reemplaza la sesión existente.

La compatibilidad de carga no incorpora todavía las columnas nuevas de geometría
al mapa ni conecta los módulos `ranking`, `wind` y `relative_gain` del backend.
Las boyas y métricas mostradas siguen usando el análisis provisional del front,
versionado como `gps-descriptive-1`; su ganancia frente a una cohorte no es la
ganancia nueva frente a rivales fijos. Sus controles tampoco representan las
marcas estimadas por el pipeline. No usar esos resultados como labels del modelo.

## Qué datos se necesitan

- La carpeta base `tractrac_raw_optimist_history`, con sus tablas y manifiesto.
- Para reutilizar una silver: `telemetry.csv.gz` y `report.json` de la misma
  ejecución, y la carpeta base exacta que usó esa ejecución. Conservar también
  `excluded.csv.gz` para auditoría.
- La versión activa documentada es `optimist-history-99-2026-10-29`. Sigue
  pendiente recibirla y verificar sus hashes con el equipo.

El ZIP `dataset-20261027T202736Z-1-001.zip` contiene el histórico anterior de
100 regatas. Puede utilizarse para una prueba local explícita de compatibilidad,
pero no se debe presentar como la entrega final ni mezclar con una silver de 99.
La UI conserva `datasetRaceCount` en la procedencia. El dataset no va a Git.

## Generar un subconjunto con el código integrado

Requisitos: Git, Python 3.12 recomendado y Node.js 22.16 o posterior.
Desde la raíz de la copia de trabajo de integración:

```bash
cd frontend
python3 scripts/connect_data.py --dataset "/ruta/tractrac_raw_optimist_history" --max-races 2
python3 scripts/verify_connection.py
npm run dev
```

Abrir `http://127.0.0.1:5173`. La conexión toma un snapshot del commit `HEAD`;
no incorpora cambios del pipeline sin commitear. Para otra versión, agregar
`--backend-ref <commit>`. El commit efectivo queda en `.local/connection.json`.
Cada procesamiento escribe una carpeta silver nueva dentro de `.local/silver`.
El límite inicial sigue siendo de 1 a 5 regatas, 300.000 puntos exportados y
32 MiB de sesión: esta conexión todavía no carga el histórico completo.

## Reutilizar la silver del compañero

Desde `frontend/`:

```bash
python3 scripts/connect_data.py --dataset "/ruta/base-usada" --silver "/ruta/silver-dos-regatas" --backend-ref <commit-usado>
python3 scripts/verify_connection.py
npm run dev
```

`--silver` adapta todas las regatas de esa salida; `--max-races` limita solamente
la ejecución del pipeline cuando no se pasa `--silver`. Si la salida supera los
límites de la POC, preparar una silver más pequeña. El commit se registra solo
si los hashes de código del informe coinciden con el snapshot indicado.

## Estado de Git revisado el 02/11/2026

Se actualizaron las referencias mediante `git fetch origin` antes de comparar.

| Rama | Estado previo a esta integración |
| --- | --- |
| `main` | Incluye el front mediante PR #3; no incluye el backend nuevo |
| `develop` | Incluye el backend mediante PR #5; le faltan los 5 commits del front |
| `feat/frontend-poc` | Coincide con su remoto; ya integrada en `main` |
| `feat/preprocesamiento-datos` | Coincide con su remoto; integrada en `develop` |
| `feat/puestos-explicitos` | Coincide con su remoto; integrada en `develop` |
| `poc/validacion-inicial` | Apunta al mismo commit que `origin/develop` y lo sigue |
| `origin/chore/configuracion-ci` | Ya es antecesora de `develop` |
| `origin/revert-1-chore/configuracion-ci` | Reversión antigua; no se incorporó en esta integración |

`main` y `develop` tienen historia divergente: 6 commits exclusivos de `main`
(los 5 del front y su merge) y 10 de `develop` (9 de procesamiento y su merge).
No había cambios locales ni commits locales pendientes de push en las ramas
originales. La revisión no confirma el estado remoto de PR abiertos ni de CI:
el conector de GitHub de esta sesión no tiene acceso al repositorio.

Los dos stashes se conservaron. El de 330 archivos contiene 299 archivos de
dependencias y 31 archivos locales/generados. El de 25 archivos contiene copias
con sufijo `2`, idénticas al código y documentación presentes en `develop`.
Ninguno se aplicó ni se borró para integrar el front.

## Verificación

Desde la raíz:

```bash
python3 -m pytest
python3 -m ruff check .
python3 -m ruff format --check .
cd frontend
npm test
npm run test:data
npm run build
npm run test:browser:ci
```

El test `test_pipeline_connection.py` ejecuta el pipeline de `HEAD` sobre una
fuente pequeña, conecta su resultado y luego reutiliza la silver. Comprueba
procedencia, esquema, conservación de la fuente y sesión idéntica al reutilizar.
Con datos reales preparados, agregar `python3 scripts/verify_connection.py`
y `npm run test:browser:real`. La evidencia histórica de la POC anterior se
conserva por separado en `EVIDENCIA_POC.md`.

### Resultado local del 02/11/2026

Verificado en macOS con Python 3.11.2, Node.js 24.15.0, pytest 9.2.0,
Ruff 0.17.3, Playwright 1.64.1 y Chrome instalado. El CI conserva Python 3.12.

- Backend: 257 tests aprobados; Ruff check y formato aprobados.
- Adaptador/análisis/conexión: 15 tests aprobados, incluyendo generación y
  reutilización de una silver del pipeline actual.
- Lógica de sesión del navegador: 6 tests aprobados; build completado.
- Navegador: 4 tests aprobados, incluida la sesión real, comparación, biblioteca,
  vista móvil, demo explícita y recuperación ante ausencia de datos.
- Ensayo real: primeras 2 regatas del paquete anterior de 100, con pipeline
  `92feb1d8aa69e187c41812725ddb6b6ef271658c`. Se conservaron 137.636 posiciones
  silver; se exportaron 83.014 posiciones de 124 barcos, en una sesión de 21,78 MiB.
- `verify_connection.py`: 83.014 posiciones y 10.494 referencias de controles
  verificadas; hashes de la fuente y silver sin cambios.

Los artefactos están en `frontend/.local/` de esta copia y quedan ignorados por
Git. `connection.json` conserva rutas, hashes y commit; `preview-real.png`
contiene la captura de la prueba de navegador. Este ensayo no acredita el
histórico de 99 regatas ni las métricas nuevas del backend.
