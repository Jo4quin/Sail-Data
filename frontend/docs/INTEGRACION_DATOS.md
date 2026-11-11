# Procesamiento y análisis descriptivo

> Actualización 10/11/2026: el flujo vigente de Melilla, sus métricas y comandos
> están en [Integración de puestos](INTEGRACION_PUESTOS.md). Este documento
> conserva el alcance y las decisiones de la POC anterior.

Versión: `gps-descriptive-1`. Implementación: `frontend/scripts/analytics.py`.
Este documento define las transformaciones y los indicadores utilizados por la
POC. Los campos y unidades se especifican en [contratos](CONTRATOS_DATOS.md);
los conteos y pruebas se presentan en [evidencia técnica](EVIDENCIA_POC.md).

## Procedencia y adaptación

El pipeline GPS `c5cf97cd9ee46fd5b7e0d2a5c66d3d36184b8a39` produce silver y
un informe con hashes. El adaptador verifica esa salida y los metadatos antes
de convertirla en una sesión JSON. Los originales se conservan sin cambios.

Las coordenadas limpias se proyectan a metros para visualización y acercamiento
aproximado a marcas. No se calcula VMG ni efecto causal. Los controles se unen
con el recorrido por `positioned_item_id`: el `control_id` de las posiciones
puede reflejar el último uso de un elemento compartido entre largada y llegada.
Las referencias al registro original permiten verificar cada posición.

## Muestreo, filtros y reproducción

- Por cada barco se conserva la primera observación existente de cada intervalo
  de cinco segundos, más los cambios de pierna y segmento. No hay interpolación.
- Tiempos duplicados, metadatos faltantes o hashes inconsistentes producen error;
  nunca reemplazan una sesión válida por una salida parcial.
- El replay toma la última observación disponible, hasta diez segundos de edad;
  nunca adelanta al barco a un punto futuro. Los huecos y cambios de segmento
  cortan las líneas. Un rumbo ausente se dibuja como punto, no como flecha al norte.
- La vista inicial muestra piernas confirmadas cuando existen para el barco.
  `Todo el GPS` permite ver el registro completo, incluido lo posterior al último
  control. La duración del registro puede superar la duración de la regata.
- El encuadre se ajusta a los barcos seleccionados y al filtro. Las líneas
  punteadas muestran sus trayectorias completas para revisión retrospectiva;
  las continuas muestran el recorrido hasta el instante del replay.
- Medias, máximos y conteos describen las muestras cargadas para la vista. No
  equivalen necesariamente al agregado sobre todos los puntos originales.

La silver y sus piernas son retrospectivas. Que una velocidad sea observada
no convierte el conjunto en variables causales aptas para un predictor online.
La dirección/intensidad del viento, la validación de maniobras y el predictor
siguen pendientes. El eje y los candidatos de giro son exploratorios.

## Definición del análisis descriptivo

La ganancia se calcula cada 5 s para la ventana **[t−60, t]**. Para cada barco,
se mide la reducción de distancia a la próxima marca, fijada en su posición al
inicio de la ventana. Se resta la mediana de ese avance en una cohorte de al
menos tres barcos que permanecen en la misma pierna y segmento durante toda
la ventana. Se rechazan huecos >10 s, observaciones con más de 5 s de antigüedad,
piernas desconocidas, cambios de pierna y desplazamientos del control >30 m
entre extremos. La cifra puede asociarse a una muestra GPS hasta 5 s posterior;
`gainAt` conserva el tiempo exacto de cierre. No es ranking oficial ni predicción.

Para controles se usa la última posición conocida, con antigüedad máxima de
30 s; se omite una observación con salto instantáneo >6 m/s respecto de la
anterior. Las líneas con dos extremos necesitan ambos. Las posiciones se
exportan cada 5 s. Este filtro es conservador, no una validación física de boyas.

Los giros candidatos comparan la media circular de rumbos de [t−20,t−10] con
[t−5,t], al menos dos muestras en cada grupo, velocidad ≥1 kn y concentración
circular ≥0,95. Se muestran cambios entre 40° y 150°, separados por al menos
45 s. Se excluyen cambios de pierna y discontinuidades; no se afirma que sean
viradas o trasluchadas. El debrief conserva mayor ganancia, mayor pérdida y dos
giros destacados separados al menos 90 s.

El eje experimental agrupa los rumbos de una misma pierna en los últimos 120 s,
con actualización cada 30 s y velocidad ≥1 kn. Requiere ≥20 observaciones y
≥4 barcos, dos grupos separados entre 45° y 135°, al menos 20% de muestras y
dos barcos por grupo, y dispersión RMS ≤18°. Si no cumple, se abstiene. Usa la
bisectriz circular módulo 180°. La dispersión describe los rumbos, **no un
intervalo de confianza del viento**. No hay validación externa ni velocidad del
viento; también pueden influir corriente, maniobras y decisiones de navegación.

La idea de usar la bisectriz de rumbos de ambas amuras tiene un antecedente en
[Multi-Sensor System for Analysis of Maneuver Performance in Olympic Sailing](https://doi.org/10.3390/app15158629).
Ese estudio usa secciones identificadas de navegación y una referencia de
viento; nuestro agrupamiento automático y sus umbrales son una heurística propia
que todavía requiere validación. No se transfiere su precisión a esta POC.

## Alcance de los indicadores

Las definiciones anteriores son las implementadas en la versión evaluada. Su
utilidad táctica requiere revisión de dominio. La dirección/intensidad del viento,
la clasificación confirmada de maniobras y el predictor no están validados.
El [protocolo de evaluación](VALIDACION_POC.md) define cómo comprobar esas hipótesis.

Una modificación de la definición de ganancia, filtros o estimación requiere
versionar el análisis y revisar contratos, etiquetas y pruebas. La capa de
visualización consume los resultados a través del adaptador; la ubicación actual
del módulo es provisional y puede cambiar al consolidar el procesamiento.
