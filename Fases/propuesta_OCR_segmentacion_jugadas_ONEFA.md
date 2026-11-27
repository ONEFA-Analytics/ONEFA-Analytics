# Propuesta: segmentación preliminar de jugadas mediante OCR del marcador

**Proyecto:** ONEFA Next Gen Stats  
**Objetivo:** identificar intervalos relevantes de una transmisión de fútbol americano mediante la lectura automática del marcador, para reducir la revisión manual antes de extraer clips de jugadas.

## 1. Idea principal

No se entrenará inicialmente una red neuronal para identificar el inicio y el final de cada jugada. En su lugar, se utilizará **OCR (reconocimiento óptico de caracteres)** para leer el marcador de la transmisión y detectar:

1. **Cuándo es visible el marcador** en pantalla.
2. **Cuándo avanza, se detiene o no puede leerse el reloj del partido** (*game clock*).
3. **Qué sucede con el reloj de jugada** (*play clock*): disminución, detención, desaparición y posibles reinicios.
4. **Cambios en la información de la jugada**, cuando el marcador la muestre: oportunidad (*down*) y yardas por avanzar (*distance*).
5. **Qué intervalos necesitan revisión manual**, especialmente aquellos donde el reloj del partido sigue avanzando entre varias jugadas.

El sistema producirá **intervalos candidatos a contener jugadas**, no delimitaciones definitivas del snap y del final de cada acción. La revisión manual permitirá confirmar los límites exactos.

> **Precaución:** un reloj del partido avanzando no implica que haya una jugada en desarrollo; también puede avanzar durante la preparación entre snaps. Asimismo, una jugada puede comenzar cuando el reloj está detenido. No descartar video únicamente por el estado del reloj.

## 2. Flujo de procesamiento

```text
Video del partido (fuente autorizada)
                │
                ▼
Lectura de frames a 1–2 FPS
                │
                ▼
Detección de presencia del marcador
                │
                ▼
Recorte de regiones del marcador
                │
       ┌────────┼───────────┐
       ▼        ▼           ▼
 Game clock  Play clock   Down / distance
    (OCR)       (OCR)       (OCR, si existen)
       │        │           │
       └────────┼───────────┘
                ▼
Validación y suavizado temporal de lecturas
                │
                ▼
Clasificación de intervalos
    ├── Candidato a jugada
    ├── Revisar manualmente
    └── Información insuficiente
                │
                ▼
Exportación de CSV con marcas de tiempo
                │
                ▼
Revisión manual de casos ambiguos
                │
                ▼
Clips confirmados a 720p, H.265 y 15–20 FPS
```

## 3. Detección y lectura del marcador

### 3.1 Muestreo

- Procesar inicialmente **2 frames por segundo** para identificar la presencia del marcador y leer los relojes.
- Si la transmisión utiliza un marcador fijo, establecer regiones de interés (*ROI*) separadas para **game clock**, **play clock** y **down/distancia**.
- Cuando existan cambios de diseño, posición o tamaño del marcador, registrar la configuración correspondiente a cada transmisión.
- Se puede aumentar temporalmente el muestreo cerca de transiciones para refinar las marcas de tiempo, pero **no es necesario procesar todo el partido a 15–20 FPS para realizar el OCR**.

### 3.2 Lecturas por frame

Para cada frame muestreado:

- Detectar si el marcador está visible y si la lectura es confiable.
- Leer el **reloj del partido** en formato `MM:SS` y convertirlo a segundos.
- Leer el **reloj de jugada**, cuando esté visible, y convertirlo a segundos.
- Leer opcionalmente el **número de oportunidad** y las **yardas por avanzar**.
- Guardar el segundo del video de origen y una medida de confianza/validez de las lecturas.

Herramientas iniciales sugeridas: **FFmpeg u OpenCV** para leer/recortar imágenes y **Tesseract o PaddleOCR** para OCR preentrenado. No se requiere entrenar una red propia en esta etapa.

## 4. Reglas temporales

### 4.1 Reloj del partido (*game clock*)

Comparar lecturas sucesivas para reconocer los estados:

- **Avanzando:** el tiempo restante disminuye de manera plausible.
- **Detenido:** el valor permanece igual durante varios muestreos.
- **Desconocido:** el marcador no es visible, el OCR es inconsistente o hay cambios de toma.

Contemplar explícitamente cambios de cuarto, cortes de transmisión, repeticiones y errores de OCR; no inferir automáticamente que un salto de tiempo corresponde a una jugada.

### 4.2 Reloj de jugada (*play clock*)

Analizar **por separado** su comportamiento:

