"""Stage 01: shot-boundary detection per clip.

The footage is a phone/screen recording of broadcast video, so both broadcast
cuts and player-scrub jumps appear as hard content changes. HSV-histogram
correlation between consecutive frames finds them; segments shorter than 1 s
are kept but flagged (they are usually scrub transitions).

Output: work/cuts/<clip>.json  {"cuts":[frame,...], "segments":[{f0,f1,frames,seconds,flag}]}
"""
import numpy as np

from common import CLIPS, WORK, frames_of, jdump, jload, video_path


def hist_of(fr, cv2):
    small = cv2.resize(fr, (256, 144))
    hsv = cv2.cvtColor(small, cv2.COLOR_BGR2HSV)
    h = cv2.calcHist([hsv], [0, 1], None, [30, 16], [0, 180, 0, 256])
    cv2.normalize(h, h)
    return h


def run(clip):
    import cv2
    out = WORK / "cuts" / f"{clip['id']}.json"
    if jload(out):
        print(f"[01] {clip['id']}: cached")
        return
    prev = None
    cuts = []
    n = 0
    for i, fr in frames_of(video_path(clip)):
        h = hist_of(fr, cv2)
        if prev is not None:
            corr = cv2.compareHist(prev, h, cv2.HISTCMP_CORREL)
            if corr < 0.55:
                cuts.append(i)
        prev = h
        n = i + 1
    segs = []
    bounds = [0] + cuts + [n]
    for a, b in zip(bounds[:-1], bounds[1:]):
        if b - a <= 0:
            continue
        segs.append({"f0": a, "f1": b, "frames": b - a,
                     "seconds": round((b - a) / clip["fps"], 2),
                     "flag": "short" if (b - a) / clip["fps"] < 1.0 else None})
    jdump({"cuts": cuts, "segments": segs}, out)
    print(f"[01] {clip['id']}: {len(cuts)} cuts, {len(segs)} segments")


if __name__ == "__main__":
    for c in CLIPS["clips"]:
        run(c)
