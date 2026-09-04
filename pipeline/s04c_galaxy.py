import sys
import cv2
import numpy as np
sys.path.insert(0, ".")
from common import WORK, jload, jdump, video_path, clip_by_id
import easyocr
reader = easyocr.Reader(["en"], gpu=False, verbose=False)
tr = jload(WORK/"tracks"/"galaxy-debut.json")
tm = jload(WORK/"teams"/"galaxy-debut.json")
cap = cv2.VideoCapture(str(video_path(clip_by_id("galaxy-debut"))))
cand = [t for t in tr["tracks"] if tm["tracks"][str(t["k"])]["team"] == "A" and len(t["frames"]) >= 8]
print(len(cand), "navy tracks", flush=True)
votes = {}
for n, t in enumerate(cand):
    hs = [b[3]-b[1] for b in t["boxes"]]
    order = np.argsort(hs)[::-1][:14]
    for f, j in sorted((t["frames"][j], j) for j in order):
        b = t["boxes"][j]
        cap.set(cv2.CAP_PROP_POS_FRAMES, f)
        ok, fr = cap.read()
        if not ok: continue
        x0,y0,x1,y1 = [int(v) for v in b]
        h = y1-y0
        c = fr[max(0,y0+int(0.06*h)):y0+int(0.62*h), max(0,x0-2):min(1024,x1+2)]
        if c.shape[0] < 10 or c.shape[1] < 7: continue
        c = cv2.convertScaleAbs(c, alpha=1.8, beta=25)
        c = cv2.resize(c, (c.shape[1]*6, c.shape[0]*6), interpolation=cv2.INTER_CUBIC)
        lab = cv2.cvtColor(c, cv2.COLOR_BGR2LAB); l,a,bb = cv2.split(lab)
        l = cv2.createCLAHE(clipLimit=3.0, tileGridSize=(8,8)).apply(l)
        c = cv2.cvtColor(cv2.merge([l,a,bb]), cv2.COLOR_LAB2BGR)
        for pts, s, conf in reader.readtext(c, allowlist="0123456789"):
            s = str(s).strip()
            if s and conf >= 0.3:
                votes.setdefault(str(t["k"]), {}).setdefault(s, 0.0)
                votes[str(t["k"])][s] = round(votes[str(t["k"])][s] + conf, 3)
    if n % 20 == 0: print(f"{n}/{len(cand)}", flush=True)
cap.release()
jdump(votes, WORK/"identity"/"galaxy-targeted.json")
for k, v in votes.items():
    print(k, max(v, key=v.get), dict(sorted(v.items(), key=lambda x:-x[1])[:4]))
