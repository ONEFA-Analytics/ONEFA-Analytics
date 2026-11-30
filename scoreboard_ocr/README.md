# Fixed scoreboard OCR
Requires Python 3.10+, Pillow, and the Tesseract executable with English trained data.
The real OCR integration test also uses pytest and DejaVu Sans Mono.

Call `scoreboard_ocr.process(frames, identity, profile, destination)` with a sequence or
generator of non-overlapping Pillow images wrapped in `Frame(start_s, end_s, image,
scoreboard_visible)`. Times are in seconds of the original media. Visibility is an
optional independent observation (true, false, or unknown). A profile ID identifies
the layout and version. All boxes use full-image pixel coordinates, with exclusive
right and bottom edges. The scoreboard box contains the game-clock box and any
configured play-clock, down, and distance boxes. Set `fps` and `stop_after_s` on the
profile to tune sampling and clock validation.

Use a fresh output directory for each run. The result reports status and the
half-open media range. An empty image source returns `empty`. OCR confidence is
currently blank. Timestamp gaps appear as `insufficient_info` intervals.

## Game-clock validation

The clock accepts `M:SS` or `MM:SS` with seconds from `00` through `59`.
`ocr_frames.csv` keeps the raw text even when its numeric reading is rejected.
An empty numeric field means no accepted reading. A reading of `00:00` is zero.
Changes in supplied scoreboard visibility are sampled even between regular ticks.

A countdown decrease must fit the elapsed media time, rounded up to the next
second, from each of the last two accepted readings. Entering `running` requires
a drop corroborated by a following reading. The clock enters `stopped` after at
least three accepted equal readings spanning `stop_after_s` (1.5 seconds by default).
A single incompatible reading
bracketed by compatible readings with the same visibility can be rejected without
splitting a known interval. The rejected sample contributes no clock value.

The filter looks ahead up to two samples within the current source span and profile.
Explicit absence, unbridged unreadable readings, incompatible jumps, and source
gaps leave `unknown` coverage and require fresh evidence. Unknown intervals split
when the reason changes, so the CSV distinguishes missing scoreboards, unreadable
clocks, discontinuities, and readings awaiting confirmation.

## Auxiliary readings

The play clock accepts seconds from 0 through 40, with an optional `:`, `0:`,
or `00:` prefix. Down accepts 1 through 4 with an optional English ordinal
suffix. Distance accepts 0 through 99, `GOAL`, or `INCHES`. The frame CSV keeps
the raw texts in `play_clock_raw`, `down_raw`, and `distance_raw`. Accepted
readings appear in `play_clock_s`, `down`, and `distance`. Distance labels are
normalized to lowercase. An unconfigured field has blank output.

The play clock is tracked independently. Equal consecutive values are `stable`,
a plausible decrease is `counting_down`, and an increase is `possible_reset`.
A decrease must fit the elapsed media time rounded up to the next second.
An isolated jump is rejected when its neighboring readings support a plausible
countdown and the jump does not fit that sequence.
Explicit scoreboard absence gives `not_visible`. Unreadable, implausible, and
first readings after a break give `unknown`. Missing evidence breaks comparisons
for that field. Source gaps and profile changes restart all auxiliary comparisons.

Intervals follow game-clock state and scoreboard visibility. They keep the first
and last valid auxiliary readings and use `mixed` when the play-clock state varies.
The reset count is blank when no valid play-clock reading exists in the interval.
Otherwise it is the number of reported possible resets, including zero.

The `notes` cell contains a JSON array when an interval has auxiliary events.
Each event has `type`, `video_time_s`, `from`, and `to`. Types are
`play_clock_possible_reset`, `down_change`, and `distance_change`. At the same
timestamp they appear in that order. These events identify locations for review.
A decoded cell can look like this.

```json
[{"type":"play_clock_possible_reset","video_time_s":125.5,"from":8,"to":40}]
```

## YouTube input

Install Pillow, PyAV (tested with version 19), and `yt-dlp[default]` in the Python environment.
YouTube extraction may require Node.js or Deno for JavaScript challenges.
Manual selection opens a desktop window and requires Python's Tk support.

```python
from pathlib import Path
from scoreboard_ocr import Profile, SourceIdentity, preview_frame, process, select_profile

url = "https://www.youtube.com/watch?v=mBAEOHhuNo8"
identity = SourceIdentity("pilot-espn", "", "", "ESPN")
config = Path("espn-bottom-v1.json")

if not config.exists():
    time_s = float(input("Source time with the scoreboard visible (seconds): "))
    frame = preview_frame(url, at_s=time_s, geometry=(640, 360))
    profile = select_profile(frame.image, "espn-bottom-v1")
    if profile is None:
        raise SystemExit("Selection canceled")
    profile.save(config)

destination = Path(input("Fresh output directory: "))
result = process(url, identity, Profile.load(config), destination)
print(result)  # Writes ocr_frames.csv and intervalos_revision.csv.
```

