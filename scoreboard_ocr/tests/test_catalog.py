from dataclasses import replace
from datetime import date
from pathlib import Path

import pytest
from openpyxl import Workbook

from scoreboard_ocr import process
from scoreboard_ocr.tests.test_youtube import PROFILE, _remote, _rows


MATCH_LINKS = Path(__file__).resolve().parents[2] / "MatchLinks.xlsx"


def test_select_real_catalog_parts_and_export_independent_media_times(tmp_path, monkeypatch):
    from scoreboard_ocr.catalog import load_matchlinks

    original = MATCH_LINKS.read_bytes()
    catalog = load_matchlinks(MATCH_LINKS)
    assert len(catalog.sources) == 94 and not catalog.issues

    first, second, espn = (catalog.select(row) for row in (18, 19, 81))
    assert first.catalog_match_id == "IPN_BB_AnahuacMX_03-10-2026_P1"
    assert first.match_id == second.match_id == "IPN_BB_AnahuacMX_03-10-2026"
    assert (first.part, second.part, espn.part) == (1, 2, None)
    assert (first.local_team, first.away_team, first.match_date, first.broadcast) == (
        "IPN BB", "Anahuac MX", date(2026, 10, 3), "Canal Once",
    )
    assert espn.source_url == "https://www.youtube.com/watch?v=mBAEOHhuNo8"

    other_layout = replace(PROFILE, profile_id="other-layout-v1")
    for source, profile, video_id, media_end in [
        (first, PROFILE, "5M4DwqZ3iY8", 0.4), (second, other_layout, "I6gtnAGz0mw", 0.5),
        (espn, PROFILE, "mBAEOHhuNo8", 0.3),
    ]:
        count = round(media_end * 10)
        response = _remote(monkeypatch, list(range(count)), duration=media_end, video_id=video_id)
        output = source.output_directory(tmp_path)
        result = process(source.source_url, source.identity, profile, output)
        assert (result.status, result.start_s, result.end_s) == ("complete", 0, media_end)
        assert response.closed
        observations = _rows(output, "ocr_frames.csv")
        intervals = _rows(output, "intervalos_revision.csv")
        assert [float(row["video_time_s"]) for row in observations] == [idx / 10 for idx in range(count)]
        assert float(intervals[0]["start_s"]) == 0 and float(intervals[-1]["end_s"]) == media_end
        assert {tuple(row[field] for field in ("match_id", "video_id", "source_url", "broadcast", "profile_id"))
                for row in observations + intervals} == {
            (source.match_id, video_id, f"https://www.youtube.com/watch?v={video_id}", source.broadcast, profile.profile_id)
        }

    assert {directory.name for directory in tmp_path.iterdir()} == {
        "row-18-5M4DwqZ3iY8", "row-19-I6gtnAGz0mw", "row-81-mBAEOHhuNo8",
    }
    first_output = first.output_directory(tmp_path)
    saved = (first_output / "ocr_frames.csv").read_bytes()
    with pytest.raises(FileExistsError):
        process(first.source_url, first.identity, PROFILE, first_output)
    assert (first_output / "ocr_frames.csv").read_bytes() == saved
    assert MATCH_LINKS.read_bytes() == original


def test_bad_rows_are_reported_without_hiding_valid_sources(tmp_path, monkeypatch):
    from scoreboard_ocr.catalog import load_matchlinks

    path = tmp_path / "catalog.xlsx"
    workbook = Workbook()
    sheet = workbook.active
    sheet.append(("Local Team", "Away Team", "Match_ID", "Date", "Broadcast", "Link"))
    sheet.append(("A", "B", "game", "2026-10-03", "Canal Once",
                  "  https://youtu.be/mBAEOHhuNo8?t=42&list=playlist  "))
    sheet.append(("A", "B", "bad-link", "2026-10-03", "Canal Once", "https://example.com/video"))
    sheet.append(("A", "B", "bad-date", "2026-02-30", "ESPN", "https://youtu.be/I6gtnAGz0mw"))
    sheet.append(("A", "B", "conflict_P1", "2026-10-03", "Canal Once", "https://youtu.be/5M4DwqZ3iY8"))
    sheet.append(("A", "C", "conflict_P2", "2026-10-03", "Canal Once", "https://youtu.be/I6gtnAGz0mw"))
    sheet.append(("A", "B", "formula", "2026-10-03", "UANL", '=HYPERLINK("https://youtu.be/mBAEOHhuNo8")'))
    workbook.save(path)
    workbook.close()
    original = path.read_bytes()

    catalog = load_matchlinks(path)

    assert [source.row_number for source in catalog.sources] == [2]
    assert set(catalog.issues) == {3, 4, 5, 6, 7}
    assert catalog.issues[5] == catalog.issues[6] == "Match_ID has conflicting teams or dates"
    with pytest.raises(ValueError, match="row 3: Invalid YouTube Link"):
        catalog.select(3)
    with pytest.raises(KeyError, match="row 8 was not found"):
        catalog.select(8)
    source = catalog.select(2)
    _remote(monkeypatch, [0, 1], duration=0.2)
    output = source.output_directory(tmp_path)
    result = process(source.source_url, source.identity, PROFILE, output)
    assert (result.status, result.start_s, result.end_s) == ("complete", 0, 0.2)
    assert {row["source_url"] for row in _rows(output, "ocr_frames.csv")} == {
        "https://www.youtube.com/watch?v=mBAEOHhuNo8",
    }
    assert path.read_bytes() == original
