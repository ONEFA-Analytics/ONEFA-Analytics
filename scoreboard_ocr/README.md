# Fixed scoreboard OCR
Requires Python 3.10+, Pillow, and the Tesseract executable with English trained data.
The real OCR integration test also uses pytest and DejaVu Sans Mono.

Call `scoreboard_ocr.process(frames, identity, profile, destination)` with a sequence or
generator of non-overlapping Pillow images wrapped in `Frame(start_s, end_s, image,
scoreboard_visible)`. Times are in seconds of the original media. Visibility is an
optional independent observation (true, false, or unknown). A profile ID identifies
the layout and version. Both boxes use full-image pixel coordinates, with exclusive
right and bottom edges. Set fps and stop_after_s on the profile to tune sampling.
Keep the profile configuration alongside the run for reproducibility.

Use a fresh output directory for each run. The result reports status and the
half-open media range. An empty image source returns `empty`. Confidence and
optional fields are blank. Timestamp gaps appear as `insufficient_info` intervals.

## YouTube input

Install Pillow, PyAV (tested with version 19), and `yt-dlp[default]` in the Python environment.
YouTube extraction may require Node.js or Deno for JavaScript challenges.

```python
from pathlib import Path
from scoreboard_ocr import Profile, SourceIdentity, process

url = "https://www.youtube.com/watch?v=mBAEOHhuNo8"
identity = SourceIdentity("pilot-espn", "", "", "ESPN")
profile = Profile("example-v1", (640, 360), (0, 0, 240, 90), (80, 20, 140, 55))
result = process(url, identity, profile, Path("output/espn"), preview_s=3)
print(result)
```

The example regions illustrate the coordinate format. Set them for the selected
scoreboard before reading a game. The URL supplies the canonical video ID and
source URL, while the caller supplies the match ID and broadcast. The source
must be a finished video with a direct HTTPS WebM stream at the profile's exact
resolution. Visibility remains unknown for YouTube frames in this release.

Omit `preview_s` to process the entire source. Keep the returned result with the
CSVs. It reports `complete` after successful end-of-stream checks, `partial` if it
retained a decoded prefix, or `failed` if access or decoding produced no frames.
The resolution is available once the decoder opens a video stream. A partial
run reports where coverage ends and why processing stopped. The processing
window uses media timestamps and ignores URL playback offsets.

## Memory and verification

The HTTP reader and FFmpeg I/O buffer each use 64 KiB reads. FFmpeg stream
probing is configured for 256 KiB and one second of media. The demuxer uses
sequential WebM input and skips the index. Decoder reference frames and the
Pillow image and crop add memory proportional to resolution and codec, while
the timeline and CSV writers retain a fixed number of rows. Sampling reduces
OCR work. The decoder still reads the compressed video stream.

Run `python3 -m pytest scoreboard_ocr/tests` with dependencies installed.
The duration test streams 20-second and 400-second controlled WebM sources
through real PyAV. It checks the read limit and allows at most 512 KiB of
additional traced Python allocation. In separate Linux processes, the 64 × 64
fixtures peaked at 71,932 KiB and 71,956 KiB RSS with OCR substituted. For
other resolutions and codecs, compare peak RSS with `/usr/bin/time -v`.

The bounded ESPN access check on 2026-11-27 selected a 640 × 360 stream for
`mBAEOHhuNo8`. The media request returned HTTP 403. The result was `failed`
with zero frame and interval rows. The access check measured no OCR accuracy.
