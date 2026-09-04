"""Stage 02: person detection + per-segment greedy-IoU tracking.

RetinaNet (performance-lab detector) on frames upscaled 1.5x (players are
30-70 px at 1024x576; the v2 weights want bigger bodies). Tracks never cross
a stage-01 cut. Same track rules as process_upload.py: IoU >= 0.30 greedy,
12-processed-frame coast, >= 1.0 s min length (shorter than upstream's 2 s -
these clips are short), linear bridge of holes <= 12 processed frames.

Output: work/tracks/<clip>.json
  {"stride": s, "proc_fps": f, "tracks":[{k, seg, frames:[src_idx,...],
    boxes:[[x0,y0,x1,y1],...]}]}   boxes in source 1024x576 pixels.
"""
import numpy as np

from common import CLIPS, STRIDE, WORK, frames_of, jdump, jload, video_path

DET_SCALE = 1.5
DET_CONF = 0.35
IOU_MIN = 0.30
COAST = 12
MIN_TRACK_S = 1.0

_det = None


def detector():
    global _det
    if _det is None:
        import torch
        import torchvision
        dev = "mps" if torch.backends.mps.is_available() else "cpu"
        _det = (torchvision.models.detection.retinanet_resnet50_fpn_v2(
            weights="DEFAULT").eval().to(dev), dev)
    return _det


def detect_persons(fr):
    import cv2
    import torch
    model, dev = detector()
    H, W = fr.shape[:2]
    up = cv2.resize(fr, (int(W * DET_SCALE), int(H * DET_SCALE)),
                    interpolation=cv2.INTER_CUBIC)
    rgb = cv2.cvtColor(up, cv2.COLOR_BGR2RGB)
    t = torch.from_numpy(rgb).permute(2, 0, 1).float().div(255).to(dev)
    with torch.inference_mode():
        out = model([t])[0]
    keep = (out["labels"] == 1) & (out["scores"] > DET_CONF)
    boxes = (out["boxes"][keep].cpu().numpy() / DET_SCALE)
    scores = out["scores"][keep].cpu().numpy()
    return boxes, scores


def iou(a, b):
    x0 = max(a[0], b[0]); y0 = max(a[1], b[1])
    x1 = min(a[2], b[2]); y1 = min(a[3], b[3])
    if x1 <= x0 or y1 <= y0:
        return 0.0
    inter = (x1 - x0) * (y1 - y0)
    aa = (a[2] - a[0]) * (a[3] - a[1])
    bb = (b[2] - b[0]) * (b[3] - b[1])
    return inter / (aa + bb - inter)


def track_segment(clip, seg, stride):
    import time
    live = []   # {boxes:{src_idx:box}, last_box, last_i, miss}
    done = []
    t0 = time.time()
    n_proc = 0
    for i, fr in frames_of(video_path(clip), seg["f0"], seg["f1"], stride):
        boxes, scores = detect_persons(fr)
        n_proc += 1
        pairs = []
        for ti, tr in enumerate(live):
            for bi, b in enumerate(boxes):
                v = iou(tr["last_box"], b)
                if v >= IOU_MIN:
                    pairs.append((v, ti, bi))
        pairs.sort(reverse=True)
        used_t, used_b = set(), set()
        for v, ti, bi in pairs:
            if ti in used_t or bi in used_b:
                continue
            used_t.add(ti); used_b.add(bi)
            tr = live[ti]
            tr["boxes"][i] = [round(float(x), 1) for x in boxes[bi]]
            tr["last_box"] = boxes[bi]; tr["last_i"] = i; tr["miss"] = 0
        for ti, tr in enumerate(live):
            if ti not in used_t:
                tr["miss"] += 1
        live = [t for t in live if t["miss"] <= COAST or done.append(t)]
        for bi, b in enumerate(boxes):
            if bi not in used_b:
                live.append({"boxes": {i: [round(float(x), 1) for x in b]},
                             "last_box": b, "last_i": i, "miss": 0})
        if n_proc % 200 == 0:
            print(f"    {clip['id']} seg@{seg['f0']}: {n_proc} frames "
                  f"{(time.time()-t0)/n_proc:.2f}s/f", flush=True)
    done.extend(live)
    fps = clip["fps"]
    out = []
    for tr in done:
        idxs = sorted(tr["boxes"])
        if len(idxs) < 3 or (idxs[-1] - idxs[0]) / fps < MIN_TRACK_S:
            continue
        # bridge holes <= COAST processed frames (continuity on both sides)
        boxes = dict(tr["boxes"])
        for lo, hi in zip(idxs[:-1], idxs[1:]):
            gap_p = (hi - lo) // stride - 1
            if 0 < gap_p <= COAST:
                for q in range(lo + stride, hi, stride):
                    t = (q - lo) / (hi - lo)
                    boxes[q] = [round(a + (b - a) * t, 1)
                                for a, b in zip(tr["boxes"][lo], tr["boxes"][hi])]
        idxs = sorted(boxes)
        out.append({"seg": seg["f0"], "frames": idxs,
                    "boxes": [boxes[q] for q in idxs]})
    return out


def run(clip):
    out_p = WORK / "tracks" / f"{clip['id']}.json"
    if jload(out_p):
        print(f"[02] {clip['id']}: cached")
        return
    cuts = jload(WORK / "cuts" / f"{clip['id']}.json")
    stride = STRIDE[clip["id"]]
    tracks = []
    for seg in cuts["segments"]:
        if seg["frames"] / clip["fps"] < 0.7:
            continue    # scrub transitions: nothing trackable
        tracks.extend(track_segment(clip, seg, stride))
    for k, t in enumerate(sorted(tracks, key=lambda t: (t["seg"], t["frames"][0]))):
        t["k"] = k
    jdump({"stride": stride, "proc_fps": clip["fps"] / stride,
           "tracks": tracks}, out_p)
    n = sum(len(t["frames"]) for t in tracks)
    print(f"[02] {clip['id']}: {len(tracks)} tracks, {n} boxes")


if __name__ == "__main__":
    import sys
    ids = sys.argv[1:] or [c["id"] for c in CLIPS["clips"]]
    for cid in ids:
        run(next(c for c in CLIPS["clips"] if c["id"] == cid))
