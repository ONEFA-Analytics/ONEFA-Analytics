"""Validate game-clock samples and infer their temporal state."""

import math
import re
from dataclasses import dataclass


@dataclass(frozen=True)
class Sample:
    time_s: float
    raw: str
    visible: bool | None


@dataclass(frozen=True)
class Reading:
    seconds: int | None
    state: str
    reason: str


def _seconds(sample: Sample) -> int | None:
    if sample.visible is False:
        return None
    match = re.fullmatch(r"([0-9]{1,2}):([0-5][0-9])", sample.raw)
    return int(match[1]) * 60 + int(match[2]) if match else None


@dataclass(frozen=True)
class _Observation:
    sample: Sample
    seconds: int | None

    def follows(self, earlier: "_Observation") -> bool:
        if self.seconds is None or earlier.seconds is None:
            return False
        # Round down one float step before subtracting media timestamps.
        elapsed = math.nextafter(self.sample.time_s, earlier.sample.time_s) - earlier.sample.time_s
        return 0 <= earlier.seconds - self.seconds <= max(1, math.ceil(elapsed))


def _isolated_outlier(
    before: _Observation, sample: _Observation, after: _Observation | None, *, plausible: bool,
) -> bool:
    if (after is None or not before.sample.visible is sample.sample.visible is after.sample.visible
            or not after.follows(before) or after.follows(sample)):
        return False
    # If the middle observation was plausible on arrival, reject it only when
    # it dipped below the surrounding countdown and immediately jumped back.
    return not plausible or (sample.seconds is not None and after.seconds is not None
                             and sample.seconds < after.seconds)


class Clock:
    def __init__(self, stop_after_s: float):
        self._stop_after_s = stop_after_s
        self._previous: _Observation | None = None
        self._earlier: _Observation | None = None
        self._unchanged_since = 0.0
        self._equal_samples = 0
        self._state = "unknown"

    def _break(self, reason: str) -> Reading:
        self._earlier = self._previous = None
        self._state = "unknown"
        return Reading(None, "unknown", reason)

    def _reading(self, seconds: int | None) -> Reading:
        reason = "insufficient clock evidence" if self._state == "unknown" else ""
        return Reading(seconds, self._state, reason)

    def evaluate(self, sample: Sample, following: Sample | None, later: Sample | None) -> Reading:
        if sample.visible is False:
            return self._break("scoreboard absent")
        seconds = _seconds(sample)
        current = _Observation(sample, seconds)
        previous = self._previous
        if previous is None:
            if seconds is None:
                return self._break("unreadable clock")
            self._previous = current
            self._unchanged_since, self._equal_samples = sample.time_s, 1
            return self._reading(seconds)

        next_reading = _Observation(following, _seconds(following)) if following is not None else None
        plausible = current.follows(previous) and (self._earlier is None or current.follows(self._earlier))
        if _isolated_outlier(previous, current, next_reading, plausible=plausible):
            if seconds is None and self._state == "unknown":
                return Reading(None, "unknown", "unreadable clock")
            return self._reading(None)

        if seconds is None:
            return self._break("unreadable clock")
        if not plausible:
            return self._break("clock discontinuity")
        if seconds == previous.seconds:
            self._equal_samples += 1
            if self._equal_samples >= 3 and sample.time_s - self._unchanged_since >= self._stop_after_s:
                self._state = "stopped"
        else:
            if next_reading is not None and later is not None:
                later_reading = _Observation(later, _seconds(later))
                if _isolated_outlier(current, next_reading, later_reading,
                                     plausible=next_reading.follows(current) and next_reading.follows(previous)):
                    next_reading = later_reading
            corroborated = next_reading is not None and next_reading.follows(current) and next_reading.follows(previous)
            self._state = "running" if corroborated or self._state == "running" else "unknown"
            self._unchanged_since, self._equal_samples = sample.time_s, 1
        self._earlier, self._previous = previous, current
        return self._reading(seconds)
