import io
import json
from dataclasses import asdict
from subprocess import CompletedProcess

import pytest
from PIL import Image

from scoreboard_ocr import Frame, Profile, SourceIdentity
from scoreboard_ocr.evaluation import evaluate

IDENTITY = SourceIdentity("pilot", "test-video", "fixture:pilot", "Test")
PROFILE = Profile("test-v1", (16, 8), (0, 0, 16, 8), (0, 0, 8, 8),
                  fps=1, play_clock=(8, 0, 16, 8))


def source(monkeypatch, game, play):
    def ocr(command, *, input, **kwargs):
        with Image.open(io.BytesIO(input)) as crop:
            index, clock, _ = crop.getpixel((0, 0))
        return CompletedProcess(command, 0, (play if clock else game)[index].encode())

    monkeypatch.setattr("subprocess.run", ocr)
    for index in range(len(game)):
        image = Image.new("RGB", PROFILE.geometry, (index, 0, 0))
        image.paste((index, 1, 0), PROFILE.play_clock)
        yield Frame(index, index + 1, image, True)


def reference(tmp_path, *, intervals, readings=(), **overrides):
    path = tmp_path / "manual.json"
    path.write_text(json.dumps({
        "schema_version": 1,
        "source": asdict(IDENTITY),
        "profile_id": PROFILE.profile_id,
        "timebase": "source_seconds",
        "start_s": intervals[0]["start_s"],
        "end_s": intervals[-1]["end_s"],
        "evidence": "synthetic",
        "provenance": "Controlled scoreboard readings",
        "readings": list(readings),
        "intervals": intervals,
        **overrides,
    }), encoding="utf8")
    return path


def interval(start_s, end_s, game_clock_state):
    return dict(start_s=start_s, end_s=end_s, game_clock_state=game_clock_state,
                scoreboard_visible=True)


def test_evaluates_separate_clock_denominators_and_missing_samples(tmp_path, monkeypatch):
    review = reference(tmp_path, intervals=[interval(0, 3, "running")], readings=[
        {"video_time_s": 0, "game_clock_s": 600, "play_clock_s": 20},
        {"video_time_s": 1, "game_clock_s": 599, "play_clock_s": 19},
        {"video_time_s": 1.5, "game_clock_s": 599, "play_clock_s": 18},
        {"video_time_s": 2, "game_clock_s": 598, "play_clock_s": None},
    ])
    output = tmp_path / "run"
    report = evaluate(source(monkeypatch, ["10:00", "", "09:58"], ["20", "20", ""]),
                      IDENTITY, PROFILE, output, reference=review)

    assert report["evidence"] == "synthetic"
    for field, expected in [
        ("game_clock", dict(expected=4, correct=2, incorrect=0, missing=2,
                            accuracy=0.5, valid_samples=2, samples=3, valid_coverage=2 / 3)),
        ("play_clock", dict(expected=3, correct=1, incorrect=1, missing=1,
                            accuracy=1 / 3, valid_samples=2, samples=3, valid_coverage=2 / 3)),
    ]:
        assert report["readings"][field] == expected
    assert {path.name for path in output.iterdir()} == {"ocr_frames.csv", "intervalos_revision.csv"}
    assert "human_review" in report["pending"]


def test_reports_temporal_confusion_shift_fragment_and_fusion(tmp_path, monkeypatch):
    review = reference(tmp_path, intervals=[
        interval(0, 0.5, "unknown"), interval(0.5, 2, "running"),
        interval(2, 3, "stopped"), interval(3, 9, "running"),
    ], evidence="manual_partial")
    game = ["10:00", "09:59", "09:58", "09:57", "", "", "09:54", "09:53", "09:52"]
    report = evaluate(source(monkeypatch, game, [""] * len(game)),
                      IDENTITY, PROFILE, tmp_path / "run", reference=review)

    assert report["measured_scope_s"] == (0, 9)
    assert report["evidence"] == "manual_partial"
    assert not report["evaluated_full_source"]
    timeline = report["timeline"]["game_clock_state"]
    assert timeline["duration_s"] == 9
    assert report["coverage_s"]["unknown_game_clock_state"] == 4
    assert timeline["confusion_s"] == {
        "unknown": {"unknown": 0.5},
        "running": {"unknown": 3.5, "running": 4},
        "stopped": {"running": 1},
    }
    assert timeline["transitions"]["matched"] == [
        {"from": "unknown", "to": "running", "reference_time_s": 0.5,
         "observed_time_s": 1, "error_s": 0.5},
    ]
    assert timeline["transitions"]["mean_absolute_error_s"] == 0.5
    assert len(timeline["transitions"]["missed"]) == 2
    assert len(timeline["transitions"]["unexpected"]) == 2
    assert timeline["fragmentations"] == [
        {"start_s": 3, "end_s": 9, "label": "running", "matching_intervals": 2},
    ]
    assert timeline["fusions"] == [
        {"start_s": 1, "end_s": 4, "label": "running", "matching_intervals": 2},
    ]
    assert report["timeline"]["scoreboard_visible"]["confusion_s"] == {"true": {"true": 9}}


