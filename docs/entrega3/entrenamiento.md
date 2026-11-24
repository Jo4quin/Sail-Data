# Reproducción del entrenamiento de Entrega 3

Se ejecutaron dos corridas completas con el código de Joaquín, sin cambiar el
modelo activo. Ambas reconstruyeron features desde el histórico original y los
labels publicados; no reutilizaron el archivo de ejemplos de la primera corrida.
Los dos modelos JSON, ejemplos y predicciones son idénticos byte por byte.
Parámetros y métricas coinciden con los publicados dentro de tolerancia absoluta
`1e-9`. [Informe verificable](evidencia-entrenamiento.json).

| Partición | Ejemplos | Regatas | Campeonatos con ejemplos |
| --- | ---: | ---: | ---: |
| Entrenamiento | 85.700 | 48 | 12 |
| Validación | 30.652 | 17 | 4 |
| Test histórico | 33.613 | 19 | 4 |

La variante elegida por validación es Ridge GPS + viento. Su MAE medio por regata
en test es **3,308 m** frente a **3,200 m** de VMG atenuada y **3,381 m** de cero.
Se conserva el resultado como evidencia exploratoria. Los campeonatos del test
ya se examinaron y actualmente faltan regatas nuevas. La entrega aplica la
contingencia del roadmap y conserva el piloto con la hipótesis predictiva sin
validar. [Alcance de Entrega 3](cambios-prd.md#3-alcance-de-cierre-de-entrega-3).

## Insumos transportables

Paquete preparado: `entrega3-training.zip`, 328.196.742 bytes. SHA-256:

```text
f67349be4604f8c7303bc55449a71773344908b1dfb10d674572803daefb6aee
```

Contiene ocho archivos fuente, el catálogo, el informe y 89 sesiones analizadas.
De esas sesiones, 84 aportan ejemplos utilizables. Es un paquete para entrenamiento,
no una biblioteca de replay completa con maniobras/revisiones. No contiene claves,
cachés del usuario ni dependencias. El exportador verifica los hashes antes y
después de archivarlos; el importador comprueba contenido y rechaza rutas extrañas,
archivos alterados y salidas existentes.

Julia conserva el ZIP en `tmp/entrega3-training.zip` de la copia del PR #18. Se
entrega por un canal privado junto con su checksum. No está incluido en Git ni se
subió a otro servicio. Para generar otro paquete desde una biblioteca verificada:

```sh
python deployment/training_bundle.py export --library /ruta/biblioteca --archive /ruta/entrega3-training.zip
```

La extracción local tiene hashes diferentes de los insumos Windows registrados
en el informe histórico de `experiments/predictor/results`. Por eso no se afirma
que el ZIP sea aquel archivo original: se acreditan los insumos concretos de esta
reproducción, las dos corridas y la equivalencia numérica obtenida.

## Repetir en otra computadora

Desde la raíz del commit de entrega, con Python 3.12 y el entorno virtual activo:

```sh
python -m pip install -r requirements-dev.txt -r experiments/predictor/requirements.txt
python deployment/training_bundle.py import --archive /ruta/entrega3-training.zip --sha256 f67349be4604f8c7303bc55449a71773344908b1dfb10d674572803daefb6aee --output output/training-input
python -m experiments.predictor.run --library output/training-input --output output/training-a
python -m experiments.predictor.run --library output/training-input --output output/training-b
python -c "from pathlib import Path; from experiments.predictor.results.verify import verify; verify(Path('output/training-b'), Path('output/training-a')); print('Dos corridas verificadas')"
```

Usar directorios nuevos. La importación solo cambia la ruta absoluta `report.dataset`;
conserva las entradas, los labels y su procedencia. No instala ni activa los nuevos
modelos en la aplicación. El entrenamiento guarda particiones, versión, parámetros,
predicciones, métricas, hashes y causas de exclusión. Los resultados individuales
son archivos locales; el informe versionado omite los ejemplos completos.

Para reproducir la publicación/serving del modelo existente, seguir la
[guía de arranque](../../frontend/docs/ARRANQUE_LIMPIO.md). Para actualización,
promoción y recuperación, consultar [F007](../../frontend/docs/adr/F007-predictor-reproducible-y-publicacion.md)
y el [SRD](SRD.md). La evaluación de generalización queda diferida hasta disponer
de regatas de campeonatos nuevos.
