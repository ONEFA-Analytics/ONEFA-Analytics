# Probar un video nuevo

`probar_video.py` utiliza los pesos locales de RF-DETR Small y BoT-SORT.
Procesa los fotogramas a su frecuencia original; no entrena ni necesita ver a
los 22 jugadores. Conserva resultados independientes para cada ejecución.

## Preparación, una sola vez

Abre una terminal en esta carpeta (`Football-Tracking_Implementation`).
Se recomienda Python 3.11 o 3.12 en un entorno virtual para las dependencias fijadas
por el repositorio. Activa el entorno antes de instalar y ejecutar.

```bash
python -m venv .venv
```

Activación en Windows PowerShell:

```powershell
.venv\Scripts\Activate.ps1
```

Activación en Linux/WSL:

```bash
source .venv/bin/activate
```

Instala el proyecto y los adaptadores reales:

```bash
python -m pip install -e "./football-tracking[roboflow]"
```

También necesitas FFmpeg instalado en el sistema: tanto `ffmpeg` como `ffprobe`
deben estar disponibles en el PATH. Verifica con `ffmpeg -version` y
`ffprobe -version`. En Ubuntu/WSL se puede instalar con
`sudo apt install ffmpeg`; en Windows, instala FFmpeg y agrega su carpeta `bin`
al PATH. Reinicia la terminal si modificaste el PATH.

## Uso

Abre `probar_video.py` y escribe tu archivo en `VIDEO_PATH`, al inicio:

```python
VIDEO_PATH = r"C:\Users\tu_usuario\Videos\jugada.mp4"
```

En WSL usa una ruta como `/mnt/c/Users/tu_usuario/Videos/jugada.mp4`.
Las rutas relativas se interpretan desde la carpeta del script.

```bash
python probar_video.py
```

También puedes probar otro archivo sin editar el script:

```bash
python probar_video.py --video "ruta/al/otro video.mp4"
```

## Qué revisar

El script imprime la carpeta de resultados, dentro de
`football-tracking/artifacts/pruebas_video/`. Abre `revision.html` en tu navegador:

- `annotated.mp4`: video completo del intervalo analizado con IDs y trayectorias.
- `capturas_revision/`: comparación de detecciones antes del tracker e IDs
  después del tracker, sobre el mismo fotograma. Combina muestras distribuidas
  y fotogramas con señales que conviene inspeccionar.
- `revision_por_frame.csv`: conteos, confianza y señales por fotograma original.
- `resumen_revision.json`: resumen descriptivo; no mide precisión automáticamente.
- `revision_tiempos.json`: compara fotogramas estimados y decodificados; si el
  primer fotograma decodificable comienza después de cero, el audio se recorta
  a ese inicio para sincronizarlo con el video exportado. No inventa frames
  faltantes de un archivo incompleto.
- `observations.csv` y `detections.jsonl`: observaciones y detecciones del pipeline.
- `ejecucion.log`, `comando.json` y los manifiestos del pipeline: errores,
  configuración y procedencia para comparar pruebas.

Si falta la caja de un jugador visible, revisa el detector. Si la caja aparece
en detecciones pero no en seguimiento, revisa la asociación/confirmación del
tracker. Si el ID cambia tras un cruce o una oclusión, revisa identidad temporal.
Los IDs reinician por toma y el conteo no debe forzarse a 22. Una caja sobre una
persona de la banca puede ser una detección correcta de `person` pero un resultado
indeseado para analizar jugadores dentro del campo.

Los avisos de confianza baja, ausencia de detecciones, cambios de conteo y tracks
cortos son heurísticas para elegir qué mirar; no demuestran un error. Un video
sin anotaciones no permite calcular precisión, recall ni cambios reales de ID.
No se generan coordenadas válidas en yardas sin calibración.

## Opciones

Solo `VIDEO_PATH` es obligatorio. Para pruebas más rápidas puedes establecer
`END_FRAME = 600` (límite exclusivo); `None` analiza hasta el final. El video de
un intervalo recortado omite audio según el comportamiento del pipeline.
`DEVICE = "cpu"` funciona sin GPU; cambia a `"cuda"` si tu instalación de PyTorch
reconoce una GPU compatible. Ajusta `CONFIDENCE_THRESHOLD` para comparar
sensibilidad y falsas detecciones. `TRACKER = "bytetrack"` permite comparar
seguimiento. Cada prueba conserva el comando y hashes en sus resultados.

Con `MANUAL_CUTS = []` se buscan cambios de toma automáticamente. Si se detectan
mal, indica los índices originales desde cero de los cortes reales. No copies
el corte 712 del video de ejemplo a tu propio video.

El límite configurado en este script es 8192 MiB. En Linux el pipeline limita
también el espacio de direcciones virtuales: OpenCV y PyTorch pueden necesitar
reservar más espacio que la RAM que realmente utilizan. Si se detiene por ese
motivo, revisa el log y ajusta `MAX_MEMORY_MB` según la RAM disponible. La primera
prueba puede tardar en CPU; el script transmite la salida del pipeline al log y
a la terminal, pero algunas etapas no muestran progreso por fotograma.