- **Disminuyendo:** se está consumiendo el tiempo disponible para realizar el siguiente snap.
- **Estable/ausente:** no se observa un cambio válido o no está visible.
- **Posible reinicio:** el valor aumenta súbitamente a un nuevo conteo (por ejemplo, tras una jugada), sujeto a verificación.
- **Lectura inválida:** OCR ambiguo, gráfico tapado o transición de cámara.

**Importante:** la disminución del *play clock* suele corresponder a preparación **entre jugadas**, no a acción necesariamente; los reinicios pueden obedecer a decisiones arbitrales u otras situaciones. Se usará como **señal auxiliar** para separar intervalos, nunca como prueba concluyente de inicio o final de jugada.

### 4.3 Información de la jugada (si está disponible)

Registrar posibles cambios de **down y distancia**, por ejemplo `1st & 10 → 2nd & 6`. Pueden indicar que una jugada terminó, aunque también pueden reflejar castigos, cambios administrativos o retrasos en la actualización del gráfico.

### 4.4 Validación de OCR

- Comprobar formatos y rangos válidos.
- Detectar lecturas aisladas incoherentes y evitar que produzcan falsos intervalos.
- Confirmar cambios con varios muestreos cuando sea posible.
- Conservar el estado **desconocido** cuando no exista evidencia suficiente; no rellenar silenciosamente datos dudosos.

## 5. Clasificación de intervalos

| Categoría | Ejemplo de evidencia | Acción |
|---|---|---|
| **Candidato** | Hay señales temporales útiles del marcador y una ventana corta de interés. | Conservar como candidato, sujeto a verificación del snap y final. |
| **Revisión manual** | El *game clock* avanza continuamente durante muchas decenas de segundos; podría incluir varias jugadas. | Revisar el intervalo y dividirlo manualmente en jugadas. |
| **Revisión manual** | Posible reinicio del *play clock* o cambio de down/distancia sin límites claros. | Revisar alrededor del evento para confirmar qué ocurrió. |
| **Información insuficiente** | Marcador oculto, OCR fallido o cambio de toma prolongado. | No descartar el tramo; incluirlo en revisión rápida. |

**Prioridad de diseño:** maximizar la cantidad de jugadas reales encontradas (*recall*), aunque inicialmente queden segundos extra o falsos positivos. Es preferible revisar material sobrante a perder jugadas por una regla demasiado estricta.

## 6. Salidas CSV

Se recomienda crear **dos archivos**: uno con lecturas de los frames muestreados y otro con los intervalos clasificados. Esto permite revisar los resultados y corregirlos sin reprocesar todo el video.

### 6.1 `ocr_frames.csv`: registro de lecturas

Una fila por frame analizado.

| Campo | Descripción |
|---|---|
| `video_id` | Identificador del partido o video. |
| `video_time_s` | Tiempo dentro del video, en segundos. |
| `scoreboard_visible` | `true` / `false`. |
| `game_clock_raw` | Texto OCR del reloj del partido (ej. `12:45`). |
| `game_clock_s` | Segundos restantes del reloj del partido. |
| `game_clock_valid` | Si la lectura supera la validación. |
| `game_clock_state` | `running`, `stopped` o `unknown`, estimado con frames vecinos. |
| `play_clock_raw` | Texto OCR del reloj de jugada (ej. `24`). |
| `play_clock_s` | Segundos restantes del reloj de jugada. |
| `play_clock_valid` | Si el reloj de jugada pudo leerse correctamente. |
| `play_clock_state` | `counting_down`, `stable`, `possible_reset`, `not_visible` o `unknown`. |
| `down` | Oportunidad detectada, si se muestra. |
| `distance` | Yardas por avanzar, si se muestran. |
| `ocr_confidence` | Confianza o indicador de fiabilidad de las lecturas. |

Ejemplo ilustrativo:

```csv
video_id,video_time_s,scoreboard_visible,game_clock_raw,game_clock_s,game_clock_valid,game_clock_state,play_clock_raw,play_clock_s,play_clock_valid,play_clock_state,down,distance,ocr_confidence
partido_01,300.0,true,12:45,765,true,running,24,24,true,counting_down,1,10,0.96
partido_01,301.0,true,12:44,764,true,running,23,23,true,counting_down,1,10,0.97
partido_01,302.0,true,12:43,763,true,running,40,40,true,possible_reset,2,6,0.94
partido_01,303.0,false,,,false,unknown,,,false,not_visible,,,0.00
```

### 6.2 `intervalos_revision.csv`: intervalos candidatos

Una fila por intervalo consolidado. **El CSV debe reflejar explícitamente tanto el análisis del reloj del partido como el del reloj de jugada**.

