# Fixed scoreboard OCR
Requires Python 3.10+, Pillow, and the Tesseract executable with English trained data.
The real OCR integration test also uses pytest and DejaVu Sans Mono.

Call `scoreboard_ocr.process(frames, identity, profile, destination)` with a sequence or
generator of contiguous Pillow images wrapped in `Frame(start_s, end_s, image,
scoreboard_visible)`. Times are in seconds of the original media. Visibility is an
optional independent observation (true, false, or unknown). A profile ID identifies
the layout and version. Both boxes use full-image pixel coordinates, with exclusive
right and bottom edges. Set fps and stop_after_s on the profile to tune sampling.
Keep the profile configuration alongside the run for reproducibility.

Use a fresh output directory for each run. The result reports completion and the
half-open media range, or empty for an empty source. Confidence and optional fields
are blank. Run the controlled example with `python3 -m pytest scoreboard_ocr/tests`.
