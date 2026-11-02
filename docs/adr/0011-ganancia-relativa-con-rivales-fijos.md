# ADR 0011: ganancia relativa con rivales y referencia fijos

Fecha: 2026-11-02. Estado: adoptado para el primer cálculo experimental de labels.

## Contexto

El puesto puede permanecer igual aunque un barco recorte distancia. Se necesita
una medida continua por tramo, resistente a la influencia aislada de un rival,
sin confundir separación lateral con pérdida de avance.

## Alternativas

- Distancia entre GPS: no representa escalones de ceñida ni las referencias de
  popa. Se reutilizan las medidas por tramo de `ranking.py`.
- Elegir vecinos en cada extremo: cambia el grupo comparado y puede producir
  diferencias por selección. Se eligen los N más próximos en avance al inicio
  y se mantienen; los empates en el límite se incluyen completos.
- Elegir solo rivales presentes en ambos extremos: consulta disponibilidad
  futura al formar el grupo y puede sesgarlo. Se selecciona al inicio y se
  informa label faltante cuando el grupo no está completo al final.
- Promedio de ganancias: más sensible a una maniobra extrema aislada. Se elige
  la mediana, guardando cada comparación individual para auditarla.
- Actualizar viento/marcas entre extremos: mezcla desplazamiento de barcos con
  cambios de referencia. Se fija la referencia inicial; una evaluación de la
  ventaja provocada por un borneo requeriría otra medida explícita.
- Un target ponderado único: requiere justificar escala y pesos. Se mantienen
  metros y puestos dentro del grupo como labels separados.
- N fijo o porcentaje sin mínimo: el primero no escala con la flota y el segundo
  deja pocos rivales en flotas pequeñas. El entrenador aprobó 20 % de los rivales
  con mínimo 8, sin techo fijo; se limita solo a los rivales existentes. Usar la
  población instantánea haría variar N con las pérdidas GPS: se exige el tamaño
  declarado de la flota de la regata, independiente de ambos snapshots.

## Decisión

Una función nueva, `relative_gain_between_snapshots`, recibe dos snapshots
preparados de la misma flota/pierna y devuelve las filas iniciales con labels y
evidencia. Reutiliza el cálculo de puestos, sin duplicar geometría, interpolar,
seleccionar automáticamente tramos ni cambiar el esquema silver.

`fleet_size` es obligatorio y N se deriva de esa población, con porcentaje y
mínimo configurables. Se registran los tres parámetros y N en cada resultado.
Con menos de N rivales comparables se informa faltante; no se reduce el grupo
silenciosamente. El horizonte se registra desde los tiempos recibidos. En
ceñida se proporciona el viento inicial, que puede provenir del estimador por
bisectriz existente. No se usa la estimación del final para modificar el inicio.
Se conservan todos los controles y flags de las fuentes, y se rechaza rescatar
filas finales inválidas por medio de una referencia inicial utilizable.

## Consecuencias

Se pueden probar ejemplos pequeños y trazables antes de exportar el histórico.
La política estricta de grupo completo pierde cobertura con muestreos no
sincronizados; esto queda visible en vez de reducir silenciosamente N.
El cambio de puesto se refiere al mismo grupo fijo, no a toda la regata.
El valor mide resultado relativo, no mérito causal ni calidad de una maniobra.
Los labels y su evidencia futura deben quedar fuera de las entradas del modelo.
La cobertura con el porcentaje/mínimo aprobados, el horizonte y la utilidad de
mantener la referencia inicial requieren validación antes de definir el dataset
de entrenamiento. El piloto proporcional pasó de 4 a 13 labels incompletos al
ampliar de 3 a 14 rivales en la misma ventana; no se relajó el requisito de
integrantes completos.
