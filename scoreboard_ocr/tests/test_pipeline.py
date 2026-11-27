import csv
from subprocess import CompletedProcess

import pytest
from PIL import Image, ImageDraw, ImageFont

from scoreboard_ocr import Frame, Profile, SourceIdentity, process


def test_real_clock_timeline(tmp_path):
    font = ImageFont.truetype("DejaVuSansMono.ttf", 40)
    readings = ["10:00", "10:00", "09:59", "09:59", "09:58", "09:58",
                "09:58", "09:58", "", ""]
    def source():
        for index, reading in enumerate(readings):
            img = Image.new("RGB", (340, 60), "white")
            draw = ImageDraw.Draw(img)
            draw.text((4, 0), "08:01", font=font, fill="black")
            draw.text((180, 0), reading, font=font, fill="black")
            yield Frame(index / 2, (index + 1) / 2, img, True)

    result = process(source(), SourceIdentity("game", "video", "url", "ESPN"),
                     Profile("espn-v1", (340, 60), (0, 0, 340, 60), (160, 0, 340, 60)), tmp_path)
    assert (result.status, result.start_s, result.end_s) == ("complete", 0, 5)
    assert sorted(p.name for p in tmp_path.iterdir()) == ["intervalos_revision.csv", "ocr_frames.csv"]
    with (tmp_path / "ocr_frames.csv").open() as stream:
        rows = list(csv.DictReader(stream))
    assert [row["game_clock_raw"] for row in rows] == readings
    assert rows[1]["game_clock_state"] != "stopped"
    assert rows[-1]["scoreboard_visible"] == "true"
    with (tmp_path / "intervalos_revision.csv").open() as stream:
        intervals = list(csv.DictReader(stream))
    assert [r["game_clock_state"] for r in intervals] == ["unknown", "running", "stopped", "unknown"]
    assert intervals[0]["start_s"] == rows[0]["video_time_s"]
    assert float(intervals[-1]["end_s"]) == 5
    assert all(a["end_s"] == b["start_s"] for a,b in zip(intervals, intervals[1:]))


def test_failure_releases_new_outputs_and_preserves_existing_file(tmp_path):
    existing = tmp_path / "intervalos_revision.csv"
    existing.write_text("existing")
    with pytest.raises(FileExistsError):
        process([], SourceIdentity("m", "v", "", ""), Profile("v1", (1, 1), (0, 0, 1, 1), (0, 0, 1, 1)), tmp_path)
    assert existing.read_text() == "existing"
    assert list(tmp_path.iterdir()) == [existing]


def test_sampling_on_media_times_with_short_stop_threshold(tmp_path, monkeypatch):
    # Substitute only the external OCR executable. This case tests timing and CSVs.
    monkeypatch.setattr("subprocess.run", lambda *a, **kw: CompletedProcess([], 0, b"05:00\n"))
    image = Image.new("L", (8, 8))
    frames = (Frame(100 + i / 4, 100 + (i + 1) / 4, image) for i in range(6))
    box = (0, 0, 8, 8)
    profile = Profile("test-v1", image.size, box, box, fps=2, stop_after_s=0.5)
    process(frames, SourceIdentity("m", "v", "url", "Test"), profile, tmp_path)
    with (tmp_path / "ocr_frames.csv").open() as stream:
        rows = list(csv.DictReader(stream))
    assert [float(row["video_time_s"]) for row in rows] == [100, 100.5, 101]
    assert [row["game_clock_state"] for row in rows] == ["unknown", "unknown", "stopped"]
    assert all(row["scoreboard_visible"] == row["down"] == row["ocr_confidence"] == "" for row in rows)


def test_sampling_does_not_repeat_a_tick_at_fractional_source_times(tmp_path, monkeypatch):
    monkeypatch.setattr("subprocess.run", lambda *a, **kw: CompletedProcess([], 0, b"05:00\n"))
    image = Image.new("L", (8, 8))
    box = (0, 0, 8, 8)
    timestamps = [100.0, 100.55, 100.6, 100.65, 100.8, 100.85]
    frames = (Frame(start, end, image, True) for start, end in zip(timestamps, timestamps[1:]))

    result = process(frames, SourceIdentity("m", "v", "url", "Test"),
                     Profile("test-v1", image.size, box, box, fps=5), tmp_path)

    with (tmp_path / "ocr_frames.csv").open() as stream:
        rows = list(csv.DictReader(stream))
    assert [float(row["video_time_s"]) for row in rows] == [100.0, 100.55, 100.6, 100.8]
    assert result.end_s == 100.85
