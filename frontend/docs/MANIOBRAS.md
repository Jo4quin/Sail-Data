# Maniobras y revisión local

La pestaña **Maniobras** comparte la selección de barcos del replay. Tiene tres
secciones: viradas y trasluchadas, pasos de boya y revisión. Cada detección y
paso permite abrir su intervalo en el replay o dejar un señalamiento.

## Detección y ejecución

Se procesa la telemetría limpia original, antes de reducir puntos para mostrar
el replay. Solo se consideran maniobras posteriores al cruce individual de
largada y a la señal de salida, dentro de piernas delimitadas por pasos válidos.
Se incluyen las maniobras de boya. Los registros sin cruce individual conocido
no reciben una largada inventada.

Se buscan rumbos estables durante 5 segundos antes y después, con tolerancia de
15 grados respecto de la media circular. Las dos bandas deben ser distintas
(cambio mayor a 30 grados). Se evalúa cada segundo, usando intervalos GPS
contiguos de hasta 10 segundos dentro del mismo segmento. No se unen huecos ni
se extrapolan posiciones. La velocidad proviene de distancia GPS / tiempo.

El cruce del eje del viento por proa clasifica una virada; por popa, una
trasluchada. Cruces múltiples o ausencia de viento utilizable quedan como
**Giro sin clasificar**. Un cambio que no cruza ninguno de esos ejes no se
cuenta como virada o trasluchada. Se usa el último cuadro de viento estimado
de la sesión vigente al inicio del giro, con su fuente y antigüedad, sin
inventar viento a partir del eje del recorrido. Este es un detector inicial
para revisión humana, no una confirmación automática de la maniobra.

La tarjeta muestra velocidad media de entrada en los 10 segundos previos,
mínima durante el giro, media de salida en los 5 segundos estables posteriores
y duración del giro. La recuperación se alcanza al sostener al menos el 95 %
de la velocidad de entrada durante 3 segundos después del giro. El tiempo se
cuenta desde el inicio de la maniobra hasta el comienzo de esos 3 segundos.
La búsqueda termina al empezar la siguiente maniobra, al finalizar el recorrido
o al terminar el GPS. Un hueco produce **No calculable**; una observación
completa sin recuperación produce **No recuperó antes del límite observado**.
No se usa velocidad previa a la largada como referencia.

## Comparación con rivales

Se muestra avance ganado o perdido, en metros, a los 30 segundos del inicio y
hasta recuperar velocidad. Cada valor es la diferencia entre el avance del
barco y el avance del rival durante la misma ventana. Positivo significa ganar.
Se usa una geometría común y fija: primera geometría válida de cada pierna,
proyección sobre su eje y suma de longitudes de piernas anteriores. Permite
seguir una ventana que cambia de pierna; sin geometría suficiente queda vacía.
Este avance es distinto del puesto proyectado al viento o la distancia navegada.

Se comparan individualmente los barcos seleccionados de la misma clase y la
mediana de los 6 rivales más cercanos en avance al inicio (cantidad ajustable
entre 1 y 200). El grupo queda fijo para ambos horizontes: si falta un rival
necesario no se lo reemplaza ni se cambia el grupo para completar un resultado.
Las diferencias describen lo ocurrido, no prueban que toda la ganancia o pérdida
haya sido causada por la maniobra.

## Pasos de boya

Los pasos registrados, excluidas largada y llegada, tienen dos ventanas:
5 segundos antes para entrada y 5 después para salida. El usuario puede cambiar
el tamaño entre 1 y 60 segundos en **Parámetros de esta regata**. Las medias
ponderan el tiempo observado; una ventana incompleta muestra cobertura y
**No calculable**, sin atribuir velocidad cero al hueco.

Las referencias son el promedio de la flota de la misma clase que pasó ese
mismo control, el promedio de los 3 pasos inmediatamente anteriores y los 3
posteriores en tiempo, y cada barco seleccionado. La cantidad por lado es
ajustable entre 1 y 100. Cada barco se mide alrededor de su propio paso; no
necesariamente cruzaron bajo las mismas condiciones. La flota incluye al barco
analizado. Un vecino sin GPS conserva su lugar y no se reemplaza; cada promedio
muestra cuántos barcos aportaron velocidades válidas respecto de los elegidos.
Los empates de tiempo se ordenan por identificador para mantener determinismo.

## Revisión

Entrenadores y regatistas pueden confirmar, descartar o dejar pendiente una
detección. Por defecto, las estadísticas incluyen pendientes y confirmadas y
excluyen descartadas. Hay filtros por barco, pierna, tipo y estado.

Se puede señalar una maniobra, una boya o cualquier instante/intervalo desde
**Marcar para revisar** en el replay. Cada señalamiento admite destinatarios
escritos por nombre, observación, respuestas y estado pendiente/revisado. El
replay abre el intervalo señalado. El nombre y rol del autor se recuerdan en
ese navegador; son etiquetas, no cuentas autenticadas.

Las revisiones y parámetros se guardan en `frontend/.local/reviews/<race>.json`,
separados de las generaciones de telemetría. Solo se informa guardado después
de recibir confirmación del servidor. Se valida el contenido y se escribe de
forma atómica. La revisión tiene una versión incremental: si otra ventana la
modifica, se carga la versión actual y se solicita repetir el cambio, evitando
sobrescribirlo silenciosamente. Los borradores de comentarios se conservan en
pantalla cuando falla el guardado. Las sesiones importadas y la demo no tienen
persistencia de revisión.

**Pendiente futuro acordado:** cuentas reales, equipos entrenador/alumnos,
invitaciones, permisos compartidos para ambos roles, sincronización entre
dispositivos y notificaciones. Esta versión permite revisar en la misma
instalación; no comparte comentarios por Internet ni envía mensajes.

## Preparar o regenerar

Después de conectar y analizar la biblioteca:

```powershell
# Desde la raíz del repositorio, en Windows:
.venv/Scripts/python.exe frontend/scripts/prepare_maneuvers.py
# Una sola regata:
.venv/Scripts/python.exe frontend/scripts/prepare_maneuvers.py --race <id>
```

En un entorno con `python3`, desde `frontend`: `npm run maneuvers:library`.
El cálculo conserva resultados intermedios verificables para reanudarlo. Solo
publica una generación cuando están completos los resultados pedidos y siguen
iguales el catálogo, las fuentes y el código del detector. Guarda evidencia en
`<id>.maneuvers.json`, con hashes en el informe de la generación, y conserva
los archivos de replay sin modificarlos. La API los carga bajo demanda y
verifica el hash antes de servirlos.

Regenerar resúmenes por pierna conserva esta evidencia. Recalcular el análisis
de viento invalida las maniobras de las regatas recalculadas: ejecutar después
`prepare_maneuvers.py`. Las revisiones no se eliminan; sus decisiones se vinculan
al ID estable de barco e instante de detección. Si una nueva versión cambia
el instante o elimina una detección, su decisión antigua no se aplica a otro
evento; los señalamientos por tiempo siguen disponibles.