Choose an `at_s` where the scoreboard is visible. The preview decodes sequentially
to that source timestamp and closes the stream after retrieving the frame. Omit
`geometry` to let the preview select the best matching WebM stream and use its size.
Draw the scoreboard and game clock, then draw each optional region or click
**Skip field**. On a headless system, construct `Profile` directly using manually
measured coordinates. Both the image and any scaled preview stay in memory.

The versioned JSON file stores the regions, reference geometry, and clock settings.
Give each layout version its own ID, including variants from the same broadcast.
Check that the layout still matches before reusing the profile. A new selection
needs its own accuracy evaluation. For a known layout change within one video,
pass `profile_changes=[(180.5, Profile.load(Path("espn-top-v2.json")))]` to `process`.
Each change takes effect at the specified source time, starts fresh clock state and
sampling, and closes the previous interval. Time after a mid-frame switch is marked
unknown until the next frame. All profiles in a run must use the same geometry.

The URL supplies the canonical video ID and source URL, while the caller supplies
the match ID and broadcast. The source must be a finished video with a direct HTTPS
WebM stream at the profile's exact resolution. Visibility remains unknown for YouTube
frames in this release.

Pass `preview_s=3` to `process` for a bounded test. Keep the returned result with the
CSVs. It reports `complete` after successful end-of-stream checks, `partial` if it
retained a decoded prefix, or `failed` if access or decoding produced no frames.
The resolution is available once the decoder opens a video stream. A partial
run reports where coverage ends and why processing stopped. The processing
window uses media timestamps and ignores URL playback offsets.

## Run from MatchLinks.xlsx

Install `openpyxl` alongside the YouTube dependencies. The loader reads the first
worksheet by column name and reports invalid records by Excel row number. Date
cells can use Excel dates or `YYYY-MM-DD` text.

```python
from pathlib import Path
from scoreboard_ocr import Profile, process
from scoreboard_ocr.catalog import load_matchlinks

catalog = load_matchlinks(Path("MatchLinks.xlsx"))
for source in catalog.sources:
    print(source.row_number, source.match_date, source.local_team, source.away_team,
          source.catalog_match_id, source.broadcast, source.source_url)
for row_number, issue in catalog.issues.items():
    print(f"Row {row_number}: {issue}")

source = catalog.select(int(input("Excel row number: ")))
profile = Profile.load(Path(input("Scoreboard profile JSON: ")))
result = process(source.source_url, source.identity, profile, source.output_directory(Path("output")))
print(result)
```

Match IDs ending in `_P1`, `_P2`, and similar positive part numbers share the
base ID in both CSVs. Each record also exposes the original MatchLinks ID and
its part number. Each video has its own media timeline and an output directory
named `row-<Excel row>-<video ID>`. Use a fresh output root to rerun a selected
record. Choose the layout profile for the selected video. The workbook is opened
read-only and any invalid selected row raises an error before processing starts.

## Memory and verification

The HTTP reader and FFmpeg I/O buffer each use 64 KiB reads. FFmpeg stream
probing is configured for 256 KiB and one second of media. The demuxer uses
sequential WebM input and skips the index. Decoder reference frames and the
Pillow image and crop add memory proportional to resolution and codec, while
the timeline and CSV writers retain a fixed number of rows. Large auxiliary
event arrays spool after 64 KiB and stream into the final CSV as one field.
Readers with per-field limits may need to raise them for long intervals.
Sampling reduces OCR work. The decoder still reads the compressed video stream.

Run `python3 -m pytest scoreboard_ocr/tests` with dependencies installed.
The duration test streams 20-second and 400-second controlled WebM sources
through real PyAV. It checks the read limit and allows at most 512 KiB of
additional traced Python allocation. In separate Linux processes, the 64 × 64
fixtures peaked at 71,932 KiB and 71,956 KiB RSS with OCR substituted. For
other resolutions and codecs, compare peak RSS with `/usr/bin/time -v`.

The bounded ESPN access check on 2026-11-27 selected a 640 × 360 stream for
`mBAEOHhuNo8`. The media request returned HTTP 403. The result was `failed`
with zero frame and interval rows. The access check measured no OCR accuracy.
