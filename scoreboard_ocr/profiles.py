"""Scoreboard layout configuration and its JSON representation."""

import json
import sys
from dataclasses import asdict, dataclass
from pathlib import Path

Box = tuple[int, int, int, int]
_SCHEMA_VERSION = 1


def _contains(bounds: Box, region: Box) -> bool:
    left, top, right, bottom = region
    return bounds[0] <= left < right <= bounds[2] and bounds[1] <= top < bottom <= bounds[3]


def _region(value: object, name: str, bounds: Box) -> Box:
    if not isinstance(value, (tuple, list)) or len(value) != 4 or any(type(v) is not int for v in value):
        raise ValueError(f"{name} must have four integer coordinates")
    left, top, right, bottom = value
    region = (left, top, right, bottom)
    if not _contains(bounds, region):
        boundary = "the reference geometry" if name == "scoreboard" else "the scoreboard"
        raise ValueError(f"{name} region must fit inside {boundary}")
    return region


@dataclass(frozen=True)
class Profile:
    """Regions for one layout version in full-image pixel coordinates."""

    profile_id: str
    geometry: tuple[int, int]
    scoreboard: Box
    game_clock: Box
    fps: float = 2
    stop_after_s: float = 1.5
    play_clock: Box | None = None
    down: Box | None = None
    distance: Box | None = None

    def __post_init__(self) -> None:
        if not isinstance(self.profile_id, str) or not self.profile_id.strip():
            raise ValueError("profile_id must identify a scoreboard design and version")
        try:
            self.profile_id.encode("utf8")
        except UnicodeEncodeError as exc:
            raise ValueError("profile_id must be valid UTF-8 text") from exc
        geometry = self.geometry
        if (not isinstance(geometry, (tuple, list)) or len(geometry) != 2
                or any(type(v) is not int or v <= 0 for v in geometry)):
            raise ValueError("geometry must have two positive integer dimensions")
        width, height = geometry
        object.__setattr__(self, "geometry", (width, height))
        scoreboard = _region(self.scoreboard, "scoreboard", (0, 0, width, height))
        object.__setattr__(self, "scoreboard", scoreboard)
        object.__setattr__(self, "game_clock", _region(self.game_clock, "game_clock", scoreboard))
        for name, box in (("play_clock", self.play_clock), ("down", self.down), ("distance", self.distance)):
            if box is not None:
                object.__setattr__(self, name, _region(box, name, scoreboard))
        for name, value in (("fps", self.fps), ("stop_after_s", self.stop_after_s)):
            if type(value) not in (int, float) or not 0 < value <= sys.float_info.max:
                raise ValueError(f"{name} must be finite and positive")

    def save(self, path: Path) -> None:
        """Save the profile configuration to a new UTF-8 JSON file."""
        contents = json.dumps({"schema_version": _SCHEMA_VERSION, **asdict(self)}, indent=2, ensure_ascii=False)
        stream = path.open("x", encoding="utf8")
        try:
            with stream:
                stream.write(contents + "\n")
        except BaseException:
            path.unlink()
            raise

    @classmethod
    def load(cls, path: Path) -> "Profile":
        """Load and validate a saved scoreboard layout."""
        try:
            data = json.loads(path.read_text(encoding="utf8"))
        except ValueError as exc:
            raise ValueError(f"Invalid profile JSON in {path}") from exc
        if not isinstance(data, dict):
            raise ValueError("Profile JSON must contain an object")
        version = data.pop("schema_version", None)
        if type(version) is not int or version != _SCHEMA_VERSION:
            raise ValueError("Unsupported profile schema version")
        try:
            return cls(**data)
        except TypeError as exc:
            raise ValueError(f"Invalid profile fields: {exc}") from exc
