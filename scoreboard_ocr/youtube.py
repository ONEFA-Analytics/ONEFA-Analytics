"""Resolve and decode a finished YouTube video through a sequential HTTP stream."""

from __future__ import annotations

import math
import re
import shutil
from collections.abc import Generator, Iterator
from fractions import Fraction
from http.client import HTTPException
from typing import TYPE_CHECKING, Any, BinaryIO
from urllib import request
from urllib.parse import parse_qs, urlsplit

from . import Frame, _SourceError

if TYPE_CHECKING:
    from av.container import InputContainer


_READ_BYTES = 64 * 1024
_TIMEOUT_S = 10
_ZERO = Fraction(0)


def normalize_youtube_url(url: str) -> tuple[str, str]:
    """Return the video ID and canonical URL without playback parameters."""
    parsed = urlsplit(url.strip())
    host = parsed.hostname
    if parsed.scheme not in {"http", "https"} or parsed.username or parsed.password:
        raise ValueError("Expected a YouTube video URL")
    if host == "youtu.be":
        candidate = parsed.path.removeprefix("/")
    elif host in {"youtube.com", "www.youtube.com", "m.youtube.com"}:
        if parsed.path == "/watch":
            values = parse_qs(parsed.query).get("v", [])
            candidate = values[0] if len(values) == 1 else ""
        else:
            route, _, candidate = parsed.path.removeprefix("/").partition("/")
            if route not in {"live", "shorts", "embed"}:
                candidate = ""
    else:
        candidate = ""
    if re.fullmatch(r"[A-Za-z0-9_-]{11}", candidate) is None:
        raise ValueError("Expected a YouTube video URL with a valid video ID")
    return candidate, f"https://www.youtube.com/watch?v={candidate}"


class _SequentialReader:
    """Give FFmpeg bounded reads and no seeking or file-system path."""

    def __init__(self, response: BinaryIO):
        self.response = response
        self.bytes_read = 0

    def read(self, size: int) -> bytes:
        if size < 0:
            raise ValueError("Unbounded video reads are disabled")
        chunk = self.response.read(min(size, _READ_BYTES))
        self.bytes_read += len(chunk)
        return chunk

    def readable(self) -> bool:
        return True

    def seekable(self) -> bool:
        return False


