"""Stage 07: box-prompted SAM 3 masks + burned overlay renders.

Performance-lab fast path: per-frame box-prompted Sam3TrackerModel from
sam3-hf (mask k belongs to prompted box k - identity-exact). Colors per the
store contract: Brunell amber #FFB454, teammates bone #EFE6D2, opponents
slate #7C8B96, refs/keepers dim. Overlay written via ffmpeg pipe; Brunell's
mask saved as 1-bit PNG per processed frame for the 3D/ball stages.

Windows come from work/maskplan.json: {clip: {"f0":..,"f1":..,"stride":..,
"brunell_track": k or [k,...]}}.
"""
import json
import subprocess
import sys

import numpy as np

sys.path.insert(0, ".")
from common import FFMPEG, PLAB, WORK, jdump, jload, video_path, clip_by_id  # noqa: E402

sys.path.insert(0, str(PLAB))
from pipeline.build_showcase import masks_for_boxes  # noqa: E402

# BGR
C_BRUNELL = (84, 180, 255)    # amber #FFB454
C_MATE = (210, 230, 239)      # bone #EFE6D2
C_OPP = (150, 139, 124)       # slate #7C8B96
C_DIM = (90, 90, 90)
A_MASK = 0.38
A_BRUNELL = 0.5


def run(cid):
    import cv2
    clip = clip_by_id(cid)
    plan = jload(WORK / "maskplan.json")[cid]
    tr = jload(WORK / "tracks" / f"{cid}.json")
    tm = jload(WORK / "teams" / f"{cid}.json")
    bruns = plan.get("brunell_track")
    bruns = set(bruns if isinstance(bruns, list) else [bruns] if bruns is not None else [])
    outdir = WORK / "masks" / cid
    outdir.mkdir(parents=True, exist_ok=True)
    out_mp4 = WORK / "masks" / f"{cid}_seg.mp4"
    f0, f1, stride = plan["f0"], plan["f1"], plan["stride"]
    fps_out = clip["fps"] / stride
    W, H = clip["wh"]
    enc = subprocess.Popen(
        [FFMPEG, "-v", "error", "-f", "rawvideo", "-pix_fmt", "bgr24",
         "-s", f"{W}x{H}", "-r", f"{fps_out:.4f}", "-i", "-",
         "-c:v", "libx264", "-crf", "21", "-preset", "veryfast",
         "-pix_fmt", "yuv420p", "-movflags", "+faststart",
         str(out_mp4) + ".part.mp4", "-y"],
        stdin=subprocess.PIPE)
    # frame -> [(k, box, color, is_brunell)]
    per_frame = {}
    for t in tr["tracks"]:
        team = tm["tracks"][str(t["k"])]["team"]
        for f, b in zip(t["frames"], t["boxes"]):
            if f0 <= f < f1 and (f - f0) % stride == 0:
                if t["k"] in bruns:
                    col, isb = C_BRUNELL, True
                elif team == "A":
                    col, isb = C_MATE, False
                elif team == "B":
                    col, isb = C_OPP, False
                elif team in ("gk", "ref"):
                    col, isb = C_DIM, False
                else:
                    continue
                per_frame.setdefault(f, []).append((t["k"], b, col, isb))
    cap = cv2.VideoCapture(str(video_path(clip)))
    cap.set(cv2.CAP_PROP_POS_FRAMES, f0)
    stats = {}
    import time
    t0 = time.time()
    n_done = 0
    for f in range(f0, f1):
        ok, fr = cap.read()
        if not ok:
            break
        if (f - f0) % stride:
            continue
        items = per_frame.get(f, [])
        out = fr.copy()
        if items:
            rgb = cv2.cvtColor(fr, cv2.COLOR_BGR2RGB)
            boxes = [it[1] for it in items]
            try:
                masks = masks_for_boxes(rgb, boxes)
            except Exception as e:
                print(f"  frame {f}: {type(e).__name__} {e}", flush=True)
                masks = np.zeros((len(boxes), H, W), bool)
            overlay = out.astype(np.float32)
            for (k, b, col, isb), m in zip(items, masks):
                a = A_BRUNELL if isb else A_MASK
                colv = np.array(col, np.float32)
                overlay[m] = overlay[m] * (1 - a) + colv * a
                edge = cv2.dilate(m.astype(np.uint8), np.ones((3, 3), np.uint8)) - m
                overlay[edge > 0] = (255, 255, 255) if isb else (200, 200, 200)
                if isb:
                    cv2.imwrite(str(outdir / f"b{f:05d}.png"),
                                (m * 255).astype(np.uint8))
                    stats[str(f)] = int(m.sum())
            out = overlay.astype(np.uint8)
        enc.stdin.write(out.tobytes())
        n_done += 1
        if n_done % 25 == 0:
            print(f"  {cid}: {n_done} frames {(time.time()-t0)/n_done:.2f}s/f",
                  flush=True)
    cap.release()
    enc.stdin.close()
    enc.wait()
    import os
    os.replace(str(out_mp4) + ".part.mp4", out_mp4)
    jdump({"plan": plan, "brunell_mask_px": stats}, WORK / "masks" / f"{cid}_stats.json")
    print(f"[07] {cid}: {n_done} frames -> {out_mp4}")


if __name__ == "__main__":
    for cid in sys.argv[1:]:
        run(cid)
