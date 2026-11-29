"""Read a fixed scoreboard from a sequence of timed Pillow images."""

import csv
import io
import math
import subprocess
from collections import deque
from collections.abc import Generator, Iterable, Iterator, Sequence
from contextlib import closing, contextmanager
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import TextIO

from PIL import Image

from .clock import Clock, Sample
from .profiles import Box as Box, Profile as Profile
from .selection import select_profile as select_profile

COMMON = "match_id video_id source_url broadcast profile_id".split()
FRAMES = COMMON + ("video_time_s scoreboard_visible game_clock_raw game_clock_s game_clock_valid "
                   "game_clock_state play_clock_raw play_clock_s play_clock_valid play_clock_state "
                   "down distance ocr_confidence").split()
INTERVALS = COMMON + ("start_s end_s scoreboard_visible game_clock_start game_clock_end game_clock_state "
                      "play_clock_start play_clock_end play_clock_state play_clock_reset_count down_start "
                      "down_end distance_start distance_end classification reason notes").split()


@dataclass(frozen=True)
class SourceIdentity:
    match_id: str
    video_id: str
    source_url: str
    broadcast: str


@dataclass(frozen=True)
class Frame:
    start_s: float
    end_s: float
    image: Image.Image
    scoreboard_visible: bool | None = None


@dataclass(frozen=True)
class Result:
    status: str
    start_s: float | None
    end_s: float | None
    resolution: tuple[int, int] | None = None
    reason: str | None = None


class _SourceError(Exception):
    """A source could not supply the full requested media."""


def preview_frame(
    url: str, *, at_s: float, geometry: tuple[int, int] | None = None,
) -> Frame:
    """Return the in-memory YouTube frame covering a source timestamp."""
    from .youtube import YouTubeSource

    if not math.isfinite(at_s) or at_s < 0:
        raise ValueError("at_s must be finite and non-negative")
    source = YouTubeSource(url, geometry, None, start_s=at_s)
    try:
        with closing(source.frames()) as frames:
            for frame in frames:
                if frame.start_s <= at_s < frame.end_s:
                    return frame
                if frame.start_s > at_s:
                    break
    except _SourceError as exc:
        raise ValueError(str(exc)) from None
    raise ValueError(f"No video frame covers {at_s:g} seconds")


def _read(image: Image.Image) -> str:
    buffer = io.BytesIO()
    image.save(buffer, format="PNG")
    result = subprocess.run(["tesseract", "stdin", "stdout", "-l", "eng", "--psm", "7",
                             "-c", "tessedit_char_whitelist=0123456789:"],
                            input=buffer.getvalue(), capture_output=True, check=True)
    return result.stdout.decode().strip()


@contextmanager
def _output(path: Path) -> Iterator[TextIO]:
    stream = path.open("x", newline="", encoding="utf8")
    try:
        with stream:
            yield stream
    except BaseException:
        path.unlink()
        raise


