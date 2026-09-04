"""Stage 03: kit-color team classification per track (pixel fractions).

A small far player's torso crop is mostly grass; a median HSV reads green
regardless of kit. Robust statistic: per-pixel palette fractions (grass
excluded), voted across samples. A track that fits no palette stays "other".

Output: work/teams/<clip>.json {"tracks": {k: {"team": .., "frac": .., "n_samp": n}}}
"""
import numpy as np

from common import CLIPS, WORK, jdump, jload, video_path


def palettes_for(cid):
    # (name, fn(h,s,v) -> bool mask) evaluated per pixel; first-match priority
    if cid in ("skc-app", "skc-broadcast"):
        # the filmed monitor casts everything green; navy vs mint separates on
        # brightness structure, not hue (navy torso v<=140, mint v>=165)
        return [
            ("ref", lambda h, s, v: (24 <= h) & (h <= 33) & (s >= 130) & (v >= 170)),
            ("gk",  lambda h, s, v: (h >= 150) & (s >= 60) & (v >= 120)),
            ("B",   lambda h, s, v: (v <= 140) & (s >= 30)),
            ("A",   lambda h, s, v: (33 <= h) & (h <= 60) & (s >= 45) & (v >= 165)),
        ]
    if cid == "galaxy-debut":
        return [
            ("gk",  lambda h, s, v: (95 <= h) & (h <= 118) & (s >= 40) & (v >= 140)),
            ("ref", lambda h, s, v: (24 <= h) & (h <= 40) & (s >= 140) & (v >= 180)),
            ("A",   lambda h, s, v: (100 <= h) & (h <= 155) & (v <= 115)),
            ("B",   lambda h, s, v: (s <= 60) & (v >= 150)),
        ]
    if cid == "tac-vcfc":
        return [
            ("ref", lambda h, s, v: ((h <= 12) | (h >= 160)) & (s >= 110) & (v >= 110)),
            ("A",   lambda h, s, v: (95 <= h) & (h <= 140) & (s >= 25) & (v <= 140)),
            ("B",   lambda h, s, v: (s <= 60) & (v >= 135)),
        ]
    if cid == "tac-por":
        return [
            ("ref", lambda h, s, v: ((h <= 12) | (h >= 165)) & (s >= 85) & (v >= 110)),
            ("gk",  lambda h, s, v: (95 <= h) & (h <= 115) & (s >= 30) & (v >= 150)),
            ("A",   lambda h, s, v: (8 <= h) & (h <= 32) & (s >= 25) & (v >= 115)),
            ("B",   lambda h, s, v: ((85 <= h) & (h <= 175) & (v <= 125)) | (v <= 80)),
        ]
    raise KeyError(cid)


def grass_pix(h, s, v):
    return (33 <= h) & (h <= 62) & (v < 150) & (s >= 60)


def torso_fracs(fr, box, pals, cv2):
    x0, y0, x1, y1 = [int(q) for q in box]
    h_ = y1 - y0; w_ = x1 - x0
    if h_ < 14 or w_ < 6:
        return None
    ty0 = y0 + int(0.10 * h_); ty1 = y0 + int(0.55 * h_)
    tx0 = x0 + int(0.12 * w_); tx1 = x1 - int(0.12 * w_)
    crop = fr[max(0, ty0):ty1, max(0, tx0):tx1]
    if crop.size < 60:
        return None
    hsv = cv2.cvtColor(crop, cv2.COLOR_BGR2HSV).reshape(-1, 3).astype(np.float32)
    h, s, v = hsv[:, 0], hsv[:, 1], hsv[:, 2]
    keep = ~grass_pix(h, s, v)
    if keep.sum() < 25:
        return None
    h, s, v = h[keep], s[keep], v[keep]
    out = {}
    for name, fn in pals:
        out[name] = float(fn(h, s, v).mean())
    return out


def run(clip):
    import cv2
    out_p = WORK / "teams" / f"{clip['id']}.json"
    if jload(out_p):
        print(f"[03] {clip['id']}: cached")
        return
    tr = jload(WORK / "tracks" / f"{clip['id']}.json")
    if not tr:
        print(f"[03] {clip['id']}: no tracks yet")
        return
    pals = palettes_for(clip["id"])
    want = {}
    for t in tr["tracks"]:
        idxs = t["frames"][:: max(1, len(t["frames"]) // 12)][:12]
        for q in idxs:
            want.setdefault(q, []).append((t["k"], t["boxes"][t["frames"].index(q)]))
    acc = {t["k"]: [] for t in tr["tracks"]}
    cap = cv2.VideoCapture(str(video_path(clip)))
    for q in sorted(want):
        cap.set(cv2.CAP_PROP_POS_FRAMES, q)
        ok, fr = cap.read()
        if not ok:
            continue
        for k, box in want[q]:
            fr_ = torso_fracs(fr, box, pals, cv2)
            if fr_ is not None:
                acc[k].append(fr_)
    cap.release()
    res = {}
    for k, rows in acc.items():
        if not rows:
            res[str(k)] = {"team": "other", "frac": None, "n_samp": 0}
            continue
        mean = {name: float(np.mean([r[name] for r in rows])) for name in rows[0]}
        best = max(mean, key=mean.get)
        team = best if mean[best] >= 0.22 else "other"
        res[str(k)] = {"team": team,
                       "frac": {n: round(v, 3) for n, v in mean.items()},
                       "n_samp": len(rows)}
    jdump({"tracks": res}, out_p)
    from collections import Counter
    print(f"[03] {clip['id']}: {Counter(r['team'] for r in res.values())}")


if __name__ == "__main__":
    import sys
    ids = sys.argv[1:] or [c["id"] for c in CLIPS["clips"]]
    for cid in ids:
        run(next(c for c in CLIPS["clips"] if c["id"] == cid))
