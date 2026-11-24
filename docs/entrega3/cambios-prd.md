# Evolución respecto del PRD y justificación de decisiones

Fecha: 21/11/2026. Cierre documental del punto 1 de la entrega 3.
Fuente original y alcance completo: [matriz del PRD](requisitos.md).
Versiones y evidencia: [seguimiento](README.md) y
[revisión de los PR](revision-prs.md).

Se mantienen los imprescindibles del PRD. Este documento explica el diseño
observado y sus motivos documentados; no presenta un piloto como producto
terminado, no cambia las reglas de Joaquín y no aprueba reducciones de alcance.

## 1. Decisiones existentes con motivo verificable

### Ganancia relativa y puestos separados

El PRD pide detectar ganancias/pérdidas respecto de la flota, sin fijar una
fórmula única. La implementación mide ganancia frente a rivales seleccionados
al inicio por cercanía en avance: 20 % de los rivales de la flota declarada,
redondeado hacia arriba, mínimo 8 y limitado por esa población; incluye empates
en el corte. Las pérdidas de GPS no reducen ese número: si faltan rivales
comparables, se informa una ganancia no disponible.
Mantiene las identidades y la referencia geométrica durante la ventana y toma
la mediana de las ganancias individuales. El cambio de puesto se conserva aparte.

**Motivo documentado:** un barco puede recortar metros sin adelantar; cambiar
los vecinos entre extremos introduciría variaciones por selección, y la mediana
reduce la influencia aislada de un rival. Fijar viento/controles permite medir
desplazamiento con una misma referencia. Si falta un rival requerido, se conserva
el motivo de indisponibilidad en lugar de reemplazarlo consultando el futuro.

Es una precisión del cálculo pedido en el PRD, no la eliminación de la evolución
relativa. No es puesto general entre piernas ni prueba de mérito causal.
Fuente: [ADR 0011](../adr/0011-ganancia-relativa-con-rivales-fijos.md).

### Referencia de largada conservada

El origen de la primera pierna usa la geometría disponible al dar la señal de
largada. Los datos originales se mantienen y otras visitas a la marca conservan
su política temporal.

**Motivo documentado:** en Melilla una marca se movió realmente después de la
salida; usar su posición posterior modificaba artificialmente el recorrido que
los barcos ya habían comenzado. Si la referencia inicial no cumple sus controles
de calidad, el caso queda pendiente; no se inventa una referencia futura.
Fuente: [ADR 0014](../adr/0014-referencia-de-largada.md).

### Bisectriz cuando hay dos bordadas; conservación cuando falta una

El estimador actual conserva el último viento cuando no encuentra ambas
bordadas utilizables. Antes de la primera bisectriz usa el eje provisional.

**Motivo documentado:** el seguimiento anterior de una sola bordada podía
interpretar maniobras o pocos barcos remanentes como cambios del viento y provocar
cambios de tipo de pierna. El entrenador adoptó conservar la estimación e informar
su antigüedad. Es evolución de un algoritmo interno, no supresión del estimador.
Fuente: [ADR 0016](../adr/0016-viento-sin-seguimiento-de-una-bordada.md).

### Promedio circular para tipos e instantáneo para puestos

Se mantiene INS para los escalones de ceñida y AVG, acumulado con bisectrices
utilizables, para clasificar piernas. Reach y popa no actualizan estos estimadores.

**Motivo documentado:** el promedio evita que fluctuaciones breves de una
bisectriz cambien repetidamente la etiqueta del tramo; conservar INS para puestos
mantiene su referencia específica. El promedio es circular para tratar el cruce
359°/1°. No es el experimento pendiente de ventanas de cinco segundos.

La evidencia de Melilla sobre etiquetas no se presenta como medición instrumental
de viento ni como validación de todas las regatas.
Fuente: [ADR 0017](../adr/0017-promedio-de-viento-para-etiquetar-piernas.md).

### Procesamiento separado del replay, con contratos de datos

Python prepara el análisis y el adaptador publica resultados; Node y el
navegador los sirven y representan. El PRD define un monolito modular, no un
único proceso ni una base de datos específica.

**Motivo documentado:** evitar duplicar cálculos en el navegador y volver a
procesar la regata cada vez que se mueve el reloj. Los archivos versionados y
sus hashes permiten reproducir la preparación local. Las necesidades nuevas de
operación/serving se completan en los puntos 2–5, con ADR cuando se adopte su diseño.
Fuentes: [F001](../../frontend/docs/adr/F001-modulos-y-adaptador.md) y
[F002](../../frontend/docs/adr/F002-persistencia-local.md). Esos ADR describen la
POC original; la biblioteca de generaciones posterior amplía esa realización.

## 2. Alcances de prueba que no reducen por sí solos el MVP

### Paquete de dos regatas frente al histórico de 99

El PRD mantiene una muestra objetivo de 50–100 regatas aptas. La biblioteca local
contiene 99 regatas activas y muestra explícitamente los casos sin análisis
completo. El paquete del #14 contiene Melilla Race 6 y Junior R9.

**Justificación de la muestra pequeña:** facilita distribuir entradas verificables
y probar el arranque sin entregar sesiones precalculadas. No convierte la meta
del histórico en «solo dos regatas». Falta acreditar acceso/reproducción/capacidad
de la muestra objetivo (puntos 2, 3 y 5).

