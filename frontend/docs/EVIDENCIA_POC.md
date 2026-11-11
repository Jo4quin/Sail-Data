# Evidencia técnica de la POC

Evaluación local: 29/10/2026. Los resultados corresponden a las versiones y al
subconjunto indicados; no acreditan precisión del viento ni desempeño predictivo.

## Configuración evaluada

| Elemento | Versión o alcance |
| --- | --- |
| Aplicación del ensayo limpio | [`64d9e2a`](https://github.com/Jo4quin/Sail-Data/commit/64d9e2a8d06f816107299888d9bd94e7369c3a7e) |
| Pipeline GPS | `c5cf97cd9ee46fd5b7e0d2a5c66d3d36184b8a39` |
| Esquema silver / sesión | `silver-partial-2-gps` / `schemaVersion: 1` |
| Análisis descriptivo | `gps-descriptive-1` |
| Dataset | `tractrac_raw_optimist_history`, manifiesto `2026-10-13T20:54:17.175Z`, 100 regatas |
| Subconjunto | Race 6: 68 barcos; Junior R9: 56 barcos |
| Entorno local | macOS arm64, Node 24.15.0, Python 3.11.2; Python 3.12 recomendado por el backend |

## Volumen y resultados descriptivos

| Etapa | Registros |
| --- | ---: |
| Entrada al pipeline | 173.619 |
| Excluidos antes de la ventana de prelargada | 35.983 |
| Conservados en silver | 137.636 |
| Omitidos por muestreo de visualización | 54.622 |
| Posiciones enviadas al navegador | 83.014 |

| Resultado | Race 6 | Junior R9 |
| --- | ---: | ---: |
| Ventanas barco/instante de ganancia calculadas | 15.974 | 24.954 |
| Muestras visualizadas con ganancia asociada | 15.865 | 24.875 |
| Giros GPS candidatos | 312 | 546 |
| Ventanas pierna/instante de eje aceptadas / evaluadas con muestras | 33 / 190 | 67 / 330 |
| Controles únicos en el recorrido | 5 | 5 |

Los conteos describen salidas del algoritmo, no precisión ni cobertura validada
del viento. La diferencia entre ganancias calculadas y asociadas a puntos se
debe al muestreo y filtrado temporal. Las definiciones están en
[procesamiento y análisis](INTEGRACION_DATOS.md).

## Pruebas ejecutadas

| Comprobación | Resultado local | Alcance |
| --- | --- | --- |
| Lógica JavaScript | 6 pruebas aprobadas | Carga, contrato, tiempo, cortes y representación de ausencias |
| Adaptador y análisis Python | 11 pruebas aprobadas | Unidades, referencias, muestreo, ganancias conocidas, abstenciones y geometría |
| Navegador sin dataset | 3 pruebas aprobadas | Demo explícita, reproducción/comparación, recuperación y acceso de lectura |
| Navegador con dataset | 1 prueba `@real` aprobada | Dos regatas, replay, controles, comparación, momentos y ancho móvil |
| Comando real sin sesión | Fallo esperado, código 1 | Impide acreditar una prueba real omitida |
| Build | Correcto | Archivos estáticos sin dataset ni backend |
| Ruff 0.17.3 | Lint y formato correctos | Configuración compartida del repositorio |
| Backend de la rama base | 56 pruebas aprobadas con Pytest 9.2.0 | Diagnóstico, limpieza y piernas; no es la suite del snapshot GPS posterior |

Los tests sin datos se ejecutaron en una copia sin `.local/`, dependencias ni
build previos, instalando desde `package-lock.json` con `npm ci`. La prueba real
se ejecutó además sobre una sesión regenerada desde bronze en un clon limpio.

El [workflow de CI](../../.github/workflows/ci.yml) ejecuta calidad, tests del
backend y el job Frontend. Las ejecuciones remotas se consultan en
[checks de `64d9e2a`](https://github.com/Jo4quin/Sail-Data/commit/64d9e2a8d06f816107299888d9bd94e7369c3a7e/checks)
y [GitHub Actions](https://github.com/Jo4quin/Sail-Data/actions/workflows/ci.yml).
Los enlaces requieren acceso al repositorio privado. La suite de CI excluye
`@real` porque el dataset se distribuye por separado.

## Trazabilidad y reproducción

El verificador cotejó **83.014 posiciones** con silver: regata/barco, timestamps,
registros fuente, coordenadas proyectadas, velocidades y piernas. También cotejó
**10.494 referencias de posiciones de controles** con su CSV de origen y comprobó
los hashes de bronze, silver y metadatos.

La repetición desde bronze, sin reutilizar silver ni sesión anterior, produjo:

| Medida | Resultado |
| --- | --- |
| Pipeline completo y adaptador | 12,82 s según `connection.json` |
| Tamaño de sesión | 22.834.077 bytes |
| SHA-256 | `ed52d1af4dcfe58387d28832281cf16849bafb382e187c0fa6eaa8ec08738997` |
| Comparación con sesión previa | Idéntica byte a byte |

El tiempo es una medición aislada, no un benchmark ni una garantía de rendimiento.
Los manifiestos de conexión contienen rutas y duración de ejecución, por lo que
no se exige su igualdad byte a byte. No se midió RAM máxima.

## Límites de la evidencia

- El clon limpio se ejecutó en la misma Mac y con el paquete ya disponible. No
  acredita descarga autorizada ni ejecución en una segunda computadora.
- El clon de una sola rama no contenía el pipeline requerido. Se obtuvo mediante
  fetch desde la copia local del repositorio; la integración al código final y
  el acceso remoto al paquete siguen siendo dependencias de la entrega.
- Los ensayos locales no acreditan compatibilidad de la conexión real con Windows
  o Linux. La guía PowerShell es una instrucción de ejecución, no evidencia medida.
- Las ganancias son descriptivas, los giros son candidatos y el eje tiene
  ambigüedad de 180°. No hay métricas de dirección de viento validada ni predictor.

El procedimiento reproducible se encuentra en [la guía de ejecución](ARRANQUE_LIMPIO.md).
La evaluación analítica requiere aplicar el [protocolo](VALIDACION_POC.md) con
referencias y criterios definidos antes de medir resultados.
