"""Prueba un video nuevo con RF-DETR Small y BoT-SORT, sin entrenar.

1. Instala las dependencias según LEEME_PRUEBA_VIDEO.md.
2. Modifica VIDEO_PATH abajo (ruta absoluta o relativa a esta carpeta).
3. Ejecuta: python probar_video.py

También admite: python probar_video.py --video "/ruta/otro video.mp4"
Las salidas se guardan dentro de football-tracking/artifacts/pruebas_video/.
"""

from __future__ import annotations

import argparse
import csv
import html
import importlib.util
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
from collections import Counter, defaultdict
from datetime import datetime
from uuid import uuid4


# ====================== MODIFICA ESTA RUTA ======================
VIDEO_PATH = r"../Auténticos Tigres UANL vs Borregos Monterrey (Highlights) ｜ Semana 5 Liga Mayor 2026 ONEFA [8VggfidCwdI].webm"
# Ejemplo WSL/Linux: r"/mnt/c/Users/tu_usuario/Videos/jugada.mp4"
# ===============================================================

BASE_DIR = Path(__file__).resolve().parent
REPO_DIR = BASE_DIR / "football-tracking"
CHECKPOINT = REPO_DIR / "artifacts/weights/rf-detr-small.pth"
OUTPUT_ROOT = REPO_DIR / "artifacts/pruebas_video"

# Opcionales: no hace falta cambiarlos para una primera prueba.
DEVICE = "cpu"  # Usa "cuda" únicamente con PyTorch CUDA y GPU disponibles.
CONFIDENCE_THRESHOLD = 0.10
TRACKER = "botsort"  # Alternativa: "bytetrack".
START_FRAME = 0
END_FRAME = None  # Exclusivo. Ejemplo: 600 para analizar solo los primeros 600.
MANUAL_CUTS: list[int] = []  # Vacío = detección automática de cambios de toma.
MAX_MEMORY_MB = 8192  # Incluye el espacio virtual de OpenCV y PyTorch en Linux.
MAX_REVIEW_IMAGES = 24


def local_path(value: str) -> Path:
    path = Path(value).expanduser()
    return path.resolve() if path.is_absolute() else (BASE_DIR / path).resolve()


def load_results(output: Path) -> tuple[dict, dict, list[dict]]:
    """Carga resultados reales del pipeline; incluye fotogramas sin detecciones."""
    detections = {}
    with (output / "detections.jsonl").open(encoding="utf-8") as handle:
        for line in handle:
            row = json.loads(line)
            if "frame_index" in row:
                detections[int(row["frame_index"])] = row["detections"]
    tracks = defaultdict(list)
    with (output / "observations.csv").open(newline="", encoding="utf-8") as handle:
        for row in csv.DictReader(handle):
            row["bbox_xyxy_px"] = json.loads(row["bbox_xyxy_px"])
            tracks[int(row["frame_index"])].append(row)
    stats = []
    previous_count = None
    previous_shot = None
    for index, boxes in sorted(detections.items()):
        observed = tracks.get(index, [])
        scores = [float(box["score"]) for box in boxes]
        flags = []
        shot = observed[0]["shot_id"] if observed else ""
        if not boxes:
            flags.append("sin_detecciones")
        if boxes and not observed:
            flags.append("detecciones_sin_tracks")
        if any(score < 0.30 for score in scores):
            flags.append("confianza_baja")
        # Una variación puede ser legítima: salida del cuadro, corte o paneo.
        if previous_count is not None and abs(len(boxes) - previous_count) >= 5:
            flags.append("cambio_conteo")
        if shot and previous_shot and shot != previous_shot:
            flags.append("cambio_toma")
        stats.append({
            "frame_index": index,
            "shot_id": shot,
            "detecciones": len(boxes),
            "tracks": len(observed),
            "confianza_media": round(sum(scores) / len(scores), 4) if scores else "",
            "confianza_minima": round(min(scores), 4) if scores else "",
            "revisar": ";".join(flags),
        })
        previous_count = len(boxes)
        if shot:
            previous_shot = shot
    if not stats:
        raise ValueError("El pipeline no produjo fotogramas para revisar.")
    return detections, tracks, stats


