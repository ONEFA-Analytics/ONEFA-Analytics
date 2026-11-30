"""Compare a scoreboard OCR run with a time-aligned pilot review."""

import csv
import json
import sys
from collections.abc import Iterable, Iterator
from dataclasses import asdict, dataclass
from pathlib import Path
from threading import Lock

from . import _SOURCE_DISCONTINUITY, Frame, Profile, SourceIdentity, process
from ._evaluation_timeline import compare_timeline
from .youtube import normalize_youtube_url

_CLOCK_LIMITS = {"game_clock": 5999, "play_clock": 40}
_CSV_LOCK = Lock()


@dataclass(frozen=True)
class _Interval:
    start_s: float
    end_s: float
    game_clock_state: str
    scoreboard_visible: str
    reason: str = ""


@dataclass(frozen=True)
class _Reading:
    time_s: float
    seconds: dict[str, int | None]


@dataclass(frozen=True)
class _Reference:
    evidence: str
    provenance: str
    start_s: float
    end_s: float
    readings: list[_Reading]
    intervals: list[_Interval]


def _number(value: object, field: str) -> float:
    if (isinstance(value, bool) or not isinstance(value, (int, float))
            or not 0 <= value <= sys.float_info.max):
        raise ValueError(f"{field} must be a finite non-negative number")
    return float(value)


def _load_reference(path: Path, identity: SourceIdentity, profile: Profile) -> _Reference:
    data = json.loads(path.read_text(encoding="utf8"))
    if not isinstance(data, dict) or type(data.get("schema_version")) is not int or data["schema_version"] != 1:
        raise ValueError("Expected reference JSON with schema_version 1")
    if not identity.video_id.strip() or not identity.source_url.strip() or data.get("source") != asdict(identity):
        raise ValueError("Reference source does not match the video identity")
    if data.get("profile_id") != profile.profile_id:
        raise ValueError("Reference profile does not match the run profile")
    if data.get("timebase") != "source_seconds":
        raise ValueError("Reference must use source_seconds from the start of the video")
    evidence, provenance = data.get("evidence"), data.get("provenance")
    if evidence not in ("synthetic", "manual_partial", "manual_complete"):
        raise ValueError("Reference evidence must be synthetic, manual_partial, or manual_complete")
    if not isinstance(provenance, str) or not provenance.strip():
        raise ValueError("Reference provenance must describe the review")
    start = _number(data.get("start_s"), "start_s")
    end = _number(data.get("end_s"), "end_s")
    if end <= start or (evidence == "manual_complete" and start != 0):
        raise ValueError("Reference needs a positive scope, starting at zero for a complete review")

    intervals: list[_Interval] = []
    boundary = start
    if not isinstance(data.get("intervals"), list):
        raise ValueError("Reference intervals must be an array")
    for row in data["intervals"]:
        if not isinstance(row, dict) or "scoreboard_visible" not in row:
            raise ValueError("Every reference interval needs scoreboard_visible")
        visible = row["scoreboard_visible"]
        state = row.get("game_clock_state")
        if (visible is not None and type(visible) is not bool
                or state not in ("running", "stopped", "unknown")
                or (visible is False and state != "unknown")):
            raise ValueError("Invalid reference scoreboard visibility or game clock state")
        left = _number(row.get("start_s"), "interval start_s")
        right = _number(row.get("end_s"), "interval end_s")
        if left != boundary or not left < right <= end:
            raise ValueError("Reference intervals must partition the declared scope without gaps or overlaps")
        intervals.append(_Interval(left, right, state, "unknown" if visible is None else str(visible).lower()))
        boundary = right
    if boundary != end:
        raise ValueError("Reference intervals must partition the declared scope without gaps or overlaps")

    readings: list[_Reading] = []
    previous = -1.0
    if not isinstance(data.get("readings"), list):
        raise ValueError("Reference readings must be an array")
    for row in data["readings"]:
        if not isinstance(row, dict) or any(f"{clock}_s" not in row for clock in _CLOCK_LIMITS):
            raise ValueError("Every reference reading needs both clock fields (use null when unavailable)")
        time_s = _number(row.get("video_time_s"), "reading video_time_s")
        if not start <= time_s < end or time_s <= previous:
            raise ValueError("Reference readings must have increasing unique timestamps inside the scope")
        seconds: dict[str, int | None] = {}
        for clock, limit in _CLOCK_LIMITS.items():
            value = row[f"{clock}_s"]
            if value is not None and (type(value) is not int or not 0 <= value <= limit):
                raise ValueError(f"{clock}_s must be an integer between 0 and {limit}, or null")
            seconds[clock] = value
        readings.append(_Reading(time_s, seconds))
        previous = time_s
    return _Reference(evidence, provenance, start, end, readings, intervals)


