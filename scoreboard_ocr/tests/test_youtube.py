import csv
import io
import json
import tracemalloc
from contextlib import nullcontext
from email.message import Message
from fractions import Fraction
from pathlib import Path
from subprocess import CompletedProcess
from types import SimpleNamespace
from urllib.error import HTTPError

import av
import pytest
from PIL import Image
from yt_dlp import YoutubeDL

from scoreboard_ocr import Profile, SourceIdentity, process
from scoreboard_ocr.evaluation import evaluate


LINK = "  https://youtu.be/mBAEOHhuNo8?t=123&list=playlist  "
CANONICAL = "https://www.youtube.com/watch?v=mBAEOHhuNo8"
SIGNED = "https://media.example/stream?signature=private"
IDENTITY = SourceIdentity("game", "caller-id", "caller-url", "ESPN")
GEOMETRY = (64, 64)
PROFILE = Profile("test-v1", GEOMETRY, (0, 0, 64, 64), (0, 0, 64, 64), fps=10)


def _video(ticks: list[int], rate: int) -> bytes:
    output = io.BytesIO()
    with av.open(output, "w", format="webm") as container:
        stream = container.add_stream("libvpx-vp9", rate=rate)
        stream.width, stream.height = GEOMETRY
        stream.pix_fmt = "yuv420p"
        image = Image.new("RGB", GEOMETRY, "white")
        for tick in ticks:
            frame = av.VideoFrame.from_image(image)
            frame.pts = tick
            frame.time_base = Fraction(1, rate)
            container.mux(stream.encode(frame))
        container.mux(stream.encode(None))
    return output.getvalue()


class _Response(io.BytesIO):
    def __init__(self, data: bytes):
        super().__init__(data)
        self.headers = {"Content-Length": str(len(data))}
        self.max_read = 0

    def read(self, size: int | None = -1) -> bytes:
        assert size is not None and 0 <= size <= 64 * 1024
        self.max_read = max(self.max_read, size)
        return super().read(size)


def _remote(monkeypatch, ticks: list[int], *, duration: float, rate: int = 10,
            video_id: str = "mBAEOHhuNo8") -> _Response:
    def resolve(self, url, *, download):
        assert url == f"https://www.youtube.com/watch?v={video_id}"
        assert download is False
        return {
            "id": video_id,
            "live_status": "was_live",
            "duration": duration,
            "url": SIGNED,
            "width": 64,
            "height": 64,
            "ext": "webm",
            "protocol": "https",
        }

    response = _Response(_video(ticks, rate))

    def open_http(request, *, timeout):
        assert request.full_url == SIGNED
        assert timeout > 0
        return response

    monkeypatch.setattr(YoutubeDL, "extract_info", resolve)
    monkeypatch.setattr("urllib.request.urlopen", open_http)
    monkeypatch.setattr("subprocess.run", lambda *a, **kw: CompletedProcess([], 0, b"05:00\n"))
    return response


def _rows(directory: Path, name: str) -> list[dict[str, str]]:
    with (directory / name).open(newline="") as source:
        return list(csv.DictReader(source))


def test_remote_preview_configures_reusable_profile_and_both_csvs(tmp_path, monkeypatch):
    from scoreboard_ocr import preview_frame

    response = _remote(monkeypatch, list(range(10)), duration=1)
    preview = preview_frame(LINK, at_s=0.35)
    assert (preview.start_s, preview.end_s, preview.image.size) == (0.3, 0.4, GEOMETRY)
    assert response.closed
    assert list(tmp_path.iterdir()) == []

    profile = Profile("espn-bottom-v2", preview.image.size, (8, 32, 64, 64), (9, 33, 30, 52),
                      fps=10, stop_after_s=0.2, down=(38, 33, 50, 52))
    path = tmp_path / "profile.json"
    profile.save(path)
    data = json.loads(path.read_text(encoding="utf8"))
    assert data["play_clock"] is None and data["distance"] is None
    assert data["down"] == [38, 33, 50, 52]
    reused = Profile.load(path)
    assert reused == profile

    _remote(monkeypatch, list(range(10)), duration=1)

    def read_scoreboard_field(*args, input, **kwargs):
        with Image.open(io.BytesIO(input)) as crop:
            if crop.size == (21, 19):
                return CompletedProcess([], 0, b"05:00\n")
            assert crop.size == (12, 19)
            return CompletedProcess([], 0, b"3RD\n")

    monkeypatch.setattr("subprocess.run", read_scoreboard_field)
    output = tmp_path / "run"
    result = process(LINK, IDENTITY, reused, output)

    assert (result.status, result.end_s) == ("complete", 1)
    frames = _rows(output, "ocr_frames.csv")
    intervals = _rows(output, "intervalos_revision.csv")
    assert {row["game_clock_valid"] for row in frames} == {"true"}
    assert {(row["down_raw"], row["down"]) for row in frames} == {("3RD", "3")}
    assert all(row["play_clock_raw"] == row["distance"] == "" for row in frames)
    assert intervals[-1]["game_clock_state"] == "stopped"
    for row in frames + intervals:
        assert (row["match_id"], row["video_id"], row["source_url"], row["broadcast"], row["profile_id"]) == (
            "game", "mBAEOHhuNo8", CANONICAL, "ESPN", "espn-bottom-v2",
        )
    assert {p.relative_to(tmp_path).as_posix() for p in tmp_path.rglob("*") if p.is_file()} == {
        "profile.json", "run/ocr_frames.csv", "run/intervalos_revision.csv",
    }


