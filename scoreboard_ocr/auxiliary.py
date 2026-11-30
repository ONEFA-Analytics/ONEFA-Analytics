"""Validate auxiliary scoreboard readings and identify review events."""

import math
import re
from dataclasses import dataclass

Value = int | str
Event = dict[str, str | int | float]
_DOWN_SUFFIXES = ("st", "nd", "rd", "th")


@dataclass(frozen=True)
class RawSignals:
    play_clock: str | None
    down: str | None
    distance: str | None


@dataclass(frozen=True)
class Signals:
    play_clock_s: int | None
    play_clock_state: str
    down: int | None
    distance: Value | None
    events: tuple[Event, ...]


def _play_seconds(raw: str | None) -> int | None:
    match = re.fullmatch(r"(?:(?:00?)?:)?([0-9]{1,2})", raw or "")
    if match:
        seconds = int(match[1])
        if seconds <= 40:
            return seconds
    return None


def _down(raw: str | None) -> int | None:
    match = re.fullmatch(r"([1-4])(st|nd|rd|th)?", raw or "", re.IGNORECASE)
    if match:
        number = int(match[1])
        if not match[2] or match[2].lower() == _DOWN_SUFFIXES[number - 1]:
            return number
    return None


def _distance(raw: str | None) -> Value | None:
    text = (raw or "").lower()
    if re.fullmatch(r"[0-9]{1,2}", text):
        return int(text)
    return text if text in {"goal", "inches"} else None


def _change(kind: str, t: float, before: Value | None, after: Value | None) -> Event | None:
    if before is None or after is None or before == after:
        return None
    return {"type": kind, "video_time_s": t, "from": before, "to": after}


def _countdown_fits(before: tuple[float, int], after: tuple[float, int]) -> bool:
    elapsed = math.nextafter(after[0], before[0]) - before[0]
    return 0 <= before[1] - after[1] <= max(1, math.ceil(elapsed))


class AuxiliarySignals:
    def __init__(self) -> None:
        self._play_clock: tuple[float, int] | None = None
        self._down: int | None = None
        self._distance: Value | None = None

    def _observe_play_clock(
        self, t: float, seconds: int | None, following: tuple[float, str | None] | None,
    ) -> tuple[int | None, str, Event | None]:
        before = self._play_clock
        if seconds is None:
            self._play_clock = None
            return None, "unknown", None
        current = (t, seconds)
        if before is None:
            self._play_clock = current
            return seconds, "unknown", None

        if following is not None:
            next_time, next_raw = following
            next_seconds = _play_seconds(next_raw)
            if next_seconds is not None and (seconds > before[1] or seconds < next_seconds):
                after = (next_time, next_seconds)
                if _countdown_fits(before, after) and not _countdown_fits(current, after):
                    return None, "unknown", None

        if seconds <= before[1] and not _countdown_fits(before, current):
            self._play_clock = None
            return None, "unknown", None
        self._play_clock = current
        if seconds > before[1]:
            return seconds, "possible_reset", _change("play_clock_possible_reset", t, before[1], seconds)
        return seconds, "stable" if seconds == before[1] else "counting_down", None

    def observe(
        self, time_s: float, scoreboard_visible: bool | None, raw: RawSignals,
        following_clock: tuple[float, str | None] | None,
    ) -> Signals:
        if scoreboard_visible is False:
            self._play_clock = self._down = self._distance = None
            state = "not_visible" if raw.play_clock is not None else ""
            return Signals(None, state, None, None, ())

        seconds, state, reset = self._observe_play_clock(time_s, _play_seconds(raw.play_clock), following_clock)
        down, distance = _down(raw.down), _distance(raw.distance)
        events = (
            reset,
            _change("down_change", time_s, self._down, down),
            _change("distance_change", time_s, self._distance, distance),
        )
        self._down, self._distance = down, distance
        return Signals(seconds, state if raw.play_clock is not None else "", down, distance,
                       tuple(event for event in events if event is not None))