def _rows(path: Path, identity: SourceIdentity, profile: Profile) -> Iterator[dict[str, str]]:
    expected = dict(asdict(identity), profile_id=profile.profile_id)
    file_size = path.stat().st_size
    with path.open(newline="", encoding="utf8") as stream:
        reader = csv.DictReader(stream)
        while True:
            # A single generated interval may contain a long auxiliary event list.
            with _CSV_LOCK:
                limit = csv.field_size_limit()
                csv.field_size_limit(max(limit, file_size))
                try:
                    row = next(reader, None)
                finally:
                    csv.field_size_limit(limit)
            if row is None:
                break
            if any(row.get(key) != value for key, value in expected.items()):
                raise ValueError(f"Unexpected source or profile in {path.name}")
            yield row


def _score_readings(
    samples: list[_Reading], references: list[_Reading],
) -> dict[str, dict[str, int | float | None]]:
    by_time = {sample.time_s: sample.seconds for sample in samples}
    totals = {}
    for clock in _CLOCK_LIMITS:
        expected = correct = missing = incorrect = 0
        for ref in references:
            truth = ref.seconds[clock]
            if truth is None:
                continue
            expected += 1
            sample = by_time.get(ref.time_s)
            estimate = sample[clock] if sample is not None else None
            if estimate is None:
                missing += 1
            elif estimate == truth:
                correct += 1
            else:
                incorrect += 1
        valid = sum(sample.seconds[clock] is not None for sample in samples)
        totals[clock] = dict(
            expected=expected, correct=correct, incorrect=incorrect, missing=missing,
            accuracy=correct / expected if expected else None,
            valid_samples=valid, samples=len(samples),
            valid_coverage=valid / len(samples) if samples else None,
        )
    return totals


def _observed_intervals(
    path: Path, identity: SourceIdentity, profile: Profile, scope: tuple[float, float],
) -> list[_Interval]:
    start, end = scope
    intervals = []
    boundary = start
    for row in _rows(path, identity, profile):
        left = max(float(row["start_s"]), start)
        right = min(float(row["end_s"]), end)
        if left >= right:
            continue
        if left != boundary:
            raise ValueError("Generated intervals do not partition the measured scope")
        intervals.append(_Interval(left, right, row["game_clock_state"],
                                   row["scoreboard_visible"] or "unknown", row["reason"]))
        boundary = right
    if boundary != end:
        raise ValueError("Generated intervals do not partition the measured scope")
    return intervals


def _timeline(
    manual: _Reference, observed: list[_Interval], scope: tuple[float, float], tolerance: float,
) -> dict[str, object]:
    start, end = scope
    return {
        field: compare_timeline(
            [(max(row.start_s, start), min(row.end_s, end), getattr(row, field))
             for row in manual.intervals if row.start_s < end and row.end_s > start],
            [(row.start_s, row.end_s, getattr(row, field)) for row in observed],
            tolerance,
        )
        for field in ("game_clock_state", "scoreboard_visible")
    }


