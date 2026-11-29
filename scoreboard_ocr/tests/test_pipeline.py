import csv
from subprocess import CompletedProcess

import pytest
from PIL import Image, ImageDraw, ImageFont

from scoreboard_ocr import Frame, Profile, SourceIdentity, process


def _process_readings(tmp_path, monkeypatch, samples, *, boundaries=None):
    readings = iter(raw for raw, visible in samples if visible is not False)

    def ocr(*args, **kwargs):
        return CompletedProcess([], 0, next(readings).encode())

    monkeypatch.setattr("subprocess.run", ocr)
    image = Image.new("L", (8, 8))
    box = (0, 0, 8, 8)
    if boundaries is None:
        boundaries = [index / 2 for index in range(len(samples) + 1)]
    frames = (Frame(start, end, image, visible)
              for start, end, (_, visible) in zip(boundaries, boundaries[1:], samples))
    result = process(frames, SourceIdentity("m", "v", "url", "Test"),
                     Profile("test-v1", image.size, box, box), tmp_path)
    assert result.status == "complete"
    assert (result.start_s, result.end_s) == (boundaries[0], boundaries[-1])
    with (tmp_path / "ocr_frames.csv").open(newline="") as stream:
        observations = list(csv.DictReader(stream))
    with (tmp_path / "intervalos_revision.csv").open(newline="") as stream:
        intervals = list(csv.DictReader(stream))
    spans = [(float(row["start_s"]), float(row["end_s"])) for row in intervals]
    assert all(start < end for start, end in spans)
    assert spans[0][0] == result.start_s and spans[-1][1] == result.end_s
    assert all(end == start for (_, end), (start, _) in zip(spans, spans[1:]))
    return observations, intervals


@pytest.mark.parametrize("outlier", ["09:57", "08:59", "09:65", "garbled"])
def test_isolated_ocr_outlier_preserves_raw_without_splitting_running_clock(tmp_path, monkeypatch, outlier):
    readings = ["10:00", "10:00", "09:59", "09:59", "09:58", outlier, "09:58", "09:57", "09:57", "09:56"]
    observations, intervals = _process_readings(tmp_path, monkeypatch, [(raw, True) for raw in readings])

    assert [row["game_clock_raw"] for row in observations] == readings
    rejected = observations[5]
    assert (rejected["game_clock_s"], rejected["game_clock_valid"], rejected["game_clock_state"]) == (
        "", "false", "running",
    )
    assert [row["game_clock_state"] for row in intervals] == ["unknown", "running"]
    assert (intervals[-1]["game_clock_start"], intervals[-1]["game_clock_end"]) == ("09:59", "09:56")


def test_ambiguous_gap_distinguishes_visibility_and_requires_fresh_evidence(tmp_path, monkeypatch):
    samples = [(raw, True) for raw in ["10:00", "10:00", "09:59", "09:59", "09:70", "??"]]
    samples += [("", False), ("", None)] + [("00:00", None)] * 4

    observations, intervals = _process_readings(tmp_path, monkeypatch, samples)

    assert [(row["scoreboard_visible"], row["game_clock_raw"], row["game_clock_s"])
            for row in observations[4:9]] == [
        ("true", "09:70", ""), ("true", "??", ""), ("false", "", ""), ("", "", ""), ("", "00:00", "0"),
    ]
    assert [row["game_clock_state"] for row in observations[4:]] == ["unknown"] * 7 + ["stopped"]
    assert [(row["start_s"], row["scoreboard_visible"], row["reason"]) for row in intervals[2:-1]] == [
        ("2.0", "true", "unreadable clock"), ("3.0", "false", "scoreboard absent"),
        ("3.5", "", "unreadable clock"), ("4.0", "", "insufficient clock evidence"),
    ]
    assert all(row["classification"] == "insufficient_info" for row in intervals[2:-1])
    assert intervals[-1]["game_clock_start"] == "00:00"


def test_clock_stops_resumes_and_breaks_at_a_sustained_correction(tmp_path, monkeypatch):
    readings = ["05:00", "05:00", "04:59", "04:59", "04:59", "04:59", "04:58", "04:58",
                "15:00", "15:00", "14:59", "14:59"]
    observations, intervals = _process_readings(tmp_path, monkeypatch, [(raw, True) for raw in readings])

    assert [(row["start_s"], row["game_clock_state"], row["reason"]) for row in intervals] == [
        ("0.0", "unknown", "insufficient clock evidence"), ("1.0", "running", ""),
        ("2.5", "stopped", ""), ("3.0", "running", ""), ("4.0", "unknown", "clock discontinuity"),
        ("4.5", "unknown", "insufficient clock evidence"), ("5.0", "running", ""),
    ]
    assert observations[8]["game_clock_raw"] == "15:00"
    assert observations[8]["game_clock_valid"] == "false" and observations[8]["game_clock_s"] == ""
    assert (intervals[3]["game_clock_end"], intervals[-1]["game_clock_start"]) == ("04:58", "14:59")
    assert {row["classification"] for row in intervals} == {"clock_interval", "insufficient_info"}


