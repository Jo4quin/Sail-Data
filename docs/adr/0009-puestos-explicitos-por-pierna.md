# ADR 0009: puestos por tipo explícito de pierna y snapshot

Fecha: 2026-11-01. Estado: adoptado para el primer bloque de puestos estimados.

## Contexto

El entrenador propone ordenar por escalones de viento en ceñida, avance sobre
una orientación común en través y distancia restante al control en popa.
Además del puesto se deben conservar diferencias en metros para representar
mejoras que no llegan a producir una pasada. El peso de esos componentes en un
target futuro aún no está definido.

## Alternativas y decisión

- **Usar una única distancia a la boya en todos los tramos:** sencillo, pero
  no respeta la comparación por escalones acordada para ceñida.
- **Usar el rumbo individual para orientar cada comparación:** introduce cambios
  de referencia por maniobras y no garantiza un orden común entre barcos.
- **Medida común por tipo explícito de tramo:** elegida. La API recibe el tipo;
  ceñida requiere viento proporcionado y los otros dos tipos no lo requieren.
  No se deduce el tipo de tramo a partir de la secuencia o del nombre de la boya.

Frente a integrar inmediatamente clasificación, viento, sincronización y puesto
global, este bloque implementa una función independiente sobre un snapshot
preparado. El contrato exige misma regata, recorrido, pierna e instante,
selección explícita de flota y geometría efectiva común. La futura sincronización
será otro bloque: aquí no se extrapola ni interpola para aumentar cobertura.

El orden usa `1 + cantidad estrictamente por delante`. Frente a desempatar por
identificador, se conservan empates exactos y se informa el tamaño comparable.
No se fija una tolerancia GPS arbitraria. Las filas no utilizables permanecen
con un motivo y no contribuyen al puesto de los demás.

## Consecuencias

Podemos comprobar puestos y brechas con ejemplos pequeños, sin inventar viento
ni clasificaciones. El método y los datos de entrada quedan identificados.
No es aún un ranking oficial de toda la regata: no resuelve barcos en diferentes
piernas, llegadas, población ausente, límites de laylines ni precisión del viento.
Una geometría calculable puede seguir siendo dudosa. El target predictivo se
definirá después, revisando qué fuentes incorporan información futura.
