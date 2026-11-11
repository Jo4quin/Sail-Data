# Viento, puestos y ganancias en el histórico

## Referencia inicial confirmada

El 10/11/2026 Julia corrigió la indicación anterior sobre posibles excepciones:
«fijate en realidad todas empeizan en cenida». Esta confirmación se aplica a las
99 regatas activas. Queda registrada en
[`config/upwind-references.json`](../config/upwind-references.json), en el reporte
de cada regata y en la procedencia visible del análisis.

Se declara **solo la primera pierna como ceñida inicial**, con índice 0. No se
fija toda la secuencia de tipos ni se supone constante la dirección del viento.
El cálculo sigue usando el backend vigente: bisectriz y viento conservado,
INS para puestos, AVG para clasificar las piernas siguientes. Reach y popa no
aportan rumbos a ese estimador. No se agregó la estimación en popa ni el experimento
de promediar viento en ventanas de 5 segundos.

La confirmación del recorrido no valida la dirección estimada contra un
instrumento ni los puestos contra resultados oficiales. Los puestos siguen
siendo por pierna; no hay puesto general entre piernas ni predictor.

## Ejecución local

Con el catálogo GPS preparado, desde `frontend/`:

```sh
npm run analyze:library
npm run verify:library
npm run verify:analysis
npm run dev
```

El cálculo lee la ruta del dataset y sus hashes desde el reporte de la biblioteca.
No necesita seleccionar archivos nuevamente. Procesa dos regatas en paralelo;
para menor uso de memoria, `npm run analyze:library -- --workers 1`.
Para recalcular una sola regata: `npm run analyze:library -- --race <UUID>`.

Cada regata pasa por preparación, sincronización a 1 s, viento, clasificación,
puestos y ganancias frente al grupo fijo de rivales de los últimos 30 s.
La población se obtiene de los barcos de su clase seleccionada. Una selección
que mezcle clases se rechaza; no se comparan flotas diferentes silenciosamente.

Las sesiones grandes usan cuadros de visualización cada 10, 15 o 30 s; las demás,
cada 5 s. El intervalo se registra en `source.samplingSeconds` y se muestra en
la procedencia y la tarjeta de viento. Esto reduce el tamaño cargado por el
navegador sin reducir la frecuencia del cálculo del viento a 1 s ni cambiar la
ventana de ganancias de 30 s. Los valores vencen al terminar su cuadro; no se
interpolan direcciones, puestos ni ganancias. Los huecos y cambios de segmento
se mantienen. El tamaño máximo continúa siendo 32 MiB por sesión.

## Conservación y reanudación

`.local/analysis-cache/<hash>/<race_id>/` conserva sesión, reporte y evidencia
comprimida por regata. La clave depende de fuente, código y referencias declaradas.
Una nueva ejecución con esas mismas entradas verifica los hashes y reutiliza
regatas terminadas. No requiere repetir el histórico después de una interrupción.

Al terminar se crea una nueva generación de biblioteca. Las sesiones anteriores
siguen disponibles en disco; las regatas no procesadas se enlazan sin duplicar sus
archivos. El catálogo cambia atómicamente y solo si no se modificaron las fuentes,
el código, la configuración ni el catálogo de partida durante el procesamiento.
Si una regata falla, conserva su sesión anterior y el reporte registra el motivo.

Para una excepción futura, el archivo de referencias admite:

```json
{
  "confirmed_at": "2026-11-10",
  "default": {"leg_index": 0, "confirmation": "Primera pierna confirmada de ceñida"},
  "races": {
    "UUID-DE-REGATA": {"leg_index": 2, "confirmation": "Pierna 3 confirmada por el entrenador"}
  }
}
```

Las referencias no se deducen del propio eje usado como viento. Sin una referencia
expresamente declarada, el comando no inicia el cálculo de esa regata.

## Verificación

`verify_library.mjs` comprueba todos los archivos servidos: hashes, identidad,
esquema, disponibilidad y conteos. `verify_library_analysis.py` contrasta cada
punto mostrado y cada cuadro de viento con la evidencia producida por el backend,
incluyendo metros y puestos ganados, grupo de comparación y ventana final de 30 s.
Comprueba también la integridad de las fuentes y la referencia declarada.

Las pruebas automáticas incluyen referencia obligatoria y excepciones por regata,
un flujo real pequeño desde los CSV hasta el catálogo, reanudación, conservación
de la generación anterior y vencimiento de los cuadros de 15 s. También prueban
que reducir cuadros de pantalla no elimina actualizaciones intermedias del viento.

## Resultado de la ejecución

Se publicaron **89 regatas con análisis** y se conservaron **10 con GPS** por
ausencia de geometría y observaciones utilizables en la primera ceñida. La
Race3 de Japón 2023 está entre las regatas analizadas. El catálogo mantiene
las 99 regatas y explica la causa en las sesiones que no pudieron calcularse.

La biblioteca final contiene 2.007.789 puntos de visualización y los análisis
incluyen 1.309.385 ganancias de 30 segundos calculadas. Se conserva evidencia por
regata; estos conteos no certifican exactitud náutica.

Regatas que requieren revisar los datos de controles:

- Japan Optimist National Team Qualifying Regatta · Race 5 (`76d276f0-ea48-013e-ca92-04421a259aad`).
- XVIII Trofeo Euromarina Optimist Torrevieja 2026 · Race 5 YELLOW (`8ac438f0-e161-013e-893f-04421a259aad`).
- XVIII Trofeo Euromarina Optimist Torrevieja 2026 · Race 5 BLUE (`48889a40-e161-013e-850a-04421a259aad`).
- Campeonato De España Por Equipos De Autonomías 2025 Clase Optimist · Prueba 61 (`992ecb90-35bd-013e-cc12-04421a259aad`).
- OPTIMIST WINTER TRAINING · SAIL FAST CUP Race4 (`dbe21f20-c807-013d-fcf5-04421a259aad`).
- OPTIMIST WINTER TRAINING · SAIL FAST CUP Race3 (`db53a260-c807-013d-fc94-04421a259aad`).
- OPTIMIST WINTER TRAINING · SAIL FAST CUP Race2 (`daaeab60-c807-013d-fc33-04421a259aad`).
- OPTIMIST WINTER TRAINING · SAIL FAST CUP Race1 (`a15b49c0-c807-013d-fbd1-04421a259aad`).
- OPTIMIST WINTER TRAINING · SAIL FAST CUP T02 (`c4dcb8f0-c7e7-013d-fab8-04421a259aad`).
- 2024 OPTIMIST JAPAN CHAMPIONSHIP · Race5 N (`d8a33460-6f52-013d-b3df-342e996a9920`).