def test_profile_change_partitions_a_gap_and_resets_game_clock(tmp_path, monkeypatch):
    _remote(monkeypatch, [0, 1, 2, 6, 7, 8, 9], duration=1)
    first = Profile("espn-top-v1", GEOMETRY, PROFILE.scoreboard, (0, 0, 32, 32),
                    fps=10, stop_after_s=0.15)
    second = Profile("espn-bottom-v2", GEOMETRY, PROFILE.scoreboard, (32, 32, 64, 64),
                     fps=10, stop_after_s=0.15)

    result = process(LINK, IDENTITY, first, tmp_path, profile_changes=[(0.45, second)])

    assert (result.status, result.end_s) == ("complete", 1)
    frames = _rows(tmp_path, "ocr_frames.csv")
    assert [(float(row["video_time_s"]), row["profile_id"]) for row in frames] == [
        (0, first.profile_id), (0.1, first.profile_id), (0.2, first.profile_id),
        (0.6, second.profile_id), (0.7, second.profile_id), (0.8, second.profile_id),
        (0.9, second.profile_id),
    ]
    assert frames[2]["game_clock_state"] == "stopped"
    assert frames[3]["game_clock_state"] == "unknown"
    intervals = _rows(tmp_path, "intervalos_revision.csv")
    assert [(float(row["start_s"]), float(row["end_s"]), row["profile_id"]) for row in intervals] == [
        (0, 0.2, first.profile_id), (0.2, 0.3, first.profile_id), (0.3, 0.45, first.profile_id),
        (0.45, 0.6, second.profile_id), (0.6, 0.8, second.profile_id), (0.8, 1, second.profile_id),
    ]


def test_incompatible_regions_and_geometry_are_rejected(tmp_path, monkeypatch):
    with pytest.raises(ValueError, match="distance"):
        Profile("test-v2", GEOMETRY, (0, 0, 32, 32), (0, 0, 16, 16), distance=(30, 30, 64, 64))
    with pytest.raises(ValueError, match="geometry"):
        wrong_geometry = Profile("test-v3", (32, 32), (0, 0, 32, 32), (0, 0, 16, 16))
        process(LINK, IDENTITY, PROFILE, tmp_path / "run", profile_changes=[(0.5, wrong_geometry)])
    assert not (tmp_path / "run").exists()

    response = _remote(monkeypatch, [0, 1, 2], duration=0.3)
    result = process(LINK, IDENTITY, wrong_geometry, tmp_path)
    assert result.status == "failed" and result.start_s is None
    assert "resolution" in result.reason
    assert response.closed
    assert _rows(tmp_path, "ocr_frames.csv") == _rows(tmp_path, "intervalos_revision.csv") == []


def test_profile_change_inside_final_frame_does_not_reuse_prior_reading(tmp_path, monkeypatch):
    _remote(monkeypatch, [0, 1, 2], duration=0.3)
    second = Profile("test-v2", GEOMETRY, PROFILE.scoreboard, (32, 32, 64, 64))

    result = process(LINK, IDENTITY, PROFILE, tmp_path, profile_changes=[(0.25, second)])

    assert (result.status, result.end_s) == ("complete", 0.3)
    assert {row["profile_id"] for row in _rows(tmp_path, "ocr_frames.csv")} == {PROFILE.profile_id}
    before, after = _rows(tmp_path, "intervalos_revision.csv")
    assert before["profile_id"] == PROFILE.profile_id and float(before["end_s"]) == 0.25
    assert after["profile_id"] == second.profile_id
    assert (float(after["start_s"]), float(after["end_s"])) == (0.25, 0.3)
    assert after["game_clock_state"] == "unknown" and after["game_clock_start"] == ""