def process(
    source: Iterable[Frame] | str,
    identity: SourceIdentity,
    profile: Profile,
    destination: Path,
    *,
    preview_s: float | None = None,
    profile_changes: Sequence[tuple[float, Profile]] = (),
) -> Result:
    """Process in-memory frames or a YouTube URL and write both CSVs."""
    changes = tuple(profile_changes)
    profiles_by_id = {profile.profile_id: profile}
    previous_time = -1.0
    for boundary, selected in changes:
        if not math.isfinite(boundary) or boundary < 0 or boundary <= previous_time:
            raise ValueError("Profile changes require increasing, non-negative finite media timestamps")
        if selected.geometry != profile.geometry:
            raise ValueError("All profiles in one run must use the same geometry")
        if profiles_by_id.setdefault(selected.profile_id, selected) != selected:
            raise ValueError("One profile ID cannot identify different configurations in the same run")
        previous_time = boundary

    remote = None
    if isinstance(source, str):
        from .youtube import YouTubeSource

        remote = YouTubeSource(source, profile.geometry, preview_s)
        identity = SourceIdentity(identity.match_id, remote.video_id, remote.url, identity.broadcast)
        source = remote
    elif preview_s is not None:
        raise ValueError("preview_s requires a YouTube URL")

    destination.mkdir(parents=True, exist_ok=True)
    common = dict(asdict(identity), profile_id=profile.profile_id)
    start = end = None
    next_sample = 0.0
    sampling_start = 0.0
    change_index = 0
    clock = Clock(profile.stop_after_s)
    pending: deque[Sample] = deque()
    interval: dict[str, str | float] | None = None
    failure = None

    def acquired() -> Generator[Frame, None, None]:
        nonlocal failure
        try:
            yield from source
        except _SourceError as exc:
            failure = str(exc)

    with (_output(destination / "ocr_frames.csv") as frames,
          _output(destination / "intervalos_revision.csv") as intervals,
          closing(acquired()) as source_frames):
        observations = csv.DictWriter(frames, FRAMES)
        segments = csv.DictWriter(intervals, INTERVALS)
        observations.writeheader()
        segments.writeheader()

        def close_interval(boundary: float) -> None:
            nonlocal interval
            if interval is not None:
                segments.writerow(dict(interval, end_s=boundary))
                interval = None

        def mark(
            t: float, visible: str, state: str, reason: str, reading: str | None = None
        ) -> None:
            nonlocal interval
            if interval is None or (interval["game_clock_state"], interval["scoreboard_visible"],
                                    interval["reason"]) != (state, visible, reason):
                close_interval(t)
                interval = dict(
                    common, start_s=t, scoreboard_visible=visible, game_clock_state=state,
                    classification="insufficient_info" if state == "unknown" else "clock_interval",
                    reason=reason,
                )
            if reading is not None:
                interval.setdefault("game_clock_start", reading)
                interval["game_clock_end"] = reading

        def emit_sample() -> None:
            sample = pending.popleft()
            following = pending[0] if pending else None
            later = pending[1] if len(pending) > 1 else None
            reading = clock.evaluate(sample, following, later)
            visible = {True: "true", False: "false", None: ""}[sample.visible]
            valid = reading.seconds is not None
            observations.writerow(dict(common, video_time_s=sample.time_s, scoreboard_visible=visible,
                                       game_clock_raw=sample.raw, game_clock_s=reading.seconds,
                                       game_clock_valid=str(valid).lower(), game_clock_state=reading.state))
            mark(sample.time_s, visible, reading.state, reading.reason, sample.raw if valid else None)

        def flush_pending() -> None:
            while pending:
                emit_sample()

        def write_unknown(begin: float, finish: float, reason: str) -> None:
            segments.writerow(dict(
                common, start_s=begin, end_s=finish, game_clock_state="unknown",
                classification="insufficient_info", reason=reason,
            ))

        def write_unobserved(begin: float, finish: float, covered_until: float) -> None:
            if begin < min(finish, covered_until):
                write_unknown(begin, min(finish, covered_until), "profile change awaiting a frame")
            if max(begin, covered_until) < finish:
                write_unknown(max(begin, covered_until), finish, "source discontinuity")

        def advance_profiles(
            scope_start: float, covered_until: float, until: float, *, frame_follows: bool,
        ) -> None:
            nonlocal change_index, profile, clock, sampling_start, next_sample
            unobserved_start = None
            while change_index < len(changes):
                boundary, selected = changes[change_index]
                if boundary > until or (boundary == until and not frame_follows):
                    break
                boundary = max(boundary, scope_start)
                if unobserved_start is None:
                    flush_pending()
                    unobserved_start = min(boundary, covered_until)
                    close_interval(unobserved_start)
                write_unobserved(unobserved_start, boundary, covered_until)
                unobserved_start = boundary
                profile = selected
                common["profile_id"] = profile.profile_id
                clock = Clock(profile.stop_after_s)
                sampling_start = next_sample = boundary
                change_index += 1
            if covered_until < until:
                if unobserved_start is None:
                    flush_pending()
                    unobserved_start = covered_until
                    close_interval(covered_until)
                    clock = Clock(profile.stop_after_s)
                next_sample = until
            if unobserved_start is not None:
                write_unobserved(unobserved_start, until, covered_until)

        for frame in source_frames:
            t = frame.start_s
            if (not math.isfinite(t) or not math.isfinite(frame.end_s) or
                    not 0 <= t < frame.end_s or (end is not None and t < end)):
                raise ValueError("Expected non-overlapping finite media timestamps")
            if frame.image.size != profile.geometry:
                raise ValueError("Frame does not match profile geometry")
            if start is None:
                start = 0.0 if remote is not None else t
                end = start
                sampling_start = start
            assert end is not None
            advance_profiles(start, end, t, frame_follows=True)
            end = frame.end_s
            # A sampling tick can round one float step above the media timestamp.
            inclusive_time = math.nextafter(t, math.inf)
            if inclusive_time >= next_sample:
                next_tick = math.floor((t - sampling_start) * profile.fps) + 1
                next_sample = sampling_start + next_tick / profile.fps
                if next_sample <= inclusive_time:
                    next_sample = sampling_start + (next_tick + 1) / profile.fps
            elif not pending or pending[-1].visible is frame.scoreboard_visible:
                continue
            raw = "" if frame.scoreboard_visible is False else _read(frame.image.crop(profile.game_clock))
            pending.append(Sample(t, raw, frame.scoreboard_visible))
            if len(pending) == 3:
                emit_sample()
        if start is not None and end is not None:
            flush_pending()
            advance_profiles(start, end, end, frame_follows=False)
            close_interval(end)
    resolution = remote.resolution if remote is not None else profile.geometry if start is not None else None
    if failure is not None:
        return Result("partial" if start is not None else "failed", start, end, resolution, failure)
    return Result("complete" if start is not None else "empty", start, end, resolution)
