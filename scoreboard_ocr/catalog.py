"""Read the MatchLinks workbook and select a video for scoreboard OCR."""

import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import date, datetime
from pathlib import Path
from types import MappingProxyType

from . import SourceIdentity
from .youtube import normalize_youtube_url

_COLUMNS = ("Local Team", "Away Team", "Match_ID", "Date", "Broadcast", "Link")
_PART_SUFFIX = re.compile(r"(.+)_P([1-9][0-9]*)")


@dataclass(frozen=True)
class MatchSource:
    row_number: int
    local_team: str
    away_team: str
    catalog_match_id: str
    match_id: str
    part: int | None
    match_date: date
    broadcast: str
    video_id: str
    source_url: str

    @property
    def identity(self) -> SourceIdentity:
        return SourceIdentity(self.match_id, self.video_id, self.source_url, self.broadcast)

    def output_directory(self, root: Path) -> Path:
        return root / f"row-{self.row_number}-{self.video_id}"


@dataclass(frozen=True)
class MatchCatalog:
    sources: tuple[MatchSource, ...]
    issues: Mapping[int, str]

    def select(self, row_number: int) -> MatchSource:
        if row_number in self.issues:
            raise ValueError(f"MatchLinks row {row_number}: {self.issues[row_number]}")
        for source in self.sources:
            if source.row_number == row_number:
                return source
        raise KeyError(f"MatchLinks row {row_number} was not found")


def _literal_text(value: object, column: str) -> str:
    if not isinstance(value, str) or not value.strip() or value.lstrip().startswith("="):
        raise ValueError(f"{column} must contain literal text")
    return value


def _date(value: object) -> date:
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    if isinstance(value, str) and re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", value.strip()):
        try:
            return date.fromisoformat(value.strip())
        except ValueError:
            pass
    raise ValueError("Date must contain an Excel date or a valid YYYY-MM-DD date")


def _parse_row(row_number: int, values: Sequence[object]) -> MatchSource:
    local, away, raw_id, scheduled, broadcast, link = values
    catalog_match_id = _literal_text(raw_id, "Match_ID")
    match_id = catalog_match_id.strip()
    part = None
    if match := _PART_SUFFIX.fullmatch(match_id):
        match_id, part = match[1], int(match[2])
    try:
        video_id, source_url = normalize_youtube_url(_literal_text(link, "Link"))
    except ValueError as exc:
        raise ValueError(f"Invalid YouTube Link: {exc}") from None
    return MatchSource(
        row_number, _literal_text(local, "Local Team").strip(), _literal_text(away, "Away Team").strip(),
        catalog_match_id, match_id, part, _date(scheduled), _literal_text(broadcast, "Broadcast").strip(),
        video_id, source_url,
    )


def load_matchlinks(path: Path) -> MatchCatalog:
    """Read the first worksheet and report invalid rows by their Excel row number."""
    from openpyxl import load_workbook

    workbook = load_workbook(path, read_only=True, keep_links=False)
    sources: list[MatchSource] = []
    issues: dict[int, str] = {}
    try:
        rows = workbook.worksheets[0].iter_rows(values_only=True)
        header = [value.strip() if isinstance(value, str) else value for value in next(rows, ())]
        for name in _COLUMNS:
            if header.count(name) != 1:
                raise ValueError(f"MatchLinks header must contain exactly one {name!r} column")
        positions = [header.index(name) for name in _COLUMNS]
        for row_number, row in enumerate(rows, start=2):
            values = [row[index] if index < len(row) else None for index in positions]
            if all(value is None for value in values):
                continue
            try:
                sources.append(_parse_row(row_number, values))
            except ValueError as exc:
                issues[row_number] = str(exc)
    finally:
        workbook.close()

    match_metadata: dict[str, tuple[str, str, date]] = {}
    conflicts = set()
    for source in sources:
        metadata = (source.local_team, source.away_team, source.match_date)
        if match_metadata.setdefault(source.match_id, metadata) != metadata:
            conflicts.add(source.match_id)
    for source in sources:
        if source.match_id in conflicts:
            issues[source.row_number] = "Match_ID has conflicting teams or dates"
    return MatchCatalog(tuple(source for source in sources if source.row_number not in issues),
                        MappingProxyType(issues))
