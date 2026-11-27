# football-tracking review

Inspected upstream commit `4e421cfd2dab07d72233452e8e99493140ed08c5` from
https://github.com/bgyss/football-tracking on 2026-11-06.
Local checkout: `football-tracking/`.

The project provides a useful baseline for ONEFA phase 1: offline RF-DETR
detections, BoT-SORT shot-local tracks, calibration, and trajectory exports.
It is a pipeline around pretrained models, rather than a published
football-specific trained model.

## Findings relevant to ONEFA

- **Detector transfer needs evaluation.** The documented RF-DETR Small checkpoint
  is a generic COCO model. It detects people, including officials and people on
  the sidelines; its output is not a validated set of the 22 players.
  See `football-tracking/docs/evidence/all22-local-stage-2026-09-23.md`.
- **Field geometry needs adaptation.** `src/football_tracking/field.py` explicitly
  defines NFL hash marks. Verify the actual ONEFA venue markings and adjust the
  template before using hash landmarks for calibration.
- **Cross-camera identity needs reviewed inputs.** The default run keeps IDs
  separate by shot. Joining replay views requires reviewed timing alignment
  and shot-specific calibration; identity accuracy needs reviewed references.
  This is material for phase 1's continuous trajectories.
- **No bundled footage or calibration.** The documented sample video, generated
  outputs, and weights are ignored files from the author's machine and do not
  arrive with a clone. Supply local ONEFA footage and its calibration inputs.
- **Optional McByte has substantial memory costs.** Its evidence records about
  20 GiB peak RSS for one mask-enabled run. Start with the BoT-SORT default.

## Download

Checkpoint: `football-tracking/artifacts/weights/rf-detr-small.pth`.
This directory is ignored by the cloned repository.

The source URL and expected MD5 come from
`rfdetr/assets/model_weights.py` in the pinned `rfdetr==1.10.1` PyPI wheel:

- URL: https://storage.googleapis.com/rfdetr/small_coco/checkpoint_best_regular.pth
- Expected MD5: `fb37061c1af7bace359c91b723a8d5c1`
- The repository's recorded baseline SHA-256 is
  `d81979a9213a2109345158ce9232668df4c1ae52e9b8db3f2ec0a8cbad959b33`.

The accompanying `download.json` records the downloaded file's measured hashes
and verification results. These are generic detection weights; no
football-fine-tuned weights were located in the repository.

## Run after installing dependencies

From `football-tracking/`, with `uv` installed:

```bash
UV_CACHE_DIR=.uv-cache uv sync --extra dev --extra roboflow
UV_CACHE_DIR=.uv-cache uv run python -m football_tracking run \
  --input /absolute/path/to/onefa-video.mp4 \
  --output artifacts/onefa-baseline \
  --detector rfdetr \
  --detector-checkpoint artifacts/weights/rf-detr-small.pth \
  --model-size small --tracker botsort --device cpu
```

This initial run exports image-space trajectories. Add reviewed calibration
for yard coordinates. The sample-specific `--manual-cut 712` must not be copied
onto unrelated ONEFA footage.

## Validation scope

This was an architecture and setup review, not an exhaustive defect audit.
All 58 Python source, script, and test files parsed successfully. No dependency
environment was installed and no inference or test suite was run: this host
currently lacks PyTorch, OpenCV, PyArrow, pytest, and uv. Download integrity is
checked separately against the upstream MD5 and the recorded baseline SHA-256.
