import csv
import io
import json
from subprocess import CalledProcessError, CompletedProcess

from PIL import Image, ImageDraw, ImageFont

from scoreboard_ocr import Frame, Profile, SourceIdentity, process


def _run(tmp_path, monkeypatch, game, auxiliary, *, visible=None, fields=(True, True, True)):
    identity = SourceIdentity('game, "A"', "v", "url", "Test")
    boxes = [(0, 0, 8, 8), (8, 0, 16, 8), (16, 0, 24, 8), (24, 0, 32, 8)]
    profile = Profile(
        "test-v1", (32, 8), (0, 0, 32, 8), boxes[0],
        play_clock=boxes[1] if fields[0] else None,
        down=boxes[2] if fields[1] else None,
        distance=boxes[3] if fields[2] else None,
    )
    visibility = [True] * len(game) if visible is None else visible

    def ocr(command, *, input, **kwargs):
        with Image.open(io.BytesIO(input)) as crop:
            low, field, high = crop.getpixel((0, 0))
        index = 256 * high + low
        assert visibility[index] is not False
        assert field == 0 or fields[field - 1]
        raw = game[index] if field == 0 else auxiliary[index][field - 1]
        if raw is None:
            raise CalledProcessError(1, command)
        return CompletedProcess(command, 0, raw.encode())

    def source():
        for index, marker in enumerate(visibility):
            image = Image.new("RGB", profile.geometry)
            for field, box in enumerate(boxes):
                image.paste((index % 256, field, index // 256), box)
            yield Frame(index / 2, (index + 1) / 2, image, marker)

    monkeypatch.setattr("subprocess.run", ocr)
    result = process(source(), identity, profile, tmp_path)

    assert (result.status, result.start_s, result.end_s) == ("complete", 0, len(game) / 2)
    assert {p.name for p in tmp_path.iterdir()} == {"ocr_frames.csv", "intervalos_revision.csv"}
    with (tmp_path / "ocr_frames.csv").open(newline="", encoding="utf8") as stream:
        observations = list(csv.DictReader(stream))
    with (tmp_path / "intervalos_revision.csv").open(newline="", encoding="utf8") as stream:
        intervals = list(csv.DictReader(stream))
    assert all(row["match_id"] == 'game, "A"' for row in observations + intervals)
    return observations, intervals


def test_auxiliary_events_stay_inside_one_running_interval(tmp_path, monkeypatch):
    game = ["10:00", "09:59", "09:58", "09:57", "09:56", "09:55", "09:54"]
    game = [raw for raw in game for _ in range(2)]
    play = ["20", "20", ":19", "19", "18", "40", "40", "39", "39", "38", "40", "40", "39", "39"]
    downs = ["1st"] * 5 + ["2nd"] * 5 + ["3rd"] * 4
    distances = ["10"] * 5 + ["7"] * 5 + ["GOAL"] * 4
    observations, intervals = _run(tmp_path, monkeypatch, game, list(zip(play, downs, distances)))

    assert [row["game_clock_state"] for row in intervals] == ["unknown", "running"]
    interval = intervals[-1]
    assert (interval["start_s"], interval["end_s"], interval["classification"]) == ("1.0", "7.0", "clock_interval")
    assert (interval["play_clock_start"], interval["play_clock_end"]) == ("19", "39")
    assert (interval["play_clock_state"], interval["play_clock_reset_count"]) == ("mixed", "2")
    assert (interval["down_start"], interval["down_end"], interval["distance_start"], interval["distance_end"]) == (
        "1", "3", "10", "goal",
    )
    assert json.loads(interval["notes"]) == [
        {"type": "play_clock_possible_reset", "video_time_s": 2.5, "from": 18, "to": 40},
        {"type": "down_change", "video_time_s": 2.5, "from": 1, "to": 2},
        {"type": "distance_change", "video_time_s": 2.5, "from": 10, "to": 7},
        {"type": "play_clock_possible_reset", "video_time_s": 5.0, "from": 38, "to": 40},
        {"type": "down_change", "video_time_s": 5.0, "from": 2, "to": 3},
        {"type": "distance_change", "video_time_s": 5.0, "from": 7, "to": "goal"},
    ]
    assert observations[2]["play_clock_raw"] == ":19"
    assert (observations[2]["play_clock_s"], observations[2]["play_clock_valid"]) == ("19", "true")
    assert (observations[10]["down_raw"], observations[10]["down"]) == ("3rd", "3")
    assert (observations[10]["distance_raw"], observations[10]["distance"]) == ("GOAL", "goal")
    assert [observations[i]["play_clock_state"] for i in (0, 1, 2, 5)] == [
        "unknown", "stable", "counting_down", "possible_reset",
    ]


def test_optional_regions_leave_their_csv_fields_blank(tmp_path, monkeypatch):
    game = ["10:00", "10:00", "09:59", "09:59"]
    observations, intervals = _run(tmp_path, monkeypatch, game, [(None, None, None)] * 4,
                                  fields=(False, False, False))

    assert all(row["play_clock_valid"] == row["play_clock_state"] == row["down"] == row["distance"] == ""
               for row in observations)
    assert intervals[-1]["game_clock_state"] == "running"
    assert all(row["play_clock_reset_count"] == row["notes"] == "" for row in intervals)


def test_isolated_play_clock_spike_does_not_create_reset_or_reject_recovery(tmp_path, monkeypatch):
    game = ["10:00", "10:00", "09:59", "09:59", "09:58", "09:58"]
    play = ["17", "17", "16", "39", "15", "15"]
    observations, intervals = _run(tmp_path, monkeypatch, game, [(raw, "1", "10") for raw in play])

    assert (observations[3]["play_clock_raw"], observations[3]["play_clock_s"],
            observations[3]["play_clock_valid"]) == ("39", "", "false")
    assert (observations[4]["play_clock_s"], observations[4]["play_clock_state"]) == ("15", "counting_down")
    assert (intervals[-1]["game_clock_state"], intervals[-1]["play_clock_reset_count"],
            intervals[-1]["notes"]) == ("running", "0", "")


def test_auxiliary_errors_and_hidden_graphics_do_not_invent_events(tmp_path, monkeypatch):
    game = ["10:00", "10:00", "09:59", "09:59", "09:58", "09:58", "09:57", "09:57", "", "09:56"]
    readings = [("10", "1", "10"), ("10", "1", "10"), ("9", "1", "10"), ("??", "5th", "bad"),
                ("25", "2nd", "7"), ("17", "2nd", "7"), (None, None, "7"), ("0", "3rd", "7"),
                ("40", "2nd", "GOAL"), ("40", "2nd", "0")]
    observations, intervals = _run(tmp_path, monkeypatch, game, readings, visible=[True] * 8 + [False, True])

    assert [(row["play_clock_raw"], row["play_clock_s"], row["play_clock_valid"], row["play_clock_state"])
            for row in observations[3:]] == [
        ("??", "", "false", "unknown"), ("25", "25", "true", "unknown"),
        ("17", "", "false", "unknown"), ("", "", "false", "unknown"), ("0", "0", "true", "unknown"),
        ("", "", "false", "not_visible"), ("40", "40", "true", "unknown"),
    ]
    assert (observations[3]["down_raw"], observations[3]["down"], observations[3]["distance_raw"],
            observations[3]["distance"]) == ("5th", "", "bad", "")
    assert [row["game_clock_state"] for row in observations[3:8]] == ["running"] * 5
    assert [(row["play_clock_state"], row["play_clock_reset_count"]) for row in intervals[-3:]] == [
        ("mixed", "0"), ("not_visible", ""), ("unknown", "0"),
    ]
    assert all(row["notes"] == "" for row in intervals)
    assert observations[-1]["distance"] == "0"


def test_auxiliary_ocr_keeps_invalid_signs_and_punctuation(tmp_path):
    font = ImageFont.truetype("DejaVuSansMono.ttf", 42)
    boxes = ((0, 0, 165, 70), (165, 0, 265, 70), (265, 0, 390, 70), (390, 0, 520, 70))
    image = Image.new("RGB", (520, 70), "white")
    draw = ImageDraw.Draw(image)
    for box, label in zip(boxes, ("05:00", "-1", "-1", "3.4")):
        draw.text((box[0] + 4, 5), label, font=font, fill="black")
    profile = Profile("test-v1", image.size, (0, 0, 520, 70), boxes[0], play_clock=boxes[1],
                      down=boxes[2], distance=boxes[3])

    process([Frame(0, 0.5, image, True)], SourceIdentity("m", "v", "url", "Test"), profile, tmp_path)

    with (tmp_path / "ocr_frames.csv").open(newline="", encoding="utf8") as stream:
        row = next(csv.DictReader(stream))
    assert (row["play_clock_raw"], row["down_raw"], row["distance_raw"]) == ("-1", "-1", "3.4")
    assert row["play_clock_s"] == row["down"] == row["distance"] == ""
    assert row["game_clock_s"] == "300"


def test_long_interval_keeps_all_auxiliary_notes_in_order(tmp_path, monkeypatch):
    sample_count = 700
    game = [f"{seconds // 60:02d}:{seconds % 60:02d}" for seconds in
            (900 - index // 2 for index in range(sample_count))]
    readings = [("20", str(1 + index % 2), str(5 + index % 2)) for index in range(sample_count)]
    _, intervals = _run(tmp_path, monkeypatch, game, readings)

    assert [row["game_clock_state"] for row in intervals] == ["unknown", "running"]
    notes = intervals[-1]["notes"]
    assert len(notes) > 65536
    events = json.loads(notes)
    assert len(events) == 2 * (sample_count - 2)
    assert events[0] == {"type": "down_change", "video_time_s": 1.0, "from": 2, "to": 1}
    assert events[-1] == {"type": "distance_change", "video_time_s": 349.5, "from": 5, "to": 6}
