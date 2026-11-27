import csv
import io
import tracemalloc
from contextlib import nullcontext
from email.message import Message
from fractions import Fraction
from pathlib import Path
from subprocess import CompletedProcess
from types import SimpleNamespace
from urllib.error import HTTPError

import av
from PIL import Image
from yt_dlp import YoutubeDL

from scoreboard_ocr import Profile, SourceIdentity, process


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


def _remote(monkeypatch, ticks: list[int], *, duration: float, rate: int = 10) -> _Response:
    def resolve(self, url, *, download):
        assert url == CANONICAL
        assert download is False
        return {
            "id": "mBAEOHhuNo8",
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
