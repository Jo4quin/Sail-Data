# Revisión técnica de los PR #10–#14

Fecha: 21/11/2026. Revisión asistida sobre commits identificados, con lectura de
código, pruebas locales y verificación de entradas. Los textos siguientes son
borradores para la conversación de cada PR; no se publicaron comentarios,
aprobaciones ni merges como parte de esta auditoría.

## Alcance y límites

- El #13 incluye los commits del #10. `sail_data/` y `frontend/src/` son idénticos
  entre `c1ba2a6` y `ca84dfd`; las pruebas del resumen/maniobras se ejecutaron en
  el checkout de #13, que además cambia scripts de preparación/servidor.
- El #11 y el #12 se probaron en checkouts separados de sus respectivos heads.
- Para #14 se verificó el ZIP del commit y sus ocho miembros; se utilizó ese
  paquete como entrada del ensayo de #13. No se repitió por separado cada comando
  de la guía manual del #14 sobre su propio head.
- No se ejecutó entrenamiento completo sobre el histórico: se probaron las
  rutinas de entrenamiento/selección y la integridad de los artefactos publicados.
- No se validó exactitud náutica contra anotaciones de entrenador, viento medido
  o resultados oficiales. No hubo despliegue cloud ni inferencia integrada.
- No se probó la combinación final de todos los PR. Una revisión individual
  favorable no demuestra que la entrega 3 esté completa.

## Evidencia ejecutada

| Versión | Comprobación | Resultado local |
| --- | --- | --- |
| #13 `ca84dfd` (incluye #10) | `python -m pytest -q` | 379 aprobadas |
| #13 `ca84dfd` | `python -m unittest discover -s frontend/tests -p 'test_*.py'` | 38 aprobadas |
| #13 `ca84dfd` | `npm test` en frontend | 22 aprobadas |
| #13 `ca84dfd` | `CI=1 npm run test:browser:ci` | 10 aprobadas; excluye `@real` por definición |
| #13 `ca84dfd` | `reproduce.py --bundle <ZIP verificado> --browser` | Dos regatas con análisis; una prueba real de navegador aprobada |
| #13 `ca84dfd` | Segunda preparación con `--skip-install --output <carpeta nueva>` | Cuatro artefactos idénticos por SHA-256 |
| #13 `ca84dfd` | Ruff y comprobación de formato | Aprobados, 115 archivos |
| #11 `436a07e` | `python -m pytest -q tests experiments/predictor/tests` | 375 aprobadas |
| #11 `436a07e` | Hash de `gps_model.json` y `gps_wind_model.json` frente a `report.json` | Ambos coinciden |
| #11 `436a07e` | Ruff y comprobación de formato | Aprobados, 106 archivos |
| #12 `d669972` | `npm test` | 12 aprobadas |
| #12 `d669972` | `CI=1 npm run test:browser:ci` | 7 aprobadas |
| #12 `d669972` | `npm run build` | Aprobado |
| #14 `c27f606` | SHA-256 del ZIP y tamaño/hash de cada miembro del manifiesto | ZIP y ocho entradas correctos |

Los informes de las dos preparaciones y los identificadores están en
[evidencia-local.json](evidencia-local.json). Las suites de navegador levantaron
servidores temporales propios; no reutilizaron el servidor de trabajo de Julia.
La reproducción usó Python 3.12.16 y Node 24.15.0. La prueba del modelo utilizó
sus dependencias fijadas en un entorno independiente de Python 3.12.16.

Se consultó también GitHub al terminar: todos los checks de los cinco heads
revisados estaban completados y aprobados. Sus enlaces y estados se conservan
en la evidencia. Esto es evidencia de CI, no una aprobación del PR ni una
validación científica del modelo o del viento.

## PR #10: resumen por pierna y maniobras

