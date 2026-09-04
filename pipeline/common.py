"""Shared paths, video IO, and cache helpers for the Brunell performance lab.

Follows the KINESIS family rules: staged JSON caches under work/, restartable,
a value we could not measure is absent or null with a reason - never guessed.
"""
import json
import os
import shutil
import sys
from pathlib import Path

os.environ.setdefault("PYTORCH_ENABLE_MPS_FALLBACK", "1")

ROOT = Path(__file__).resolve().parent.parent
WORK = ROOT / "work"
STORE = ROOT / "store"
VIDEOS = ROOT / "videos"


def _env_path(name, default):
    """Sibling-project location: environment override, else the original dev path."""
    return Path(os.environ.get(name, default)).expanduser()


# The heavy stages (s02 detect, s07 masks, s08 pose3d, s09 ball, s13 panes) borrow
# model code and weights from sibling KINESIS labs. Point these at your own clones:
#   BRUNELL_PLAB  -> https://github.com/lahpm092/kinesis-alpha-performance-lab
#   BRUNELL_FLAB  -> https://github.com/lahpm092/kinesis-alpha-fight-lab
#   BRUNELL_PLV   -> a checkout holding sam-3d-body-src/ (SAM 3D Body fork)
PLAB = _env_path("BRUNELL_PLAB", "/Users/hive/Claude Code/kinesis-alpha-performance-lab")
PLV = _env_path("BRUNELL_PLV", "/Users/hive/Claude Code/PerformanceLabVideo")
FLAB = _env_path("BRUNELL_FLAB", "/Users/hive/Claude Code/kinesis-alpha-fight-lab")
FFMPEG = os.environ.get("FFMPEG") or shutil.which("ffmpeg") or "/opt/homebrew/bin/ffmpeg"

sys.path.insert(0, str(PLAB))          # pipeline.skelclean etc.
sys.path.insert(0, str(PLV / "sam-3d-body-src"))

CLIPS = json.loads((WORK / "clips.json").read_text())


def clip_by_id(cid):
    for c in CLIPS["clips"]:
        if c["id"] == cid:
            return c
    raise KeyError(cid)


def video_path(c):
    return ROOT / c["file"]


def jload(p, default=None):
    p = Path(p)
    if p.exists():
        return json.loads(p.read_text())
    return default


def jdump(obj, p):
    p = Path(p)
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_suffix(p.suffix + ".part")
    tmp.write_text(json.dumps(obj, separators=(",", ":")))
    os.replace(tmp, p)


def frames_of(path, f0=0, f1=None, stride=1):
    """Yield (frame_index, bgr) with cv2; frame_index is the source index."""
    import cv2
    cap = cv2.VideoCapture(str(path))
    if not cap.isOpened():
        raise RuntimeError(f"cannot open {path}")
    if f0:
        cap.set(cv2.CAP_PROP_POS_FRAMES, f0)
    i = f0
    while True:
        ok, fr = cap.read()
        if not ok or (f1 is not None and i >= f1):
            break
        if (i - f0) % stride == 0:
            yield i, fr
        i += 1
    cap.release()


# analysis stride per clip: short clips full rate, long clips ~15.8 Hz
STRIDE = {"skc-app": 1, "galaxy-debut": 1, "skc-broadcast": 1,
          "tac-vcfc": 2, "tac-por": 2}