def evaluate(
    source: Iterable[Frame] | str,
    identity: SourceIdentity,
    profile: Profile,
    destination: Path,
    *,
    reference: Path | None = None,
    preview_s: float | None = None,
    transition_tolerance_s: float = 1,
) -> dict[str, object]:
    """Process one layout and return a JSON-serializable pilot evaluation."""
    transition_tolerance = _number(transition_tolerance_s, "transition_tolerance_s")
    if isinstance(source, str):
        video_id, url = normalize_youtube_url(source)
        identity = SourceIdentity(identity.match_id, video_id, url, identity.broadcast)
    manual = _load_reference(reference, identity, profile) if reference is not None else None
    result = process(source, identity, profile, destination, preview_s=preview_s)
    frames_path = destination / "ocr_frames.csv"
    intervals_path = destination / "intervalos_revision.csv"
    start, end = result.start_s, result.end_s

    if manual is not None and start is not None and end is not None:
        start, end = max(start, manual.start_s), min(end, manual.end_s)
    scope = (start, end) if start is not None and end is not None and start < end else None
    if manual is not None and result.start_s is not None and scope is None:
        raise ValueError("Reference and processed media scopes do not overlap")

    samples = []
    observed = []
    if scope is not None:
        observed = _observed_intervals(intervals_path, identity, profile, scope)
        for row in _rows(frames_path, identity, profile):
            timestamp = float(row["video_time_s"])
            if scope[0] <= timestamp < scope[1]:
                samples.append(_Reading(timestamp, {
                    clock: int(row[f"{clock}_s"]) if row[f"{clock}_valid"] == "true" else None
                    for clock in _CLOCK_LIMITS
                }))
    references = ([reading for reading in manual.readings if scope[0] <= reading.time_s < scope[1]]
                  if manual is not None and scope is not None else [])
    readings = _score_readings(samples, references)
    discontinuities = sum(row.end_s - row.start_s for row in observed if row.reason == _SOURCE_DISCONTINUITY)

    pending = []
    if manual is None or manual.evidence != "manual_complete":
        pending.append("human_review")
    if result.status != "complete" or preview_s is not None:
        pending.append("full_processing")
    if manual is not None and scope != (manual.start_s, manual.end_s):
        pending.append("unprocessed_reference_scope")
    if (manual is not None and manual.evidence == "manual_complete" and result.start_s is not None
            and scope != (result.start_s, result.end_s)):
        pending.append("unreviewed_processed_scope")
    if discontinuities:
        pending.append("source_discontinuities")
    full_source = not pending
    if manual is not None:
        for clock in ("game_clock", "play_clock"):
            if not readings[clock]["expected"] and (clock == "game_clock" or profile.play_clock is not None):
                pending.append(f"{clock}_reference_readings")

    return {
        "schema_version": 1,
        "source": asdict(identity),
        "profile": asdict(profile),
        "processing": {**asdict(result), "preview_s": preview_s},
        "files": {"frames": str(frames_path), "intervals": str(intervals_path),
                  "reference": str(reference) if reference is not None else None},
        "evidence": manual.evidence if manual is not None else "none",
        "provenance": manual.provenance if manual is not None else None,
        "reference_scope_s": (manual.start_s, manual.end_s) if manual is not None else None,
        "measured_scope_s": scope,
        "evaluated_full_source": full_source,
        "excluded_reference_readings": len(manual.readings) - len(references) if manual is not None else 0,
        "tolerances_s": {"sample": 0, "transition": transition_tolerance},
        "readings": readings,
        "coverage_s": {
            "measured": scope[1] - scope[0] if scope is not None else 0,
            "unknown_game_clock_state": sum(row.end_s - row.start_s for row in observed
                                            if row.game_clock_state == "unknown"),
            "unknown_scoreboard_visibility": sum(row.end_s - row.start_s for row in observed
                                                 if row.scoreboard_visible == "unknown"),
            "source_discontinuities": discontinuities,
        },
        "timeline": _timeline(manual, observed, scope, transition_tolerance)
        if manual is not None and scope is not None else None,
        "pending": pending,
    }