def test_profile_change_keeps_sampling_on_exact_media_ticks(tmp_path, monkeypatch):
    _remote(monkeypatch, list(range(6)), duration=0.6)
    second = Profile("test-v2", GEOMETRY, PROFILE.scoreboard, (32, 32, 64, 64), fps=10)

    process(LINK, IDENTITY, PROFILE, tmp_path, profile_changes=[(0.1, second)])

    rows = _rows(tmp_path, "ocr_frames.csv")
    assert [float(row["video_time_s"]) for row in rows] == [0, 0.1, 0.2, 0.3, 0.4, 0.5]
    assert [row["profile_id"] for row in rows] == [PROFILE.profile_id] + [second.profile_id] * 5


def test_youtube_uses_canonical_identity_and_preserves_media_gaps(tmp_path, monkeypatch):
    response = _remote(monkeypatch, [0, 1, 2, 12, 13, 14], duration=1.5)

    result = process(LINK, IDENTITY, PROFILE, tmp_path)

    assert (result.status, result.start_s, result.end_s, result.resolution) == ("complete", 0, 1.5, GEOMETRY)
    assert response.closed
    rows = _rows(tmp_path, "ocr_frames.csv")
    assert [float(row["video_time_s"]) for row in rows] == [0, 0.1, 0.2, 1.2, 1.3, 1.4]
    assert all(row["video_id"] == "mBAEOHhuNo8" and row["source_url"] == CANONICAL for row in rows)
    intervals = _rows(tmp_path, "intervalos_revision.csv")
    gap = next(row for row in intervals if row["reason"] == "source discontinuity")
    assert (float(gap["start_s"]), float(gap["end_s"])) == (0.3, 1.2)
    assert gap["classification"] == "insufficient_info"
    assert gap["game_clock_start"] == gap["game_clock_end"] == ""
    assert {file.name for file in tmp_path.iterdir()} == {"ocr_frames.csv", "intervalos_revision.csv"}


def test_youtube_reports_partial_export_for_truncated_http_body(tmp_path, monkeypatch):
    response = _remote(monkeypatch, [0, 1, 2], duration=10)
    response.headers["Content-Length"] = str(len(response.getbuffer()) + 4096)

    result = process(LINK, IDENTITY, PROFILE, tmp_path)

    assert (result.status, result.start_s, result.end_s) == ("partial", 0, 0.3)
    assert result.reason == "HTTP response ended before its declared length"
    assert [float(row["video_time_s"]) for row in _rows(tmp_path, "ocr_frames.csv")] == [0, 0.1, 0.2]
    assert float(_rows(tmp_path, "intervalos_revision.csv")[-1]["end_s"]) == 0.3
    assert response.closed


def test_youtube_reports_partial_when_media_ends_before_precise_metadata(tmp_path, monkeypatch):
    _remote(monkeypatch, [0, 1, 2], duration=0.9)

    result = process(LINK, IDENTITY, PROFILE, tmp_path)

    assert (result.status, result.start_s, result.end_s) == ("partial", 0, 0.3)
    assert result.reason == "Decoded video ended before the declared source duration"


def test_pilot_evaluation_on_incomplete_youtube_run_uses_canonical_video_and_prefix(tmp_path, monkeypatch):
    _remote(monkeypatch, [0, 1, 2], duration=0.9)
    reference = tmp_path / "manual.json"
    reference.write_text(json.dumps({
        "schema_version": 1,
        "source": {"match_id": "game", "video_id": "mBAEOHhuNo8",
                   "source_url": CANONICAL, "broadcast": "ESPN"},
        "profile_id": PROFILE.profile_id,
        "timebase": "source_seconds",
        "start_s": 0,
        "end_s": 0.9,
        "evidence": "manual_complete",
        "provenance": "Controlled full-scope reference",
        "readings": [
            {"video_time_s": 0, "game_clock_s": 300, "play_clock_s": None},
            {"video_time_s": 0.3, "game_clock_s": 300, "play_clock_s": None},
        ],
        "intervals": [{"start_s": 0, "end_s": 0.9,
                       "scoreboard_visible": True, "game_clock_state": "stopped"}],
    }), encoding="utf8")

    report = evaluate(LINK, IDENTITY, PROFILE, tmp_path / "run", reference=reference)
    assert report["processing"]["status"] == "partial"
    assert report["measured_scope_s"] == (0, 0.3)
    assert report["excluded_reference_readings"] == 1
    assert report["timeline"]["scoreboard_visible"]["confusion_s"] == {"true": {"unknown": 0.3}}
    assert report["readings"]["game_clock"]["expected"] == report["readings"]["game_clock"]["correct"] == 1
    assert report["pending"] == ["full_processing", "unprocessed_reference_scope"]
    assert not report["evaluated_full_source"]