@pytest.mark.parametrize(("overrides", "error"), [
    ({"source": {**asdict(IDENTITY), "video_id": "another-video"}}, "source"),
    ({"profile_id": "wrong-layout"}, "profile"),
    ({"timebase": "clip_seconds"}, "source_seconds"),
    ({"end_s": 3}, "partition"),
])
def test_rejects_incompatible_reference_before_processing(tmp_path, overrides, error):
    review = reference(tmp_path, intervals=[interval(0, 2, "unknown")], **overrides)
    output = tmp_path / "run"
    with pytest.raises(ValueError, match=error):
        evaluate([], IDENTITY, PROFILE, output, reference=review)
    assert not output.exists()


def test_absent_reference_preserves_processing_and_descriptive_coverage(tmp_path, monkeypatch):
    report = evaluate(source(monkeypatch, ["10:00", "10:00"], ["20", ""]),
                      IDENTITY, PROFILE, tmp_path / "run")

    assert report["evidence"] == "none"
    assert report["timeline"] is None
    assert not report["evaluated_full_source"]
    assert report["processing"]["resolution"] == (16, 8)
    assert report["readings"]["game_clock"]["accuracy"] is None
    assert report["coverage_s"]["unknown_game_clock_state"] == 2
    assert report["pending"] == ["human_review"]


@pytest.mark.parametrize("review_end", [2, 3])
def test_whole_source_requires_matching_full_manual_scope(tmp_path, monkeypatch, review_end):
    review = reference(tmp_path, intervals=[interval(0, review_end, "unknown")], readings=[
        {"video_time_s": 0, "game_clock_s": 600, "play_clock_s": 20},
        {"video_time_s": review_end - 1, "game_clock_s": 600, "play_clock_s": 20},
    ], evidence="manual_complete", provenance="Reviewer A, full source")
    report = evaluate(source(monkeypatch, ["10:00", "10:00"], ["20", "20"]),
                      IDENTITY, PROFILE, tmp_path / "run", reference=review)

    assert report["evaluated_full_source"] is (review_end == 2)
    assert report["excluded_reference_readings"] == review_end - 2
    assert report["measured_scope_s"] == (0, 2)
    assert report["readings"]["game_clock"]["accuracy"] == 1
    assert report["pending"] == ([] if review_end == 2 else ["unprocessed_reference_scope"])


def test_reference_reading_inside_source_discontinuity_is_missing(tmp_path, monkeypatch):
    review = reference(tmp_path, intervals=[interval(0, 3, "unknown")], readings=[
        {"video_time_s": 0, "game_clock_s": 600, "play_clock_s": 20},
        {"video_time_s": 1, "game_clock_s": 600, "play_clock_s": 20},
        {"video_time_s": 2, "game_clock_s": 600, "play_clock_s": 20},
    ], evidence="manual_complete")
    frames = source(monkeypatch, ["10:00", "10:00"], ["20", "20"])
    frames_with_gap = (Frame(index * 2, index * 2 + 1, frame.image, True)
                       for index, frame in enumerate(frames))
    report = evaluate(frames_with_gap, IDENTITY, PROFILE, tmp_path / "run", reference=review)

    assert report["coverage_s"]["source_discontinuities"] == 1
    assert report["readings"]["game_clock"]["correct"] == 2
    assert report["readings"]["game_clock"]["missing"] == 1
    assert report["pending"] == ["source_discontinuities"]
    assert not report["evaluated_full_source"]
