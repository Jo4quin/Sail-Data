# Resumen comparativo por pierna

La pestaña **Resumen por pierna** compara los mismos barcos seleccionados en el
replay (hasta tres). Permite elegir uno como referencia, muestra también la
diferencia con el primer paso de la clase y abre la pierna de cada barco en el
replay. El botón **Exportar resumen**, dentro de esta pestaña, descarga estas
métricas por pierna en CSV; en las otras vistas conserva su exportación anterior.

## Definiciones acordadas

- **Duración:** primera pierna desde la señal de largada declarada hasta el
  primer control; siguientes, entre los pasos de cada barco. No se usa el inicio
  del registro GPS como largada. Si falta un límite, la duración queda vacía.
- **Distancia medida:** suma de desplazamientos geodésicos entre posiciones
  limpias consecutivas, antes del muestreo para pantalla. Solo intervalos de
  hasta 10 segundos dentro del mismo segmento. En un límite de pierna se toma
  la fracción temporal del intervalo, suponiendo velocidad uniforme dentro de
  ese intervalo corto. No se extrapola ni se unen huecos o posiciones inválidas.
- **Cobertura GPS:** segundos cubiertos por esos intervalos / duración de la
  pierna. Se muestran porcentaje y tiempo cubierto; una distancia parcial no se
  presenta como distancia total. Una cobertura de 100% no certifica precisión GPS.
- **Velocidad media GPS:** distancia medida / segundos cubiertos, en nudos.
  No es el promedio aritmético de muestras ni velocidad sobre el agua. Si no
  existe tiempo cubierto, distancia y velocidad quedan vacías; reposo válido es 0.
- **Puesto al pasar:** orden de los tiempos registrados en ese control entre
  participantes de la misma clase. Incluye participantes con paso válido aunque
  carezcan de posiciones visualizables. Empates exactos reciben 1, 1, 3. Se
  muestra el número de pasos disponibles, no se supone que esté toda la flota.
  No incorpora penalizaciones ni reemplaza resultados oficiales.
- **Diferencia con referencia:** tiempo de paso del barco menos tiempo de paso
  del barco seleccionado. Positivo significa después; negativo, antes.
- **Cambio con referencia:** diferencia final menos diferencia inicial,
  equivalente a duración del barco menos duración de referencia. Un valor
  negativo se muestra como «Recuperó» y uno positivo como «Perdió».
- **Diferencia con el primero:** tiempo de paso menos el primer paso registrado
  en la misma clase. Su cambio compara las brechas al origen y destino. El
  primero y la población disponible pueden cambiar entre controles; no es una
  comparación contra un rival fijo. En la primera pierna la brecha inicial es 0.

Los pasos se validan con las reglas existentes de `assign_legs`: secuencia,
identidad del control, tiempos crecientes y ausencia de duplicados. La secuencia
distingue visitas repetidas a una boya. Un paso final válido permite mostrar
puesto y brecha aunque falte el paso de origen; en ese caso duración, recorrido
y cambio de brecha permanecen vacíos. La primera pierna puede usar la señal
de largada sin necesitar un cruce individual registrado. Pasos anteriores a la
señal no producen métricas de una pierna posterior.

## Procesamiento e integración

`sail_data.leg_summary.build_leg_summary` recibe telemetría preparada de máxima
resolución, metadatos, participantes, recorrido y pasos. No depende de viento,
puestos instantáneos ni ganancias de 30 segundos. Nunca suma esas ventanas.

Las preparaciones de biblioteca GPS, análisis completo y piloto de Melilla
incluyen el campo opcional `race.legSummary`, con versión `leg-summary-1`,
`firstLegStart=gun`, `maxGpsGapS=10` y registros por barco/clase/pierna. Los
tiempos se conservan en milisegundos UTC; distancias en metros; cobertura entre
0 y 1. Los resúmenes conservan referencias a los registros de pasos. El frontend
valida coherencia de tiempos, cobertura, velocidades y población de puestos.
Una sesión antigua sin este campo conserva su replay y muestra que el resumen
no está disponible; no se reconstruye desde sus cuadros reducidos.

Para agregar el resumen a una biblioteca existente, sin recalcular el viento ni
cambiar los valores tácticos ya publicados, ejecutar desde `frontend/`:

```sh
npm run summarize:library
npm run verify:library
```

En Windows también se puede ejecutar desde la raíz:

```powershell
.venv/Scripts/python.exe frontend/scripts/summarize_library.py
```

El comando verifica los hashes de fuente, prepara cada regata y escribe una
nueva generación. Conserva el resto de las sesiones y la evidencia previa;
actualiza hashes y tamaños, y registra los hashes del código del resumen por
separado. Solo cambia el catálogo al completar todas las regatas y verificar
que no cambiaron las fuentes, el código o el catálogo inicial. Una interrupción
deja disponible la generación anterior. La reconstrucción GPS se repite, por lo
que este comando puede demorar en bibliotecas grandes.

## Verificación

Las pruebas cubren tiempos desde la señal, recortes de intervalos, huecos y
segmentos, empates, clases distintas, participantes sin GPS, pasos faltantes o
duplicados, ceros, integridad de entradas, publicación atómica, validación del
contrato, cambio de referencia, CSV y navegación al replay. Playwright comprueba
la interfaz en escritorio/móvil y, cuando hay biblioteca, con una regata real.