def test_youtube_webm_timestamp_rounding_preserves_sampling_cadence(tmp_path, monkeypatch):
    _remote(monkeypatch, list(range(90)), duration=3, rate=30)
    profile = Profile("test-v1", GEOMETRY, PROFILE.scoreboard, PROFILE.game_clock)

    result = process(LINK, IDENTITY, profile, tmp_path)

    assert (result.status, result.end_s) == ("complete", 3)
    assert [float(row["video_time_s"]) for row in _rows(tmp_path, "ocr_frames.csv")] == [
        0, 0.5, 1, 1.5, 2, 2.5,
    ]
    assert [row["game_clock_state"] for row in _rows(tmp_path, "intervalos_revision.csv")] == [
        "unknown", "stopped",
    ]


def test_youtube_reports_failed_access_without_retaining_signed_url(tmp_path, monkeypatch):
    _remote(monkeypatch, [0, 1, 2], duration=0.3)

    def deny(request, *, timeout):
        raise HTTPError(SIGNED, 403, "Forbidden", Message(), None)

    monkeypatch.setattr("urllib.request.urlopen", deny)
    result = process(LINK, IDENTITY, PROFILE, tmp_path)

    assert (result.status, result.start_s, result.end_s, result.resolution) == ("failed", None, None, None)
    assert result.reason == "YouTube transport or decoder failed (HTTP 403)"
    assert _rows(tmp_path, "ocr_frames.csv") == _rows(tmp_path, "intervalos_revision.csv") == []


def test_youtube_retains_the_last_decoded_frame_after_a_transport_error(tmp_path, monkeypatch):
    response = _remote(monkeypatch, [0, 1, 2], duration=5)
    stream = SimpleNamespace(width=64, height=64, average_rate=10, codec_context=SimpleNamespace())
    frame = av.VideoFrame.from_image(Image.new("RGB", GEOMETRY))
    frame.pts = 0
    frame.time_base = Fraction(1, 10)
    frame.duration = 1

    def interrupted_decode(_stream):
        yield frame
        raise TimeoutError("network interrupted")

    container = SimpleNamespace(streams=SimpleNamespace(video=[stream]), decode=interrupted_decode)
    monkeypatch.setattr(av, "open", lambda *a, **kw: nullcontext(container))

    result = process(LINK, IDENTITY, PROFILE, tmp_path)

    assert (result.status, result.start_s, result.end_s) == ("partial", 0, 0.1)
    assert "TimeoutError" in (result.reason or "")
    assert len(_rows(tmp_path, "ocr_frames.csv")) == 1
    assert response.closed


def test_youtube_preview_clips_to_requested_media_time(tmp_path, monkeypatch):
    response = _remote(monkeypatch, list(range(10)), duration=1)

    result = process(LINK, IDENTITY, PROFILE, tmp_path, preview_s=0.25)

    assert (result.status, result.start_s, result.end_s) == ("partial", 0, 0.25)
    assert result.reason == "Configured preview limit reached"
    assert float(_rows(tmp_path, "intervalos_revision.csv")[-1]["end_s"]) == 0.25
    assert response.closed


def test_youtube_streaming_memory_is_independent_of_duration(tmp_path, monkeypatch):
    def run(count: int) -> int:
        response = _remote(monkeypatch, list(range(count)), duration=count / 10)
        profile = Profile("test-v1", GEOMETRY, PROFILE.scoreboard, PROFILE.game_clock, fps=1)
        # Leave fixture construction out of the measurement. Real PyAV reads
        # the body through the same non-seekable interface as a network source.
        tracemalloc.start()
        try:
            result = process(LINK, IDENTITY, profile, tmp_path / str(count))
            _, peak = tracemalloc.get_traced_memory()
        finally:
            tracemalloc.stop()
        assert (result.status, result.end_s) == ("complete", count / 10)
        assert 0 < response.max_read <= 64 * 1024
        assert response.closed
        return peak

    short_peak = run(200)
    long_peak = run(4000)
    assert long_peak <= short_peak + 512 * 1024
