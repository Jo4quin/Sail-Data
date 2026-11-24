# Arranque descriptivo desde un clon independiente

Ensayo completado el 23/11/2026 sobre el commit limpio
`093fe297a1d480402db41807c557da707948fd9b` de `docs/cierre-entrega3`.
Procedimiento: [guía de arranque](../../frontend/docs/ARRANQUE_LIMPIO.md).
Datos y hashes: [evidencia estructurada](evidencia-arranque.json).

## Qué se probó

Se creó un clon local con `git clone --no-local --single-branch --branch
docs/cierre-entrega3`, con objetos Git independientes, sin alternates. Se creó
una `.venv` nueva, se instalaron los requisitos versionados y se ejecutó `npm ci`.
No se copiaron sesiones, cachés de análisis, `node_modules` ni revisiones de otra
instalación. Python 3.12.16, Node 24.15.0 y macOS ARM64; Chrome ya estaba instalado.
Se puede reutilizar la caché de descargas del gestor de paquetes: eso no reutiliza
los resultados de procesamiento.

Desde la raíz del clon, después de crear `.venv`:

```sh
.venv/bin/python frontend/scripts/reproduce.py --bundle data/poc/sail-data-poc-v1.zip --browser
```

El ZIP incluido es el publicado por Joaquín en #14. SHA-256:
`e9b0f777f3f89f3ae6f211a0d803b63035456a087ec91270ec1ffd4f0523e40c`.
Se extrajeron y verificaron las ocho entradas; el flujo recalculó las dos regatas,
pasó ambos verificadores, construyó el frontend y pasó la prueba real en Chrome.
La prueba abrió catálogo, replay, resumen y maniobras, guardó una revisión y
comprobó su lectura tras recargar. Quedaron cero revisiones de prueba.

| Resultado | Cantidad |
| --- | ---: |
| Regatas con análisis / campeonatos | 2 / 2 |
| Regatas GPS pendientes / no disponibles | 0 / 0 |
| Puntos publicados | 30.072 |
| Ganancias contrastadas con el backend | 19.484 |
| Cuadros de viento verificados | 747 |
| Candidatos a maniobra / pasos de control | 1.770 / 447 |

GPS/piernas tomaron 6,60 s; flota 52,07 s; maniobras 9,16 s. Estos tiempos
excluyen instalación, verificadores, build y navegador; no son la duración total
del arranque ni una promesa para otra máquina. La medición de 99 regatas está
[documentada aparte](../../deployment/evidence-history.json).

## Repetición y comparación

Se repitió en una salida inexistente, sin reutilizar cachés de análisis:

```sh
.venv/bin/python frontend/scripts/reproduce.py --bundle data/poc/sail-data-poc-v1.zip --output tmp/reproduction-repeat --skip-install
```

Ambos verificadores volvieron a pasar. Los cuatro archivos de sesiones/maniobras
tuvieron **SHA-256 idénticos**, con los mismos 63 hashes fuente y runtimes.
La segunda corrida no repitió el navegador; el primer informe conserva
`browser_verified: true`, el segundo `false`. Ambos informes permanecen en el
clon de prueba y sus hashes están en la evidencia versionada.

Los bytes de estas salidas macOS difieren de los del ensayo Docker Linux previo
`1ed2728`. Se compararon los cuatro JSON completos: las diferencias se limitan a
campos de punto flotante; estructura, enteros, etiquetas y faltantes coinciden.
La evidencia conserva los conteos y máximos observados por archivo. No se fija
una tolerancia nueva ni se modifica el algoritmo para igualar esos bytes.
No se promete identidad binaria entre plataformas; la repetición idéntica
acreditada aquí usa el mismo entorno.

## Alcance y pendientes

- Es un clon independiente **local en la misma computadora**, no un clon remoto
  de otra persona ni una verificación final en Windows.
- El workflow nuevo `reproduction.yml` prepara dos regatas reales y prueba el
  navegador en Ubuntu/Windows. Falta publicar la rama y conservar sus runs; no
  se atribuye a este workflow el resultado de CI de otra versión.
- Este commit integra el flujo descriptivo #13 y el paquete #14 con operación.
  No incluye el modelo nuevo ni completa la unificación de las ramas del producto.
- Joaquín todavía debe publicar el punto 4. Después se incorporan sus comandos,
  contrato y pruebas, se revisan sus ADR/SRD y se repite el arranque completo.
- El resultado verifica software y datos; no certifica exactitud náutica,
  ganancia causal ni utilidad predictiva.

La documentación añadida después del ensayo referencia este SHA explícitamente;
no se presenta como un ensayo de otro commit por haber actualizado un texto.
