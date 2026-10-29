# SRD — Sail-Data, Entrega 2

Versión de trabajo: 29/10/2026. **Borrador para revisión conjunta**, describe la
integración existente y distingue las propuestas pendientes. Ubicado en
`frontend/docs/` para respetar la separación del trabajo de Julia y Joaco;
su alcance es el sistema, no solamente las pantallas.

## 1. Objetivo y alcance

Traducir el PRD aprobado a una especificación técnica verificable. Un entrenador
elige una regata y un barco, reproduce la sesión, localiza ganancias/pérdidas y
consulta el contexto disponible. Para E2 se usan Race 6 y Junior R9 del histórico
Optimist. El dataset tiene 100 regatas; la web carga solo dos.

La POC ya demuestra GPS, velocidad, piernas retrospectivas, controles y
visualización. Ganancias y giros son descriptivos provisionales. La dirección
de viento validada y el primer predictor continúan pendientes. El diseño ML
detallado corresponde a E3, pero la primera prueba predictiva está comprometida
en el roadmap de E2. No se declara aquí como implementada.

## 2. Patrón y límites

Patrón objetivo del PRD: **monolito modular, organizado por capas**. Los módulos
de datos y análisis tienen contratos internos y se versionan en un repositorio.
El navegador es el cliente de visualización; no accede directamente al dataset.

La realización actual es una aplicación local con un proceso batch Python y un
servidor Node de lectura. No es un único proceso ni una arquitectura de
microservicios: no hay servicios analíticos desplegados o versionados de forma
independiente. La consolidación del pipeline definitivo está pendiente.

```mermaid
flowchart LR
  subgraph Local[Computadora de trabajo]
    A[Bronze: CSV y GZ externos] --> B[Pipeline Python de Joaco]
    B --> C[Silver y report.json]
    C --> D[Adaptador export_silver.py]
    A -->|Metadatos y controles| D
    D --> E[Analítica provisional analytics.py]
    E --> F[session.json y connection.json]
    F --> G[Servidor Node: GET /api/session]
    G --> H[Navegador: validación, replay y comparación]
  end
```

El diagrama describe **el flujo actual**, no el flujo predictivo completo prometido.
La ingesta remota no se ejecuta al abrir la web: comienza en un paquete descargado.
`connect_data.py` obtiene el código exacto de Git y orquesta pipeline + exportación.
No hace checkout ni modifica bronze o los módulos fuente de Joaco.

| Módulo | Responsabilidad | Estado |
| --- | --- | --- |
| Diagnóstico, limpieza y piernas (`sail_data/`) | Calidad, continuidad, referencias y asignación de piernas | En esta rama hay diagnóstico/limpieza/piernas; pipeline/GPS están en snapshot `c5cf97c` |
| Pipeline GPS de `c5cf97c` | Producir `silver-partial-2-gps` e informe verificable | Ejecutado localmente para dos casos, pendiente integración de rama |
| Adaptador Python | Mapear IDs/unidades/tiempos, muestrear para pantalla, comprobar hashes | Implementado en `frontend/scripts/` |
| Analítica descriptiva provisional | Ganancias, candidatos GPS, eje experimental y geometría de controles | No sustituye el trabajo analítico definitivo de Joaco |
| Servidor local Node | Servir estáticos y una sesión persistida, solo lectura | Implementado; sin autenticación y solo loopback |
| Dominio y UI JavaScript | Validación, reloj, filtros, selección, representación y exportación | Implementado; no decide calidad científica de los indicadores |
| Viento validado y predicción | Componentes independientes según PRD | Pendientes; no existen endpoints de predicción |

## 3. Stack y justificación

| Tecnología | Motivo y alternativa considerada | Límite |
| --- | --- | --- |
| Python estándar, 3.12 recomendado por backend | CSV/GZ, trazabilidad y batch reproducible sin framework adicional; alternativa pandas/servicio web si el volumen o API lo justifican | Memoria/tiempo deben medirse para cada etapa; el adaptador retiene el subconjunto |
| JavaScript ES modules, HTML, CSS, SVG | Replay y gráficos locales sin dependencia runtime; React podría ayudar a una interfaz mayor, no se necesita para este caso reducido | Estado/UI deben mantenerse modulares y testeados |
| Node ≥22.16, probado con 24.15 | Servidor de desarrollo y build con biblioteca estándar | Servidor local, no solución de producción |
| CSV/GZ + JSON | Interoperabilidad con el pipeline actual, inspección y hashes; SQLite/PostgreSQL son alternativas para consultas y concurrencia futuras | Sin transacciones entre todos los archivos ni consultas multiusuario |
| Pytest, unittest, Node test, Playwright y Ruff | Pruebas por capa y navegador; CI compartido | Tres checks aprobados en `64d9e2a`, según confirmación de Julia; datos reales se prueban aparte |

