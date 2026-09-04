# Brunell Performance Lab

A video-analysis lab built around **Snyder Brunell** (#37, midfielder, Seattle Sounders FC).
Five match recordings are read by SAM 3, SAM 3.1 and SAM 3D Body into masks, player
tracks, pitch coordinates, a kick-direction sphere and a 3D reconstruction of his body.
The results are published two ways:

- **The dossier** — `deliverable/brunell-dossier.html`, a single self-contained page
  (videos embedded) that opens in any browser. This is the page shared as the
  investor dossier.
- **The lab** — an interactive web app (`web/` + `lab/server.py`) with the film,
  the 3D body viewer and the method notes.

Part of the KINESIS family of labs; it borrows model code from
[kinesis-alpha-performance-lab](https://github.com/lahpm092/kinesis-alpha-performance-lab),
[kinesis-alpha-fight-lab](https://github.com/lahpm092/kinesis-alpha-fight-lab) and
[kinesis-alpha-decision-lab](https://github.com/lahpm092/kinesis-alpha-decision-lab).

## Quick start

You need Python 3 and a browser. Node 18+ for the tests and the Node tools.
Nothing has to be installed for the dossier, the lab or the tests.

```sh
git clone https://github.com/lahpm092/brunell-performance-lab.git
cd brunell-performance-lab

# 1. the dossier: just open it
open deliverable/brunell-dossier.html        # macOS; or double-click it

# 2. the interactive lab
./blab                                       # same as: python3 lab/server.py
#    -> http://127.0.0.1:8341/
#    -> http://127.0.0.1:8341/?mock=1   (hand-written demo store, see below)
#    options: python3 lab/server.py --port 9000 --host 0.0.0.0

# 3. the tests (198 checks: store contract, router wiring, geodesic math)
node tests/selftest.mjs

# 4. rebuild the dossier page from the committed data (stdlib only, ~1 s)
python3 deliverable/make_dossier.py
```

The lab must be served over HTTP: it uses ES modules, an import map and byte-range
video seeking, none of which work from a `file://` URL. `lab/server.py` is a
stdlib server that handles all of that; any static server with Range support also works
if you map `/` to `web/` and `/store/` to `store/`.

## Repository layout

| Path | What it is |
|---|---|
| `deliverable/` | `brunell-dossier.html` (the published page), `make_dossier.py` (its generator), `_imgs.json` / `_vids.json` / `_replay.json` (base64 assets and replay data it inlines) |
| `web/` | The lab front end. Vanilla ES modules, no build step. `index.html` maps bare `three` to the vendored `web/vendor/three.module.js`. `sphere-still.html` and `sphere-anim.html` are standalone kick-sphere renders. |
| `web/src/` | `app.js` (hash router: `#/`, `#/highlights`, `#/skel3d`, `#/method`), `views/`, `kernel/` (pitch, pieces, aiming), `geodesic/` (icosphere + `kickfield.js`), `spherevis/`, `store.js` (the only fetch layer) |
| `lab/server.py` | Stdlib HTTP server: `web/` at `/`, `store/` at `/store/`, Range requests, correct MIME types for modules |
| `store/` | Everything the web app reads. Written by the pipeline. Schema in `docs/STORE_CONTRACT.md`. |
| `store/_mock/` | A hand-written, contract-shaped demo set. `?mock=1` reads it first and falls back to the real store. |
| `pipeline/` | The offline analysis pipeline, stages `s01` to `s13`, plus three Node tools (`beats.mjs`, `danger.mjs`, `kickeval.mjs`) that evaluate kicks with the app's own geodesic instrument |
| `work/` | Intermediate stage caches: cuts, tracks, team colours, calibration homographies, masks, 3D pose, ball tracks, diagnostic frames. Restartable; a later stage reads the earlier one's JSON. |
| `videos/` | The five source recordings (`work/clips.json` maps clip ids to files) |
| `tests/selftest.mjs` | Holds the mock store to the contract and the pure modules to their word, in Node, with no server or browser |
| `docs/STORE_CONTRACT.md` | The data contract between pipeline and app. Read this before changing either. |

## The clips

| id | Match | What happens |
|---|---|---|
| `skc-app` | Seattle Sounders 5-2 Sporting KC, Lumen Field (MLS, Aug 2025) | Brunell's goal, 61' |
| `skc-broadcast` | same match, broadcast angle | the same goal with the fuller buildup |
| `galaxy-debut` | LA Galaxy 0-4 Seattle Sounders (MLS, 2025-08-10) | the attack before Brunell's 85' debut goal |
| `tac-vcfc` | Tacoma Defiance vs Ventura County FC (MLS NEXT Pro) | open-play sequences, second half |
| `tac-por` | Tacoma Defiance vs Portland Timbers2 (MLS NEXT Pro) | Brunell subbed on at ~75' |

The footage is a phone recording of broadcast or app playback on a screen, so the
pitch calibration solves one homography that absorbs both the phone and the broadcast
camera (see `pipeline/s05_calib.py`). It is included for reference and reproduction of
the analysis; see the note at the end of `LICENSE`.

## The pipeline

Each stage is a script that reads earlier `work/` JSON and writes its own, so any stage
can be re-run alone. Python stages run **from inside `pipeline/`** (they import
`common.py` from the working directory); the Node tools run **from the repo root**.

| Stage | Does | Needs |
|---|---|---|
| `s01_cuts.py` | shot-boundary detection (HSV-histogram correlation) | opencv, numpy |
| `s02_detect.py` | person detection + greedy-IoU tracking (RetinaNet) | torch, performance-lab sibling |
| `s03_teams.py` | kit-colour team classification per track | opencv, numpy |
| `s04_number.py`, `s04b_targeted.py`, `s04c_galaxy.py` | jersey-number OCR to find #37 | easyocr |
| `s05_calib.py` | pitch calibration: line seeds, white-ridge snap, DLT, LK chaining with grass mask, per-frame re-anchoring | opencv, scipy |
| `s06_kinematics.py` | field-coordinate kinematics with measured noise floors | numpy, scipy |
| `s07_masks.py` | box-prompted SAM 3 masks and burned overlay renders | torch, performance-lab sibling, ffmpeg |
| `s08_pose3d.py` | SAM 3D Body on Brunell's tracks, 24-joint skel3d JSON | torch, SAM 3D Body fork |
| `s09_ball.py`, `s09b_ballfit.py` | ball track via SAM 3.1 concept segmentation (MLX), shot fit | mlx, mlx-vlm, fight-lab sibling |
| `s10_windows.py` | exports `store/windows/<clip>.json` (Decision-Lab moment schema) | numpy |
| `s11_highlight.py` | the labelled highlights cut | ffmpeg |
| `s12_metrics.py` | `store/metrics.json` and `store/brunell.json` with provenance | numpy, scipy |
| `s13_panes.py` | the three synchronised panes used by the dossier | performance-lab sibling, ffmpeg |
| `beats.mjs`, `danger.mjs`, `kickeval.mjs` | kick-sphere evaluation of the buildup | Node only |

`store/` and `work/` are committed, so you can modify and re-run the later stages,
the Node tools and `make_dossier.py` without any model or GPU. Re-running stages 02,
07, 08, 09 and 13 needs the model code from the sibling labs, their weights, and
Apple Silicon (MPS for torch, MLX for SAM 3.1) as originally run. Point the pipeline
at your clones with environment variables (defaults are the original dev paths):

```sh
export BRUNELL_PLAB=/path/to/kinesis-alpha-performance-lab
export BRUNELL_FLAB=/path/to/kinesis-alpha-fight-lab
export BRUNELL_PLV=/path/to/checkout-with-sam-3d-body-src
export FFMPEG=/usr/bin/ffmpeg            # optional; found on PATH otherwise
export BRUNELL_PYTHON=/path/to/venv/bin/python   # used by pipeline/gpu_queue.sh
pip install -r requirements.txt
```

## Data honesty rules

From `docs/STORE_CONTRACT.md`, and worth keeping if you modify the pipeline:

- A value the pipeline could not measure is `null`, with a `why` string where one
  exists. Never zero, never guessed.
- Player ids are jersey numbers only when OCR-verified; otherwise negative synthetic
  track ids. A frame where Brunell is not identified simply lacks id 37 and the app
  shows the gap.
- Every metric carries provenance and the noise floor it was measured against.

## Design notes

- `web/src/geodesic/kickfield.js` is ported from the decision lab with one deliberate
  fix: the score buffer is `Float64Array`, because a float32 argmax jitters the best
  direction on saturated fields. `tests/selftest.mjs` asserts this.
- `BufferGeometryUtils.js` and `OrbitControls.js` are vendored and imported by relative
  path so the app runs with no bundler and no network.
- Port 8341 is deliberate: the other KINESIS labs use 8340 and below.

## License

MIT for the code. The match footage is not covered; see `LICENSE`.