def choose_frames(stats: list[dict], limit: int) -> list[int]:
    """Combina muestras distribuidas y señales, evitando miles de capturas."""
    limit = max(1, limit)
    uniform_count = min(len(stats), max(1, limit // 2))
    selected = {
        stats[round(i * (len(stats) - 1) / max(1, uniform_count - 1))]["frame_index"]
        for i in range(uniform_count)
    }
    candidates = [row for row in stats if row["revisar"]]
    # Primero los eventos con más señales, conservando orden para los empates.
    candidates.sort(key=lambda row: -len(row["revisar"].split(";")))
    for row in candidates:
        if len(selected) >= limit:
            break
        if all(abs(row["frame_index"] - index) >= 15 for index in selected):
            selected.add(row["frame_index"])
    return sorted(selected)


def align_exported_audio(video: Path, output: Path) -> dict:
    """Alinea el audio si los primeros frames decodificables tienen un PTS positivo.

    Algunos archivos incompletos empiezan a decodificarse después del segundo
    cero. El exportador rebasa el video a cero, pero conserva audio desde cero.
    Se conserva el video ya inferido, sin volver a procesarlo por la red.
    """
    probe = json.loads(subprocess.check_output([
        "ffprobe", "-v", "error", "-select_streams", "v:0", "-show_frames",
        "-show_entries", "frame=best_effort_timestamp_time", "-of", "json", str(video),
    ], text=True, encoding="utf-8"))
    frames = probe.get("frames", [])
    first_pts = float(frames[0]["best_effort_timestamp_time"]) if frames else 0.0
    manifest = json.loads((output / "run-manifest.json").read_text(encoding="utf-8"))
    details = {
        "fotogramas_estimados_por_metadatos": manifest["frame_count"],
        "fotogramas_decodificados_por_ffprobe": len(frames),
        "primer_pts_video_s": first_pts,
        "audio_ajustado": False,
    }
    # El pipeline omite audio al analizar ventanas; se respeta ese comportamiento.
    if START_FRAME == 0 and END_FRAME is None and first_pts > 0.05:
        audio = json.loads(subprocess.check_output([
            "ffprobe", "-v", "error", "-select_streams", "a:0", "-show_entries",
            "stream=index", "-of", "json", str(video),
        ], text=True, encoding="utf-8"))
        if audio.get("streams"):
            video_probe = json.loads(subprocess.check_output([
                "ffprobe", "-v", "error", "-select_streams", "v:0", "-count_frames",
                "-show_entries", "stream=duration,nb_read_frames", "-of", "json",
                str(output / "annotated.mp4"),
            ], text=True, encoding="utf-8"))["streams"][0]
            temporary = output / "annotated_audio_alineado.mp4"
            subprocess.run([
                "ffmpeg", "-v", "error", "-y", "-i", str(output / "annotated.mp4"),
                "-i", str(video), "-map", "0:v:0", "-map", "1:a:0", "-c:v", "copy",
                "-af", f"atrim=start={first_pts:.6f},asetpts=PTS-STARTPTS,apad",
                "-c:a", "aac", "-t", str(video_probe["duration"]),
                "-movflags", "+faststart", str(temporary),
            ], check=True)
            check = json.loads(subprocess.check_output([
                "ffprobe", "-v", "error", "-select_streams", "v:0", "-count_frames",
                "-show_entries", "stream=nb_read_frames", "-of", "json", str(temporary),
            ], text=True, encoding="utf-8"))["streams"][0]
            if check["nb_read_frames"] != video_probe["nb_read_frames"]:
                raise RuntimeError("La alineación de audio cambió el conteo de frames; se conserva el video previo.")
            temporary.replace(output / "annotated.mp4")
            details["audio_ajustado"] = True
    (output / "revision_tiempos.json").write_text(json.dumps(details, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return details


def make_report(video: Path, output: Path) -> None:
    import cv2

    detections, tracks, stats = load_results(output)
    with (output / "revision_por_frame.csv").open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(stats[0]))
        writer.writeheader()
        writer.writerows(stats)
    frequency = Counter(row["tracklet_id"] for rows in tracks.values() for row in rows)
    summary = {
        "fotogramas_analizados": len(stats),
        "fotogramas_sin_detecciones": sum(row["detecciones"] == 0 for row in stats),
        "fotogramas_con_detecciones_sin_tracks": sum(row["detecciones"] > 0 and row["tracks"] == 0 for row in stats),
        "tracklets_distintos": len(frequency),
        "tracklets_de_menos_de_10_observaciones": sum(count < 10 for count in frequency.values()),
        "evaluacion_precision": "not_evaluated: requiere anotaciones revisadas",
    }
    (output / "resumen_revision.json").write_text(json.dumps(summary, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    image_dir = output / "capturas_revision"
    image_dir.mkdir(exist_ok=True)
    capture = cv2.VideoCapture(str(video))
    if not capture.isOpened():
        raise RuntimeError(f"No se pudo abrir el video para las capturas: {video}")
    cards = []
    wanted = set(choose_frames(stats, MAX_REVIEW_IMAGES))
    last = max(wanted)
    stat_by_frame = {row["frame_index"]: row for row in stats}
    # Decodificación secuencial para evitar capturas aproximadas por búsqueda de keyframes.
    frame_index = 0
    try:
        while frame_index <= last:
            ok, frame = capture.read()
            if not ok:
                raise RuntimeError(f"No se pudo decodificar el fotograma de revisión {frame_index}.")
            if frame_index in wanted:
                panels = []
                for title, rows, color in (
                    ("RF-DETR: detecciones de personas", detections[frame_index], (0, 160, 255)),
                    ("Tracker: IDs locales a la toma", tracks.get(frame_index, []), (0, 220, 70)),
                ):
                    panel = frame.copy()
                    for row in rows:
                        box = row.get("box_xyxy", row.get("bbox_xyxy_px"))
                        x1, y1, x2, y2 = (int(round(float(value))) for value in box)
                        label = f'{row["score"]:.2f}' if "score" in row else row["tracklet_id"]
                        cv2.rectangle(panel, (x1, y1), (x2, y2), color, 2)
                        cv2.putText(panel, label, (max(0, x1), max(20, y1 - 5)), cv2.FONT_HERSHEY_SIMPLEX, 0.55, color, 2)
                    width = min(800, panel.shape[1])
                    panel = cv2.resize(panel, (width, round(panel.shape[0] * width / panel.shape[1])))
                    cv2.rectangle(panel, (0, 0), (width, 32), (20, 20, 20), -1)
                    cv2.putText(panel, title, (8, 23), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 255, 255), 1)
                    panels.append(panel)
                filename = f"frame_{frame_index:08d}.jpg"
                if not cv2.imwrite(str(image_dir / filename), cv2.hconcat(panels)):
                    raise RuntimeError(f"No se pudo guardar {filename}.")
                row = stat_by_frame[frame_index]
                caption = f'Frame {frame_index}: {row["detecciones"]} detecciones, {row["tracks"]} tracks. {row["revisar"]}'
                cards.append(f'<figure><figcaption>{html.escape(caption)}</figcaption><a href="capturas_revision/{filename}"><img loading="lazy" src="capturas_revision/{filename}"></a></figure>')
            frame_index += 1
    finally:
        capture.release()
    page = '''<!doctype html><html lang="es"><meta charset="utf-8">
<title>Revisión de video ONEFA</title>
<style>body{font:16px system-ui;max-width:1500px;margin:32px auto;padding:0 20px;background:#151921;color:#eee}img,video{width:100%}figure{margin:24px 0}a{color:#84bfff}pre{white-space:pre-wrap}figcaption{margin-bottom:8px}</style>
<h1>Revisión de detección y seguimiento</h1>'''
    page += f"<p>Video: {html.escape(video.name)}</p><pre>{html.escape(json.dumps(summary, indent=2, ensure_ascii=False))}</pre>"
    timing_path = output / "revision_tiempos.json"
    if timing_path.is_file():
        timing = json.loads(timing_path.read_text(encoding="utf-8"))
        page += "<p>Conteos y tiempos reales del archivo de entrada:</p>"
        page += f"<pre>{html.escape(json.dumps(timing, indent=2, ensure_ascii=False))}</pre>"
        if timing["fotogramas_estimados_por_metadatos"] != len(stats):
            page += "<p>El conteo estimado de los metadatos difiere de los fotogramas decodificados. El resumen de revisión usa los fotogramas realmente procesados.</p>"
    page += '''<p>Son señales para revisión, no errores confirmados. No se exige ver 22 jugadores.
La confianza no equivale a precisión. Los IDs son locales a cada toma y pueden fragmentarse.
Sin anotaciones no se calculan precisión, recall ni cambios reales de identidad.</p>
<p><a href="annotated.mp4">Abrir video anotado</a> · <a href="revision_por_frame.csv">Tabla por fotograma</a></p>
<video controls preload="metadata" src="annotated.mp4"></video>
<p>Revisa: jugadores visibles sin caja; cajas sobre árbitros/banca; cajas duplicadas;
cambios de ID durante cruces; pérdida y recuperación tras oclusión. Una salida del encuadre
o un cambio de toma puede explicar cambios de conteo y trayectorias cortas.</p>
<p>Izquierda: detecciones de personas que acepta el pipeline, antes del tracker.
Derecha: cajas e IDs conservados por el tracker. Capturas etiquetadas con índice original desde cero.</p>'''
    (output / "revision.html").write_text(page + "".join(cards) + "</html>", encoding="utf-8")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--video", default=VIDEO_PATH, help="Ruta del video; sustituye VIDEO_PATH.")
    args = parser.parse_args()
    if not args.video.strip():
        parser.error('Completa VIDEO_PATH al inicio del archivo o usa --video "ruta/al/video.mp4".')
    video = local_path(args.video)
    if not video.is_file():
        parser.error(f"No existe el video: {video}. Usa una ruta del sistema donde ejecutas Python.")
    if not CHECKPOINT.is_file():
        parser.error(f"No se encuentran los pesos locales: {CHECKPOINT}")
    if not (REPO_DIR / "src/football_tracking/cli.py").is_file():
        parser.error(f"No se encuentra el repositorio esperado: {REPO_DIR}")
    missing = [name for name in ("torch", "rfdetr", "trackers", "supervision", "cv2", "pyarrow", "scipy") if importlib.util.find_spec(name) is None]
    if missing:
        parser.error("Faltan dependencias: " + ", ".join(missing) + '\nInstala en este mismo entorno: python -m pip install -e "./football-tracking[roboflow]" (desde la carpeta del script).')
    if any(shutil.which(name) is None for name in ("ffmpeg", "ffprobe")):
        parser.error("Instala FFmpeg y agrega ffmpeg y ffprobe al PATH; consulta LEEME_PRUEBA_VIDEO.md.")
    output = OUTPUT_ROOT / f"{video.stem}_{datetime.now():%Y%m%d_%H%M%S}_{uuid4().hex[:6]}"
    output.mkdir(parents=True)
    command = [sys.executable, "-u", "-m", "football_tracking", "run", "--input", str(video), "--output", str(output),
               "--detector", "rfdetr", "--detector-checkpoint", str(CHECKPOINT), "--model-size", "small",
               "--tracker", TRACKER, "--device", DEVICE, "--threshold", str(CONFIDENCE_THRESHOLD),
               "--start-frame", str(START_FRAME), "--max-memory-mb", str(MAX_MEMORY_MB)]
    if END_FRAME is not None:
        command += ["--end-frame", str(END_FRAME)]
    for cut in MANUAL_CUTS:
        command += ["--manual-cut", str(cut)]
    env = os.environ.copy()
    env["PYTHONPATH"] = str(REPO_DIR / "src") + (os.pathsep + env["PYTHONPATH"] if env.get("PYTHONPATH") else "")
    (output / "comando.json").write_text(json.dumps(command, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"Video: {video}\nSalida: {output}\nEjecutando RF-DETR real + {TRACKER}; puede tardar en CPU.", flush=True)
    with (output / "ejecucion.log").open("w", encoding="utf-8") as log:
        process = subprocess.Popen(command, cwd=REPO_DIR, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace", bufsize=1)
        assert process.stdout is not None
        for line in process.stdout:
            print(line, end="", flush=True)
            log.write(line)
            log.flush()
        code = process.wait()
    if code:
        print(f"El análisis falló (código {code}). Revisa {output / 'ejecucion.log'}", file=sys.stderr)
        return code
    align_exported_audio(video, output)
    make_report(video, output)
    print(f"\nAbre este reporte en tu navegador: {output / 'revision.html'}")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except KeyboardInterrupt:
        raise SystemExit("Prueba interrumpida por el usuario.")