| Campo | Descripción |
|---|---|
| `video_id` | Partido o video de origen. |
| `start_s` / `end_s` | Inicio y fin del intervalo en tiempo del video. |
| `scoreboard_visible` | Estado predominante de visibilidad del marcador. |
| `game_clock_start` / `game_clock_end` | Primera y última lectura válida del reloj del partido. |
| `game_clock_state` | `running`, `stopped`, `mixed` o `unknown`. |
| `play_clock_start` / `play_clock_end` | Primera y última lectura válida del reloj de jugada. |
| `play_clock_state` | `counting_down`, `stable`, `possible_reset`, `mixed`, `not_visible` o `unknown`. |
| `play_clock_reset_count` | Número de posibles reinicios detectados en el intervalo. |
| `down_start` / `down_end` | Oportunidad al inicio/final, si está disponible. |
| `distance_start` / `distance_end` | Yardas por avanzar al inicio/final, si están disponibles. |
| `classification` | `candidate`, `manual_review` o `insufficient_info`. |
| `reason` | Razón para la clasificación (ej. `continuous_game_clock`, `play_clock_reset`, `scoreboard_missing`). |
| `manual_reviewed` | `true` / `false`. |
| `snap_time_s` | Marca manual del snap, inicialmente vacía. |
| `play_end_time_s` | Marca manual del final de la acción, inicialmente vacía. |
| `valid_play` | Confirmación manual: `true`, `false` o vacío. |
| `notes` | Observaciones. |

Ejemplo ilustrativo:

```csv
video_id,start_s,end_s,scoreboard_visible,game_clock_start,game_clock_end,game_clock_state,play_clock_start,play_clock_end,play_clock_state,play_clock_reset_count,down_start,down_end,distance_start,distance_end,classification,reason,manual_reviewed,snap_time_s,play_end_time_s,valid_play,notes
partido_01,300,327,true,12:45,12:18,running,24,18,mixed,1,1,2,10,6,manual_review,continuous_game_clock;play_clock_reset,false,,,,Posibles jugadas múltiples
partido_01,327,335,false,,,unknown,,,not_visible,0,,,,,insufficient_info,scoreboard_missing,false,,,,Cambio de toma
```

Los valores del ejemplo son ficticios. Los campos de down/distancia y *play clock* pueden estar vacíos si no aparecen en la transmisión.

## 7. Revisión manual y extracción de clips

1. Ordenar los intervalos por categoría y duración.
2. Revisar primero tramos extensos con reloj del partido avanzando continuamente o posibles reinicios del reloj de jugada.
3. Revisar también los intervalos sin marcador, porque **la ausencia del gráfico no implica ausencia de jugada**.
4. Marcar manualmente `snap_time_s` y `play_end_time_s` para cada jugada confirmada.
5. Añadir unos segundos de margen alrededor de los límites verificados cuando convenga para el análisis posterior.
6. Extraer **únicamente los clips confirmados**, con los permisos de acceso correspondientes, en **720p, H.265 y 15–20 FPS**.

La lectura de un video por streaming puede evitar almacenar el partido completo en disco, **pero no elimina necesariamente la transferencia de buena parte del video**. Los frames pueden procesarse en memoria y conservarse solo los CSV.

## 8. Prueba inicial y métricas

**Piloto propuesto:** 1 partido para validar el OCR; después ampliar a 3 partidos con distintas condiciones de transmisión. Comparar las detecciones contra aproximadamente **100–200 jugadas** identificadas manualmente.

Medir:

- **Precisión de lectura** del *game clock* y del *play clock* por separado.
- **Cobertura del marcador:** porcentaje del tiempo de video donde se consigue una lectura válida.
- **Recall de jugadas:** porcentaje de jugadas reales cubiertas por intervalos candidatos o de revisión.
- **Falsos positivos:** intervalos identificados sin jugadas reales.
- **Cantidad de video por revisar:** minutos de revisión manual generados por partido.
- **Precisión de límites:** diferencia entre los límites propuestos y los snaps/finales marcados manualmente, cuando existan.

## 9. Alcance de la primera versión

**Incluir:** OCR del marcador, reloj del partido, reloj de jugada, down/distancia si están disponibles, validación temporal, CSV por frame e intervalos, clasificación conservadora y revisión manual.

**No incluir inicialmente:** red neuronal propia, detección automática fiable del snap, tracking de jugadores, ni reconstrucción de trayectorias. Estos componentes corresponden a fases posteriores del proyecto.

**Resultado esperado:** una herramienta ligera que convierte una transmisión larga en una lista estructurada y auditable de intervalos para revisar y, después, en clips de jugadas correctamente delimitados.
