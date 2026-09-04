"""Stage 04: jersey-number OCR to find #37 (Snyder Brunell).

Performance-lab recipe (build_numbers.py): torso band crop, contrast lift,
4x cubic upscale, CLAHE on L, EasyOCR digits-only, geometry gates. Run on
every track of Brunell's team (A), vote per track. '37' reads confirm; other
consistent numbers exclude; nothing read leaves the track inconclusive.

Output: work/identity/<clip>.json
  {"tracks": {k: {"reads": [[s,conf],...], "best": "37"|other|null,
               "verdict": "confirmed|excluded|inconclusive"}},
   "brunell_tracks": [k,...]}
"""
import numpy as np

from common import CLIPS, WORK, frames_of, jdump, jload, video_path

_reader = None


def reader():
    global _reader
    if _reader is None:
        import easyocr
        _reader = easyocr.Reader(["en"], gpu=False, verbose=False)
    return _reader


def prep(fr, box, cv2):
    x0, y0, x1, y1 = [int(v) for v in box]
    h = y1 - y0; w = x1 - x0
    ty0 = y0 + int(0.10 * h); ty1 = y0 + int(0.58 * h)
    tx0 = x0 + int(0.06 * w); tx1 = x1 - int(0.06 * w)
    c = fr[max(0, ty0):ty1, max(0, tx0):tx1]
    if c.shape[0] < 14 or c.shape[1] < 9:
        return None
    c = cv2.convertScaleAbs(c, alpha=1.6, beta=16)
    c = cv2.resize(c, (c.shape[1] * 4, c.shape[0] * 4), interpolation=cv2.INTER_CUBIC)
    lab = cv2.cvtColor(c, cv2.COLOR_BGR2LAB)
    l, a, b = cv2.split(lab)
    l = cv2.createCLAHE(clipLimit=3.0, tileGridSize=(8, 8)).apply(l)
    return cv2.cvtColor(cv2.merge([l, a, b]), cv2.COLOR_LAB2BGR)


def ocr_digits(img):
    out = []
    H, W = img.shape[:2]
    for pts, s, conf in reader().readtext(img, allowlist="0123456789"):
        s = str(s).strip()
        if not s:
            continue
        xs = [p[0] for p in pts]; ys = [p[1] for p in pts]
        cx = (min(xs) + max(xs)) / 2 / W
        bh = (max(ys) - min(ys)) / H
        if conf >= 0.25 and bh >= 0.14 and 0.15 < cx < 0.85:
            out.append((s, float(conf)))
    return out


MAX_BOXES = 40


def run(clip):
    import cv2
    out_p = WORK / "identity" / f"{clip['id']}.json"
    if jload(out_p):
        print(f"[04] {clip['id']}: cached")
        return
    tr = jload(WORK / "tracks" / f"{clip['id']}.json")
    tm = jload(WORK / "teams" / f"{clip['id']}.json")
    if not (tr and tm):
        print(f"[04] {clip['id']}: prerequisites missing")
        return
    cand = [t for t in tr["tracks"] if tm["tracks"][str(t["k"])]["team"] == "A"]
    # widest boxes first: number most legible when player fills more pixels
    want = {}
    for t in cand:
        order = np.argsort([-(b[3] - b[1]) for b in t["boxes"]])[:MAX_BOXES]
        for j in order:
            want.setdefault(t["frames"][j], []).append((t["k"], t["boxes"][j]))
    reads = {t["k"]: [] for t in cand}
    cap = cv2.VideoCapture(str(video_path(clip)))
    for n, q in enumerate(sorted(want)):
        cap.set(cv2.CAP_PROP_POS_FRAMES, q)
        ok, fr = cap.read()
        if not ok:
            continue
        for k, box in want[q]:
            img = prep(fr, box, cv2)
            if img is not None:
                reads[k].extend(ocr_digits(img))
        if n and n % 100 == 0:
            print(f"    {clip['id']}: {n}/{len(want)} frames OCRed", flush=True)
    cap.release()
    res = {}
    brunell = []
    for k, rs in reads.items():
        w = {}
        for s, conf in rs:
            w[s] = w.get(s, 0.0) + conf
        best = max(w, key=w.get) if w else None
        # weight-based verdict: '37' must dominate; a clearly different
        # number excludes; single weak reads stay inconclusive
        w37 = w.get("37", 0.0) + 0.5 * w.get("3", 0.0) * 0 + 0.0
        tot = sum(w.values())
        if w37 >= 0.5 and w37 >= 0.5 * tot:
            verdict = "confirmed"
            brunell.append(k)
        elif best is not None and w[best] >= 1.0 and best not in ("37", "3", "7"):
            verdict = "excluded"
        else:
            verdict = "inconclusive"
        res[str(k)] = {"reads": [[s, round(c, 3)] for s, c in rs[:40]],
                       "best": best, "verdict": verdict}
    jdump({"tracks": res, "brunell_tracks": sorted(brunell)}, out_p)
    n_c = sum(1 for r in res.values() if r["verdict"] == "confirmed")
    n_e = sum(1 for r in res.values() if r["verdict"] == "excluded")
    print(f"[04] {clip['id']}: {len(res)} team-A tracks, {n_c} confirmed 37, {n_e} excluded")


if __name__ == "__main__":
    import sys
    ids = sys.argv[1:] or [c["id"] for c in CLIPS["clips"]]
    for cid in ids:
        run(next(c for c in CLIPS["clips"] if c["id"] == cid))