El dataset necesario para repetir el entrenamiento se entrega o hace accesible
por separado: el split publicado requiere al menos cinco campeonatos, y la
prueba completa usó 84 regatas (punto 4).

### Primera ceñida y horizonte de 30 segundos

El piloto usa la ganancia del backend durante los siguientes 30 segundos y
limita sus ejemplos a la primera pierna cuando el inicio de la ventana está
clasificado como ceñida.

**Motivo documentado del piloto:** reutilizar un objetivo ya implementado y
auditable y acotar la primera prueba. El PRD no prescribe 30 ni 60 segundos;
60 segundos era una propuesta posterior de protocolo, no un requisito original.
Este experimento no demuestra utilidad en todas las piernas.

El alcance del modelo definitivo queda pendiente en el punto 4. No se supone
que el modelo de árboles tenga el mismo alcance ni se inventan sus resultados
sin consultar su código y evidencia.
Fuente: [protocolo publicado del #11](https://github.com/Jo4quin/Sail-Data/blob/436a07e3221a67032deb3eeca8bfb29da66dd7e5/experiments/predictor/README.md).

### Detección automática complementada con revisión humana

El #10 conserva un detector automático y agrega confirmación/descarte. Los
indicadores describen velocidad de entrada/mínima/salida, recuperación y avance
relativo durante la maniobra. El avance usado para maniobras tiene su propia
geometría y no debe confundirse con el label de ganancia del predictor.

**Motivo documentado:** los giros GPS necesitan distinguirse de maniobras
confirmadas; huecos o ausencia de viento no se completan con resultados ficticios.
La revisión humana no reemplaza ni elimina el detector pedido en el PRD. Falta
evaluar calidad y documentar la interpretación de «costo» con esos indicadores
(puntos 3 y 7).

Fuente: [maniobras del #10](https://github.com/Jo4quin/Sail-Data/blob/c1ba2a6907e978dac71012951c3f9da55b70b2aa/frontend/docs/MANIOBRAS.md).

## 3. Requisitos que siguen pendientes, sin declararlos recortes

| Pendiente original o de E3 | Lo que se conserva como trabajo por hacer |
| --- | --- |
| Estado y acción para comparar resultados esperados (PRD 3.5) | El piloto de ganancia aún no lo cubre. Verificar alcance del modelo definitivo y completar la comparación en el punto 4. Comparar predicciones no demuestra por sí solo causalidad |
| Dirección de viento con una medida de confianza y validación | Definir el significado de la medida y aportar evidencia. El PRD no impone una probabilidad calibrada o un intervalo estadístico particular. Se mantiene el pendiente del punto 3 |
| Evaluación con regatas no utilizadas para ajustar el modelo | La reevaluación publicada declara que reutiliza test histórico. Separar una evaluación nueva cuando se use ese historial para tomar decisiones (punto 4) |
| Predicción accesible desde el producto | Completar serving y visualización con versiones y ausencias explícitas (puntos 4 y 5); los modelos offline no cierran ese flujo |
| Ciclo automatizado, operación y preparación cloud | Completar y verificar despliegue, salud, registros, recuperación y reversión (puntos 2 y 3) |

No se agrega como obligatorio lo que el PRD excluye: recomendaciones en tiempo
real, ruta óptima, navegación autónoma, móvil, video o soporte de todas las clases.
La intensidad del viento sigue siendo deseable condicionada a datos.

## 4. Texto para incorporar al SRD

El desarrollo conserva el objetivo de analizar telemetría histórica mediante
módulos separados de procesamiento, viento, analítica, predicción y visualización.
Las ganancias se concretaron como variación de avance frente a un grupo fijo de
rivales, separada de los cambios de puesto. La referencia inicial evita mezclar
desplazamiento de barcos con movimiento de controles o cambios de geometría.
El viento evoluciona mediante bisectrices de dos bordadas; ante falta de evidencia
se conserva el anterior, y un promedio circular se utiliza para estabilizar los
tipos de pierna sin reemplazar el viento usado para los puestos. Estas decisiones
y sus límites están registrados en los ADR 0011, 0014, 0016 y 0017.

La muestra distribuida de dos regatas permite verificar el arranque y no reemplaza
la muestra objetivo del MVP ni los datos de entrenamiento. El predictor publicado
es una primera prueba offline de ganancia a 30 segundos en primera ceñida: la
comparación de acciones, la definición/verificación de confianza del viento y
el flujo integrado de inferencia continúan pendientes. Las revisiones humanas
complementan las detecciones automáticas de maniobras. Los resultados se presentan
como estimaciones descriptivas o predictivas dentro de su alcance, sin atribuir
causalidad o validación instrumental que no haya sido demostrada.

## 5. Si después se acuerda un recorte

Registrar en la fila correspondiente: requisito/página del PRD, propuesta
concreta, motivo basado en evidencia, impacto para el usuario, alternativa o
contingencia, personas que lo acordaron, fecha y estado de aceptación docente
cuando corresponda. Incorporar ese acuerdo al SRD y al ADR pertinente.

Hoy no se registra la eliminación de un imprescindible ni una aprobación
docente. Conservar un faltante visible permite cerrar la **revisión documental**
del punto 1 mientras se ejecutan los puntos restantes.
