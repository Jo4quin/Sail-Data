# Sail-Data · POC de análisis de regatas

La rama de integración incorpora el backend actual y admite su silver
`silver-partial-6-estimated-marks`. Para trabajar con esa versión, seguir la
[guía de integración actual](docs/INTEGRACION_SILVER_ACTUAL.md). La evidencia
numérica y el comando con el commit fijo que siguen documentan la POC anterior;
no acreditan la entrega completa del histórico de 99 regatas.

La interfaz permite seleccionar regata y barco, reproducir telemetría GPS,
comparar participantes y consultar controles y resultados descriptivos. La
versión evaluada utiliza Race 6 y Junior R9: dos regatas Optimist con 124 barcos.

La documentación técnica está en el [índice de Entrega 2](docs/README.md): SRD,
contratos, definiciones analíticas, validación, evidencia y ADRs.

## Requisitos y ejecución

Requiere Git, Node.js ≥22.16 y el paquete de datos externo
`tractrac_raw_optimist_history`. Para la conexión se recomienda Python 3.12;
la versión evaluada también se ejecutó con 3.11.2. El pipeline utilizado es
`c5cf97cd9ee46fd5b7e0d2a5c66d3d36184b8a39` y debe existir en la copia de Git.

Desde la raíz del repositorio, en macOS/Linux:

```bash
cd frontend
python3 scripts/connect_data.py --dataset "/ruta/al/tractrac_raw_optimist_history" --max-races 2 --backend-ref c5cf97cd9ee46fd5b7e0d2a5c66d3d36184b8a39
npm run dev
```

Reemplazar la ruta por la carpeta del dataset. Si `.local/session.json` ya está
preparada, basta con `npm run dev`. Abrir **http://127.0.0.1:5173** y seleccionar
la regata desde la biblioteca. No se necesitan paquetes npm para iniciar el servidor.

La [guía de ejecución](docs/ARRANQUE_LIMPIO.md) incluye clonación, obtención del
snapshot, instrucciones PowerShell y recuperación ante dependencias faltantes.
El dataset no se descarga al clonar. Su ubicación compartida y condiciones de
acceso deben definirse para la distribución de la entrega.

## Funcionalidad y alcance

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
src/                 interfaz, gráficos, validación y carga de sesión
scripts/             servidor, build, adaptador y análisis provisional
.local/              snapshot, silver, sesión y registro de conexión (ignorado)
docs/                diseño, contratos, métodos, evidencia y guía de ejecución
tests/               pruebas de datos, contrato y navegador
```

`GET /api/session` entrega la sesión persistida. `connection.json` registra la
procedencia. La importación manual de JSON permanece en memoria hasta recargar.

```bash
npm run build
npm run preview
```

El build genera `dist/` y excluye datos/backend. El servidor escucha en loopback.
Copiar solamente `dist/` a un hosting no implementa la conexión a datos. La
arquitectura y su evolución a cloud se describen en el [SRD](docs/SRD_ENTREGA_2.md).

## Pruebas y evidencia

Desde `frontend/`, en macOS/Linux:

```bash
npm ci
npx playwright install chrome
npm test
npm run test:data
npm run test:browser:ci
npm run build
```

Con las dos regatas preparadas, verificar además:

```bash
python3 scripts/verify_connection.py
npm run test:browser:real
```

Las pruebas usan Chrome y el puerto 5174. `test:browser:real` falla si falta la
sesión. El workflow incluye calidad, tests del backend y un job Frontend;
`test:browser:ci` excluye explícitamente la prueba con dataset externo.

Los resultados, versiones, hashes y enlaces a CI están en
[EVIDENCIA_POC.md](docs/EVIDENCIA_POC.md). Los tests funcionales no acreditan
precisión del viento ni desempeño predictivo.

## Datos generados

`.local/`, `node_modules/`, `dist/` y resultados de pruebas quedan fuera de Git.
La sesión está limitada a 32 MiB y 300.000 posiciones. No se incluye el dataset
completo ni los artefactos de experimentos anteriores en la distribución del código.

Referencias de interacción: [SailViewer](https://ib-sailing.com/sailviewer/) y
[Vakaros RaceSense Player](https://www.vakaros.com/blogs/news/introducing-the-new-racesense-player-view-racing-differently).
El diseño y los recursos de esta interfaz se construyeron para Sail-Data.
