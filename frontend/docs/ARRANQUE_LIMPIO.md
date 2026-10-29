# Ejecutar la POC desde otra copia

Referencia comprobada el 29/10/2026: frontend `64d9e2a` y pipeline GPS
`c5cf97cd9ee46fd5b7e0d2a5c66d3d36184b8a39`. Es una integración provisional.
Para la entrega final se debe integrar la versión acordada de Joaco a la rama
principal y actualizar este procedimiento al SHA de entrega.

## 1. Obtener código y herramientas

Requiere acceso autorizado al repositorio, Git, Node ≥22.16 y Python 3.12
recomendado por el backend. La ejecución local documentada usó Node 24.15.0 y
Python 3.11.2 en macOS arm64. Las instrucciones PowerShell se incluyen como guía;
no se afirma que hayan sido ejecutadas en Windows.

Con GitHub Desktop se puede clonar el repo y seleccionar `feat/frontend-poc`.
Alternativamente, en una carpeta donde no exista ya `Sail-Data`:

```bash
git clone --branch feat/frontend-poc https://github.com/Jo4quin/Sail-Data.git
cd Sail-Data
git rev-parse HEAD
```

El comando sin `--single-branch` obtiene normalmente las referencias de otras
ramas. Comprobar igualmente el snapshot requerido desde la raíz:

```bash
git cat-file -e c5cf97cd9ee46fd5b7e0d2a5c66d3d36184b8a39^{commit}
```

En PowerShell, encerrar ese argumento entre comillas simples. Si el objeto no
existe, obtener la rama que lo contiene y repetir la comprobación:

```bash
git fetch origin feat/preprocesamiento-datos
```

No requiere cambiar de rama ni mezclar cambios. Si el hash todavía no existe,
detener la conexión y acordar el commit disponible con Joaco. No reemplazarlo
automáticamente por una rama móvil: podría producir un esquema incompatible.
Este paso transitorio demuestra por qué la integración de código aún es necesaria.

## 2. Obtener el dataset correcto

El paquete es **`tractrac_raw_optimist_history`**, con 100 regatas en el manifiesto
generado el `2026-10-13T20:54:17.175Z`. Se procesan únicamente las dos primeras
regatas completas con `--max-races 2`; no se descarga ni procesa todo el catálogo.

Para esta ejecución se necesitan al menos estos archivos del mismo paquete:

```text
telemetry.csv.gz
races.csv
boats.csv
classes.csv
routes.csv
control_passings.csv
control_positions.csv.gz
manifest.json
```

Conservar además README/diccionario/informes que acompañan al paquete. No usar el
dataset anterior de ocho regatas ni mezclar archivos de diferentes extracciones.
No hace falta descomprimir los `.gz`.

**Pendiente del equipo:** definir ubicación compartida, permisos y mecanismo de
obtención para quien corrige, según las condiciones de uso de los datos. Este
documento no contiene un enlace de descarga autorizado y no reemplaza ese paso.
El ensayo de abajo leyó el dataset ya disponible en la Mac; no probó descarga.

## 3. Preparar sesión real

Desde `Sail-Data/frontend`, reemplazar la ruta de ejemplo por la carpeta obtenida.
Las comillas permiten nombres de carpetas con espacios.

macOS/Linux:

```bash
cd frontend
python3 scripts/connect_data.py --dataset "/ruta/al/tractrac_raw_optimist_history" --max-races 2 --backend-ref c5cf97cd9ee46fd5b7e0d2a5c66d3d36184b8a39
python3 scripts/verify_connection.py
```

PowerShell, si se instaló Python 3.12 con su launcher:

```powershell
cd frontend
py -3.12 scripts/connect_data.py --dataset "C:\datos\tractrac_raw_optimist_history" --max-races 2 --backend-ref c5cf97cd9ee46fd5b7e0d2a5c66d3d36184b8a39
py -3.12 scripts/verify_connection.py
```

Usar invocación directa de Python en Windows evita depender del alias `python3`
que utilizan algunos scripts npm. Ante un comando fallido, resolver el mensaje
antes de pasar al siguiente. No es necesario un entorno Python con librerías de
terceros para esta conexión: el pipeline y el adaptador usan biblioteca estándar.

Resultado esperado para esta combinación exacta de código/datos: 2 regatas,
124 barcos, 83.014 posiciones y 10.494 referencias verificadas de controles.
`.local/` se crea automáticamente. No copiar la `.local/` de otra persona como
sustituto de esta prueba: contiene rutas y procedencia de su entorno.

## 4. Abrir la web

```bash
npm run dev
```

Abrir `http://127.0.0.1:5173`. Debe aparecer **Datos reales**, con Race 6 y Junior R9
disponibles. Revisar selección de barco, reproducción, boyas, comparación y
momentos. El eje de viento debe seguir marcado como experimental.
Ctrl+C detiene el servidor. Si 5173 está ocupado, cerrar la instancia anterior
propia o usar `npm run dev -- --port 5175` y abrir el puerto elegido.

Sin dataset puede abrirse explícitamente `/?demo=1`; sirve para revisar pantallas
y no acredita el caso real de entrega.

## 5. Pruebas de entrega

Desde `frontend/`, para dependencias de pruebas y Chrome:

```bash
npm ci
npx playwright install chrome
npm test
npm run test:browser:ci
npm run test:browser:real
npm run build
```

Datos/adaptador: `python3 -m unittest discover -s tests -p 'test_*.py' -v` en
macOS/Linux; `py -3.12 -m unittest discover -s tests -p 'test_*.py' -v` en
PowerShell. La verificación de fuentes del paso 3 sigue siendo necesaria.

Las pruebas de navegador usan el puerto 5174; evitar otra aplicación en ese
puerto. El comando `test:browser:real` falla si la sesión no está preparada.
El verde de `test:browser:ci` excluye el caso real de forma explícita.

## Evidencia del ensayo del 29/10/2026

| Comprobación | Resultado observado |
| --- | --- |
| Clon de solo `feat/frontend-poc`, commit `64d9e2a` | Sin `.local/`, sin dependencias y sin pipeline `c5cf97c` |
| Obtención separada del pipeline | Fetch desde la copia local del repo al clon temporal; no se verificó acceso remoto nuevo |
| Fuente de datos | Paquete existente, solo lectura; distribución entre computadoras pendiente |
| Pipeline completo + adaptador | 12,82 s según `connection.json`; una medición, no benchmark ni límite garantizado |
| Entrada / retenidos / visualizados | 173.619 / 137.636 / 83.014 posiciones |
| Regatas / barcos | 2 / 124 |
| Sesión generada | 22.834.077 bytes |
| SHA-256 de sesión | `ed52d1af4dcfe58387d28832281cf16849bafb382e187c0fa6eaa8ec08738997` |
| Comparación con sesión anterior | Idéntica byte a byte; no se reutilizó la silver anterior |
| Verificador de fuentes | 83.014 posiciones y 10.494 referencias de controles coinciden; hashes intactos |
| Navegador contra sesión regenerada | Prueba `@real` aprobada en Chrome |
| Tres checks de GitHub en `64d9e2a` | Aprobados según confirmación de Julia; no lectura directa de logs por el asistente |

Es una **copia limpia en la misma Mac**, no una segunda computadora ni un ensayo
Windows/Linux. No mide RAM máxima ni valida viento/predictor. El siguiente ensayo
debe hacerlo el otro integrante con el procedimiento y acceso al dataset acordados.
