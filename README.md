# Sail-Data

Proyecto de análisis táctico de regatas a partir de telemetría GPS.

## Dataset

La fuente actual es el historial público de replays de **TracTrac**, con una
muestra histórica de 100 regatas de Optimist. Los datos se obtuvieron mediante
extracción automatizada del catálogo y descarga y decodificación de los archivos
que consume el visor; no mediante un export oficial ni scraping de imágenes.

El dataset completo se distribuye por separado del repositorio. La ubicación
compartida y la versión de descarga todavía están pendientes de definir.

Consultar [la descripción del dataset y las instrucciones de obtención](docs/dataset.md)
para conocer su cobertura, tablas, unidades, limitaciones y comandos de extracción.

## Procesamiento: primer bloque de diagnóstico

El código nuevo está en `sail_data/`. Este primer bloque **diagnostica**, sin
limpiar ni producir todavía silver o features. Usa solamente la biblioteca
estándar de Python 3.12 o posterior. No depende del repositorio anterior.

El siguiente bloque ya incorpora tres funciones de limpieza en
[`sail_data/cleaning.py`](sail_data/cleaning.py): preparación temporal,
detección de velocidades por pierna y reconstrucción acotada de velocidades.
Consultar [sus reglas, uso y resultados](docs/cleaning.md). Todavía no hay una
ejecución completa de silver: el detector requiere primero asignar piernas
confiables a la telemetría. El comando siguiente sigue siendo solo diagnóstico.

Instalación y verificaciones en PowerShell, desde la raíz:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.\.venv\Scripts\python.exe -m pytest
.\.venv\Scripts\python.exe -m ruff check sail_data tests
.\.venv\Scripts\python.exe -m ruff format --check sail_data tests
```

Si `python` apunta al alias de Windows Store, usar un intérprete instalado
(`py -0p` permite listarlos). Si el entorno restringe el directorio temporal,
ejecutar pytest con `--basetemp tmp/pytest-local`; esa carpeta debe reservarse
exclusivamente para archivos temporales de pytest.

Primero ejecutar un subconjunto de **regatas completas**, en el orden del archivo:

```powershell
.\.venv\Scripts\python.exe -m sail_data.diagnostics output/dataset/tractrac_raw_optimist_history output/diagnostics/mi-subconjunto --max-races 2
```

Luego, para las 100 regatas:

```powershell
.\.venv\Scripts\python.exe -m sail_data.diagnostics output/dataset/tractrac_raw_optimist_history output/diagnostics/mi-historico
```

La carpeta de salida debe ser nueva y estar fuera de bronze. Consultar
`diagnostic.json`: incluye parámetros, hashes SHA-256 de los archivos usados,
manifiesto original, versión/hash del módulo y perfiles por `(race_id,
competitor_id)`. Los conteos, rangos, histogramas temporales y referencias a
registros permiten revisar hallazgos sin modificar la fuente. Un faltante en
`m_raw` es un dato de completitud, **no un rechazo de la posición**.

Las reglas y limitaciones están en [diagnóstico inicial](docs/diagnostics.md);
la decisión de procesamiento está en [ADR 0001](docs/adr/0001-diagnostico-inmutable.md).
CI ejecuta pytest y Ruff con las versiones de `requirements-dev.txt`. Los datos,
informes regenerables, entornos y cachés están excluidos de Git.