[Abrir PR](https://github.com/Jo4quin/Sail-Data/pull/10).

> Revisé el alcance del resumen por pierna y las maniobras de `c1ba2a6`. Probé
> esos mismos módulos sobre `ca84dfd` (#13): 379 pruebas de backend, 38 de
> adaptadores, 22 de Node y 10 de navegador sintético aprobaron. La reproducción
> con dos regatas reales también pasó: resumen, maniobras, confirmación persistida
> al recargar y apertura del intervalo en replay.
>
> La separación entre detección y confirmación humana está explícita. No encontré
> bloqueantes en el alcance probado. Esto acredita funcionamiento; la calidad de
> detección y la interpretación de los indicadores siguen requiriendo revisión
> de dominio. El #12 deberá integrarse conservando estas pestañas y su estado.

## PR #11: piloto predictivo

[Abrir PR](https://github.com/Jo4quin/Sail-Data/pull/11).

> Revisé `436a07e` como piloto offline. Aprobaron 375 pruebas Python y Ruff; los
> hashes de los dos modelos JSON coinciden con el informe. El filtro toma el tipo
> de tramo al inicio de la ventana y el ajuste de la referencia VMG se hace solo
> con entrenamiento. El informe declara correctamente exploratoria la
> reevaluación de campeonatos ya utilizados.
>
> No encontré bloqueantes en ese alcance. Para E3 queda pendiente ubicar el modelo
> de árboles mencionado, fijar el artefacto que se usará y completar serving y
> monitoreo. El paquete de dos regatas no alcanza para repetir este entrenamiento:
> la partición exige al menos cinco campeonatos. No evalué aquí una nueva corrida
> completa ni la capacidad predictiva en campeonatos nuevos.

## PR #12: mapa y debrief

[Abrir PR](https://github.com/Jo4quin/Sail-Data/pull/12).

> Revisé `d669972`: aprobaron las 12 pruebas de Node, las 7 pruebas de navegador
> sin dataset externo y el build. Las pruebas cubren la rotación conjunta de
> trayectorias, controles y rumbos, la orientación del norte, el fallback sin
> viento y el filtro del debrief por barco/pierna al abrir un momento.
>
> No encontré bloqueantes en el alcance probado. No ejecuté los casos `@real` de
> este PR ni su combinación con #10. Al integrarlos, hay que repetir las pruebas
> conservando tanto el nuevo debrief como el resumen y las maniobras.

## PR #13: reproducción

[Abrir PR](https://github.com/Jo4quin/Sail-Data/pull/13).

> Repetí `ca84dfd` en un worktree limpio de macOS ARM64, Python 3.12.16 y Node
> 24.15.0, con dependencias nuevas y el ZIP verificado del #14. Se generaron dos
> regatas con 30.072 puntos, 19.484 ganancias y 747 cuadros de viento. Pasó la
> prueba real de navegador con resumen, maniobras y revisión persistida.
>
> Recalculé en otra salida vacía, sin copiar cachés, y los cuatro archivos de
> sesiones/maniobras dieron hashes idénticos. Las suites y Ruff también pasaron.
> El ensayo respalda el arranque descriptivo en otra plataforma. Sigue pendiente
> probar el commit final integrado desde un clon nuevo y agregar ML, operación y
> demostración cloud; no interpreto este borrador como cierre de esos puntos.

## PR #14: paquete de datos

[Abrir PR](https://github.com/Jo4quin/Sail-Data/pull/14).

> Verifiqué el ZIP de `c27f606`: 3.440.886 bytes, SHA-256
> `e9b0f777f3f89f3ae6f211a0d803b63035456a087ec91270ec1ffd4f0523e40c`.
> Coinciden tamaño y hash de sus ocho entradas con el manifiesto. El mismo ZIP
> permitió preparar las dos regatas desde cero y abrir el flujo real del #13 en
> macOS. No encontré un problema de integridad en el paquete revisado.
>
> Al integrar #13 y #14 conviene dejar un único arranque documentado y actualizar
> la nota del #13 que aún dice que el paquete no tiene ubicación publicada. La
> muestra acredita corrección de la app con dos regatas; no sustituye el conjunto
> necesario para reproducir el entrenamiento del modelo.

## Cierre de esta revisión

No se detectaron errores bloqueantes en las superficies revisadas y ensayadas.
Los faltantes de entrega se registran en los siete puntos del seguimiento y no
se presentan como defectos de PRs que declaran un alcance menor. Una aprobación
debe conservar la distinción entre funcionamiento, validación de dominio y
cumplimiento integral de la consigna.
