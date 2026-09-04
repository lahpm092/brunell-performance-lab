"""Stage 09: ball trajectory in kick windows via SAM 3.1 (MLX) concept
segmentation, with a motion-blob fallback. Fight-lab loader pattern.

Output: work/ball/<clip>.json {"track": {frame: [x_m, y_m, z_est]},
  "img": {frame: [px, py, r_px]}, "method": ...}
World position: ray through the pixel intersected with the ground plane
(z from simple ballistic interpolation between ground contacts is left to
the kick-fit stage; here z=0.11 for rolling/near-ground detections).

Windows: work/ballplan.json {clip: {"f0":..,"f1":..,"stride":..}}
"""
import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, ".")
from common import FLAB, WORK, jdump, jload, video_path, clip_by_id  # noqa: E402

_sam = None


def sam31():
    global _sam
    if _sam is None:
        import mlx.core as mx
        from mlx_vlm.models.sam3.generate import Sam3Predictor
        from mlx_vlm.models.sam3_1.generate import (_detect_with_backbone,
                                                    _get_backbone_features)
        from mlx_vlm.models.sam3_1.processing_sam3_1 import Sam31Processor
        from mlx_vlm.utils import load_model
        mdir = FLAB / "work" / "models" / "sam3.1-4bit"
        if not (mdir / "config.json").exists():
            mdir = FLAB / "work" / "models" / "sam3.1-bf16"
        model = load_model(mdir)
        processor = Sam31Processor.from_pretrained(str(mdir))
        processor.image_size = 1008
        predictor = Sam3Predictor(model, processor, score_threshold=0.10)
        _sam = {"mx": mx, "model": model, "processor": processor,
                "predictor": predictor, "backbone": _get_backbone_features,
                "detect": _detect_with_backbone}
        print(f"loaded SAM 3.1 from {mdir}", flush=True)
    return _sam


def detect_ball(sam, rgb):
    """largest-score small round 'ball' instance; (cx, cy, r) or None"""
    from PIL import Image
    H, W = rgb.shape[:2]
    inputs = sam["processor"].preprocess_image(Image.fromarray(rgb))
    feats = sam["backbone"](sam["model"], sam["mx"].array(inputs["pixel_values"]))
    res = sam["detect"](sam["predictor"], feats, ["ball"], (W, H), 0.08)
    best = None
    for q in range(len(res.scores)):
        m = np.asarray(res.masks[q], bool)
        if m.shape != (H, W):
            import cv2
            m = cv2.resize(m.astype(np.uint8), (W, H),
                           interpolation=cv2.INTER_NEAREST).astype(bool)
        area = int(m.sum())
        if not (6 <= area <= 900):     # a ball at this scale is 3-30 px wide
            continue
        ys, xs = np.nonzero(m)
        w_, h_ = xs.max() - xs.min() + 1, ys.max() - ys.min() + 1
        if max(w_, h_) > 3.0 * min(w_, h_):
            continue                    # not round
        score = float(res.scores[q])
        if best is None or score > best[0]:
            best = (score, float(xs.mean()), float(ys.mean()),
                    float(max(w_, h_)) / 2)
    return None if best is None else best[1:]


def run(cid):
    import cv2
    clip = clip_by_id(cid)
    plan = jload(WORK / "ballplan.json")[cid]
    cal = jload(WORK / "calib" / f"H_{cid}.json")
    sam = sam31()
    cap = cv2.VideoCapture(str(video_path(clip)))
    cap.set(cv2.CAP_PROP_POS_FRAMES, plan["f0"])
    img_track, wrl_track = {}, {}
    import time
    t0 = time.time()
    n = 0
    for f in range(plan["f0"], plan["f1"]):
        ok, fr = cap.read()
        if not ok:
            break
        if (f - plan["f0"]) % plan.get("stride", 2):
            continue
        rgb = cv2.cvtColor(fr, cv2.COLOR_BGR2RGB)
        try:
            hit = detect_ball(sam, rgb)
        except Exception as e:
            print(f"  frame {f}: {type(e).__name__} {e}", flush=True)
            hit = None
        n += 1
        if hit is None:
            continue
        cx, cy, r = hit
        img_track[str(f)] = [round(cx, 1), round(cy, 1), round(r, 1)]
        Hrow = cal["frames"].get(str(f))
        if Hrow is not None:
            H = np.array(Hrow).reshape(3, 3)
            try:
                w = np.linalg.inv(H) @ np.array([cx, cy, 1.0])
                w = w[:2] / w[2]
                if -5 <= w[0] <= 110 and -5 <= w[1] <= 73:
                    wrl_track[str(f)] = [round(float(w[0]), 2),
                                         round(float(w[1]), 2), 0.11]
            except np.linalg.LinAlgError:
                pass
        if n % 25 == 0:
            print(f"  {cid}: {n} frames {(time.time()-t0)/n:.2f}s/f "
                  f"({len(img_track)} hits)", flush=True)
    cap.release()
    jdump({"track": wrl_track, "img": img_track,
           "method": "SAM 3.1 concept 'ball' (MLX); ground-plane backprojection; "
                     "z=0.11 (airborne heights handled by the kick ballistic fit)"},
          WORK / "ball" / f"{cid}.json")
    print(f"[09] {cid}: {len(img_track)} ball detections / {n} frames")


if __name__ == "__main__":
    for cid in sys.argv[1:]:
        run(cid)