Las decisiones y alternativas estructurales se desarrollan en [ADRs](adr/README.md).

## 4. Modelo de datos y persistencia

Modelo lógico independiente de que Joaco cambie el motor de almacenamiento:

```mermaid
erDiagram
  REGATA ||--o{ PARTICIPACION : contiene
  PARTICIPACION ||--o{ POSICION : registra
  REGATA ||--o{ PASO_RECORRIDO : define
  CONTROL ||--o{ PASO_RECORRIDO : aparece
  ELEMENTO_POSICIONADO ||--o{ POSICION_CONTROL : registra
  CONTROL }o--o{ ELEMENTO_POSICIONADO : usa
  REGATA ||--o{ ESTIMACION_EJE : agrupa
```

| Entidad | Identidad lógica | Información y relación |
| --- | --- | --- |
| Regata | `race_id` | Evento, clase, largada declarada, primer timestamp conservado |
| Participación | `(race_id, competitor_id)` | Barco/participante dentro de esa regata; no asumir identidad global de persona |
| Posición | `(race_id, competitor_id, timestamp_ms)` | GPS limpio, velocidad, rumbo, segmento, pierna y referencias de registros |
| Paso de recorrido | `(race_id, orden de paso)` | Secuencia de controles; una misma boya puede visitarse varias veces |
| Control | `(race_id, control_id)` | Marca, largada o llegada; un control puede usar dos extremos |
| Posición de elemento | `(race_id, positioned_item_id, timestamp_unix_ms)` | Coordenadas temporales; las claves/duplicados se validan en el procesamiento |
| Ganancia descriptiva | `(race_id, competitor_id, gainAt)` | Ventana de 60 s, pierna, ganancia en metros, tamaño de cohorte |
| Eje experimental | `(race_id, leg, t)` | Eje módulo 180°, dispersión, muestras, barcos y abstención |

Estas son claves lógicas, no restricciones SQL ya desplegadas. Los nombres y
unicidad de las tablas finales de Joaco deben confirmarse contra su contrato.
La unión de geometría usa `positioned_item_id`: `control_id` en posiciones puede
reflejar el último uso de un elemento compartido por largada y llegada.

| Capa persistida | Ubicación actual | Regla |
| --- | --- | --- |
| Bronze | Dataset externo al repo | Lectura; conservar versión, manifiesto y hashes, no sobrescribir |
| Silver e informe | `frontend/.local/silver/<ejecución>/` | Salida del snapshot, conservados/rechazados y procedencia |
| Código ejecutado | `frontend/.local/backend/<commit>/` | Snapshot exacto; Git es la fuente del código |
| Sesión de visualización | `frontend/.local/session.json` | Derivada y regenerable; reemplazo de sesión con archivo temporal |
| Registro de conexión | `frontend/.local/connection.json` | Paths, hashes, versión, conteos y tiempo de exportación |
| Estáticos | `frontend/dist/` | Build regenerable sin dataset ni backend |

La sesión y el registro de conexión no se publican como una transacción conjunta:
ante interrupción hay que verificar hashes y regenerar. Los artefactos de datos
son locales e ignorados por Git; el repositorio por sí solo no los distribuye.

## 5. Interfaces y errores

El [contrato de datos](CONTRATOS_DATOS.md) define productor/consumidor, entrada
silver, salida JSON v1, unidades, ausencias, límites y evolución. No se inventa
una API de base de datos que Joaco todavía no haya implementado.

La ruta actual `GET /api/session` devuelve toda la sesión; no pagina ni procesa
regatas por demanda. Un 404 por falta de sesión presenta recuperación; un error
no activa datos ficticios. `?demo=1` abre una simulación identificada. Importar
un JSON en el navegador no lo persiste en el servidor.

## 6. Estrategia y calidad de datos

- Selección: dos regatas completas para demostrar el caso, sin prometer cobertura
  representativa de las 100 ni extrapolar calidad a otras clases/lugares.
- Procedencia: IDs originales, registros silver/bronze, commit y SHA-256 de
  entradas/salidas/código. [Verificador](../scripts/verify_connection.py).
- Tiempo: UTC en fuente y un reloj común por regata; muestreo de observaciones
  existentes cada 5 s preservando cambios de pierna/segmento.