def test_sustained_double_speed_breaks_running_clock(tmp_path, monkeypatch):
    readings = ["10:00", "10:00", "09:59", "09:59", "09:58", "09:57", "09:56", "09:55"]
    observations, intervals = _process_readings(tmp_path, monkeypatch, [(raw, True) for raw in readings])

    assert observations[4]["game_clock_state"] == "running"
    assert observations[5]["game_clock_raw"] == "09:57"
    assert observations[5]["game_clock_s"] == ""
    assert all(row["game_clock_state"] == "unknown" for row in observations[5:])
    assert intervals[1]["end_s"] == "2.5"
    assert intervals[2]["reason"] == "clock discontinuity"


@pytest.mark.parametrize("outlier", ["garbled", "08:59", "09:58"])
def test_isolated_noise_does_not_hide_a_confirmed_restart(tmp_path, monkeypatch, outlier):
    readings = ["10:00"] * 4 + ["09:59", outlier, "09:59", "09:58", "09:58"]
    observations, intervals = _process_readings(tmp_path, monkeypatch, [(raw, True) for raw in readings])

    assert [row["game_clock_state"] for row in intervals] == ["unknown", "stopped", "running"]
    assert intervals[-1]["start_s"] == "2.0"
    assert observations[5]["game_clock_raw"] == outlier
    assert observations[5]["game_clock_valid"] == "false"


def test_run_without_a_readable_scoreboard_still_has_full_coverage(tmp_path, monkeypatch):
    observations, intervals = _process_readings(tmp_path, monkeypatch, [("", None)] * 6)

    assert all(row["game_clock_s"] == row["scoreboard_visible"] == "" for row in observations)
    assert len(intervals) == 1
    interval = intervals[0]
    assert (interval["game_clock_state"], interval["classification"], interval["reason"]) == (
        "unknown", "insufficient_info", "unreadable clock",
    )


def test_unconfirmed_drop_at_end_stays_unknown(tmp_path, monkeypatch):
    samples = [(raw, True) for raw in ["05:00", "05:00", "04:59"]]

    observations, intervals = _process_readings(tmp_path, monkeypatch, samples)

    assert observations[-1]["game_clock_s"] == "299"
    assert observations[-1]["game_clock_valid"] == "true"
    assert observations[-1]["game_clock_state"] == "unknown"
    assert len(intervals) == 1 and intervals[0]["classification"] == "insufficient_info"


@pytest.mark.parametrize("boundaries,valid", [
    ([0.0, 1.0000000000000002, 1.5, 2.0], "false"),
    ([3.4, 4.4, 4.9, 5.4], "false"),
    ([0.0, 1.000001, 1.5, 2.0], "true"),
])
def test_rounding_noise_does_not_allow_a_two_second_drop_in_one_second(tmp_path, monkeypatch, boundaries, valid):
    samples = [(raw, True) for raw in ["05:00", "04:58", "04:58"]]
    observations, intervals = _process_readings(tmp_path, monkeypatch, samples, boundaries=boundaries)

    assert observations[1]["game_clock_raw"] == "04:58"
    assert observations[1]["game_clock_valid"] == valid
    assert intervals[1]["reason"] == ("clock discontinuity" if valid == "false" else "")


def test_known_occlusion_between_sampling_ticks_is_preserved(tmp_path, monkeypatch):
    boundaries = [index / 4 for index in range(12)]
    samples = [("05:00", index != 7) for index in range(11)]
    observations, intervals = _process_readings(tmp_path, monkeypatch, samples, boundaries=boundaries)

    assert [(float(row["video_time_s"]), row["game_clock_state"]) for row in observations[3:]] == [
        (1.5, "stopped"), (1.75, "unknown"), (2, "unknown"), (2.5, "unknown"),
    ]
    assert [(float(row["start_s"]), float(row["end_s"]), row["reason"]) for row in intervals[2:]] == [
        (1.75, 2, "scoreboard absent"), (2, 2.75, "insufficient clock evidence"),
    ]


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