class YouTubeSource:
    def __init__(
        self, url: str, geometry: tuple[int, int] | None, preview_s: float | None, *, start_s: float = 0,
    ):
        self.video_id, self.url = normalize_youtube_url(url)
        self.geometry = geometry
        self.preview_s = preview_s
        self.start_s = Fraction(str(start_s))
        self.resolution: tuple[int, int] | None = None
        if preview_s is not None and (not math.isfinite(preview_s) or preview_s <= 0):
            raise ValueError("preview_s must be finite and positive")

    def __iter__(self) -> Iterator[Frame]:
        return self.frames()

    def frames(self) -> Generator[Frame, None, None]:
        try:
            import av
            from yt_dlp import YoutubeDL
            from yt_dlp.utils import DownloadError
        except ImportError:
            raise _SourceError("YouTube input requires PyAV and yt-dlp") from None

        selector = "bestvideo[ext=webm][protocol=https]"
        stream_description = "direct HTTPS WebM video"
        if self.geometry is not None:
            width, height = self.geometry
            selector += f"[width={width}][height={height}]"
            stream_description = f"direct {width}x{height} WebM video"
        # The third-party stubs currently omit False for the cache-disable option.
        options: Any = {
            "format": selector,
            "cachedir": False,
            "quiet": True,
            "no_warnings": True,
            "noplaylist": True,
            "socket_timeout": _TIMEOUT_S,
            "extractor_retries": 0,
            "js_runtimes": {"node": {}} if shutil.which("node") else {"deno": {}},
        }
        try:
            with YoutubeDL(options) as downloader:
                info = downloader.extract_info(self.url, download=False)
        except DownloadError:
            raise _SourceError(
                f"YouTube extraction failed or supplied no {stream_description}"
            ) from None
        if info.get("id") != self.video_id or info.get("live_status") not in {"was_live", "not_live"}:
            raise _SourceError("YouTube did not identify a finished video")
        duration = info.get("duration")
        if not isinstance(duration, (int, float)) or not math.isfinite(duration) or duration <= 0:
            raise _SourceError("YouTube supplied no finite video duration")
        url = info.get("url")
        if not isinstance(url, str) or urlsplit(url).scheme != "https" or info.get("ext") != "webm":
            raise _SourceError("YouTube supplied no direct HTTPS WebM video")
        original_headers = info.get("http_headers")
        headers = {
            key: value for key, value in original_headers.items()
            if key.lower() in {"user-agent", "referer", "origin", "accept", "accept-language"}
        } if isinstance(original_headers, dict) else {}
        headers["Accept-Encoding"] = "identity"
        try:
            with request.urlopen(request.Request(url, headers=headers), timeout=_TIMEOUT_S) as response:
                reader = _SequentialReader(response)
                length = response.headers.get("Content-Length", "")
                content_range = response.headers.get("Content-Range", "")
                if content_range and re.fullmatch(r"bytes 0-\d+/\d+", content_range) is None:
                    raise _SourceError("HTTP response does not start at the beginning of the video")
                with av.open(
                    reader, mode="r", format="matroska", buffer_size=_READ_BYTES,
                    options={"fflags": "+ignidx", "probesize": "262144", "analyzeduration": "1000000"},
                ) as container:
                    end = yield from self._decode(container)
                    media_duration = Fraction(container.duration, av.time_base) if container.duration else None
                if content_range and reader.bytes_read < int(content_range.rsplit("/", 1)[1]):
                    raise _SourceError("HTTP response supplied only part of the video")
                expected_size = info.get("filesize")
                if (length.isdecimal() and reader.bytes_read < int(length)
                        or isinstance(expected_size, int) and reader.bytes_read < expected_size):
                    raise _SourceError("HTTP response ended before its declared length")
                timestamp_tick = Fraction(1, 1000)
                # yt-dlp may expose the video duration rounded to whole seconds.
                duration_tolerance = 1 if isinstance(duration, int) else timestamp_tick
                if (media_duration is not None and end + timestamp_tick < media_duration
                        or end + duration_tolerance < duration):
                    raise _SourceError("Decoded video ended before the declared source duration")
                if not length.isdecimal() and not isinstance(expected_size, int) and media_duration is None:
                    raise _SourceError("No independent evidence confirms the end of the HTTP video stream")
        except (OSError, HTTPException, av.error.FFmpegError) as exc:
            # Exception strings from transport libraries can contain signed URLs.
            code = getattr(exc, "code", None)
            detail = f"HTTP {code}" if isinstance(code, int) else type(exc).__name__
            raise _SourceError(f"YouTube transport or decoder failed ({detail})") from None

    def _decode(self, container: InputContainer) -> Generator[Frame, None, Fraction]:
        from av.error import FFmpegError

        if len(container.streams.video) != 1:
            raise _SourceError("Expected exactly one WebM video stream")
        stream = container.streams.video[0]
        self.resolution = (stream.width, stream.height)
        if self.geometry is not None and self.resolution != self.geometry:
            raise _SourceError("Decoded video resolution does not match the scoreboard profile")
        stream.codec_context.thread_count = 1
        nominal = 1 / stream.average_rate if stream.average_rate else None
        pending = None
        decode_failure = None
        limit = Fraction(str(self.preview_s)) if self.preview_s is not None else None
        frames = iter(container.decode(stream))
        while True:
            try:
                decoded = next(frames)
                tick = decoded.time_base
                if decoded.pts is None or tick is None or tick <= 0 or decoded.is_corrupt:
                    raise _SourceError("Decoder returned a corrupt or untimed frame")
                timestamp = decoded.pts * tick
                if pending is not None and timestamp <= pending[0]:
                    raise _SourceError("Decoder returned non-increasing video timestamps")
                if (decoded.width, decoded.height) != self.resolution:
                    raise _SourceError("Video resolution changed during decoding")
                span = decoded.duration * tick if decoded.duration else nominal
                if span is None or span <= 0:
                    raise _SourceError("Decoder supplied no positive frame duration")
            except StopIteration:
                break
            except (OSError, HTTPException, FFmpegError, _SourceError) as exc:
                decode_failure = exc
                break

            if pending is not None:
                start, end, image, previous_tick = pending
                # Starts and durations are rounded separately to WebM timecode
                # ticks. A one-tick deficit can still describe contiguous frames.
                boundary = timestamp if timestamp - end <= previous_tick else end
                if limit is not None:
                    boundary = min(boundary, limit)
                start = max(_ZERO, start)
                if boundary > max(start, self.start_s):
                    yield Frame(float(start), float(boundary), image.to_image())
                if limit is not None and timestamp >= limit:
                    if boundary < limit:
                        # The next decoded frame confirms a gap through the preview boundary.
                        raise _SourceError("Configured preview limit reached inside a source discontinuity")
                    raise _SourceError("Configured preview limit reached")
            pending = (timestamp, timestamp + span, decoded, tick)

        if pending is None or pending[1] <= 0:
            if decode_failure is not None:
                raise decode_failure
            raise _SourceError("Decoder produced no frames")
        start, end, image, _ = pending
        boundary = min(end, limit) if limit is not None else end
        if boundary > max(_ZERO, start, self.start_s):
            yield Frame(float(max(_ZERO, start)), float(boundary), image.to_image())
        if decode_failure is not None:
            raise decode_failure
        if boundary < end:
            raise _SourceError("Configured preview limit reached")
        return end