- Ausencias: `null` o campo opcional ausente, nunca cero inventado; discontinuidades
  cortan trazos. Los análisis se abstienen si no cumplen sus condiciones.
- Modo: retrospectivo. Asignación de piernas y GPS pueden usar observaciones
  posteriores; no usar esta silver como features causales sin revisión específica.
- Versionado: fuente/silver/sesión tienen esquemas separados. Un cambio incompatible
  del backend se adapta o falla explícitamente, no se acepta silenciosamente.
- Gobernanza: uso académico; ubicación compartida y condiciones de redistribución
  pendientes. No agregar el dataset completo a Git. Conservar atribución y evitar
  exportar nombres de participantes cuando no hacen falta para la demostración.

## 7. Requisitos no funcionales verificables

| Requisito | Criterio para esta POC | Evidencia/estado |
| --- | --- | --- |
| Trazabilidad | 100% de posiciones exportadas cotejables contra silver; hashes de entrada intactos | Verificador de conexión; ejecutar sobre artefacto final |
| Reproducibilidad | Misma entrada/código/parámetros → misma sesión; comparar hash excluyendo manifiesto con duración/rutas de ejecución | Sesión idéntica al regenerar desde bronze en clon limpio de `64d9e2a`; falta segunda computadora y distribución de datos |
| Honestidad de resultados | Cero reemplazos silenciosos de datos faltantes por demo; eje no presentado como dirección validada | Tests de carga, contrato y navegador |
| Interoperabilidad | Unidades y reloj compartido; todos los casos acordados aceptados por `validateSession` | Contrato y tests, pendientes de ratificar con Joaco |
| Capacidad local | Sesión ≤32 MiB y ≤300.000 posiciones; conectar solo una/dos regatas en la POC | Límites implementados; tiempo/RAM del procesamiento a registrar |
| Experiencia | Replay, selección y contexto funcionando en escritorio; ancho 390 px sin desborde | Suite navegador local; no equivale a validación con entrenadores |
| Separación | Cambiar procesamiento no requiere cambiar vistas si conserva el contrato | Adaptador separado; pendiente integrar resultado definitivo |

Los umbrales de calidad de viento y predictor son una propuesta de protocolo,
no resultados medidos. Véase [VALIDACION_POC.md](VALIDACION_POC.md).

## 8. Automatización, operación y camino a cloud

Hoy: CLI para conexión, pruebas y build; GitHub Actions para Ruff/Pytest backend,
con ambos checks aprobados en la captura de `dc8671e`. Se incorporó después un
job Frontend con contrato, adaptador, build y navegador sobre demo explícita,
aprobado en `64d9e2a` según confirmación de Julia. La prueba `@real` no corre allí:
requiere el dataset autorizado y se exige con `npm run test:browser:real`.
Errores de CLI terminan con código distinto de cero. `report.json` y
`connection.json` permiten diagnóstico. Todavía no hay despliegue automático,
observabilidad operativa completa, servicio multiusuario ni entrenamiento/serving.

Propuesta para E3, **sin afirmar que ya esté implementada**:

1. Parametrizar ubicación de datos/salidas/host y empaquetar los procesos con
   versiones de runtime fijadas. Probar contenedor o empaquetado equivalente.
2. Ejecutar batch como trabajo reproducible; persistir resultados en volumen u
   object storage; servir una versión publicada sin procesar en cada petición.
3. Automatizar tests → build → despliegue de prueba → prueba de salud; conservar
   versión anterior y procedimiento de reversión.
4. Antes de exponer fuera de loopback, agregar autenticación/autorización, TLS,
   límites de petición, configuración por entorno y gestión de secretos.
5. Registrar latencia, fallos, calidad y versión del dataset; definir retención y
   recuperación. Diseñar entrenamiento/serving/monitoreo en el SRD de E3.

Cuellos de botella actuales: lectura completa de sesión en servidor/navegador,
carga del subconjunto en adaptador y ausencia de catálogo paginado. Si aumentan
los casos, separar sesiones por regata y agregar índices/caché antes de adoptar
servicios distribuidos. No se eligió proveedor cloud ni se necesita hosting pago
permanente para corregir el trabajo.

## 9. Decisiones pendientes y aceptación

Joaco debe ratificar el esquema productivo, definición de indicadores y fuente de
datos accesible. El equipo debe resolver viento/predictor con evidencia y revisar
consistencia PRD↔SRD↔ADRs↔código. El documento se considera listo para entregar
cuando describe el SHA final, los contratos se prueban en ese SHA y el ensayo
limpio funciona. Ver [plan de cierre](PLAN_ENTREGA_2.md).
