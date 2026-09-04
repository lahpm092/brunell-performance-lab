"""Stage 08: SAM 3D Body on Brunell tracks -> skel3d JSON (24-joint schema).

Performance-lab estimator (MPS monkeypatches included in the vendored fork).
Small bodies: crop around the box with padding, night gain, 2x upscale when
box height < 110 px (the estimator wants >= ~70 px of body). Outputs the
exact skel3d schema the family web viewer consumes (mm ints, root-centred,
y-down, nulls preserved) plus the biomech npz cache.

Windows: work/poseplan.json {name: {clip, track, f0, f1, stride}}
"""
import sys
import time

import numpy as np

sys.path.insert(0, ".")
from common import PLAB, WORK, STORE, jdump, jload, video_path, clip_by_id  # noqa: E402

sys.path.insert(0, str(PLAB))
from pipeline import skelclean  # noqa: E402
from pipeline.build_biomech3d import estimator, fit_ground  # noqa: E402
from pipeline.build_showcase import MHR_BONES, MHR_IDX, MHR_NAMES, L_HIP, R_HIP  # noqa: E402


def run(name):
    import cv2
    plan = jload(WORK / "poseplan.json")[name]
    clip = clip_by_id(plan["clip"])
    tr = jload(WORK / "tracks" / f"{plan['clip']}.json")
    t = next(t for t in tr["tracks"] if t["k"] == plan["track"])
    fmap = dict(zip(t["frames"], t["boxes"]))
    frames = [f for f in t["frames"]
              if plan["f0"] <= f < plan["f1"] and (f - plan["f0"]) % plan.get("stride", 1) == 0]
    if not frames:
        print(f"[08] {name}: no frames")
        return
    est = estimator()
    cap = cv2.VideoCapture(str(video_path(clip)))
    K3s, K2s, CTs, Ts, oks = [], [], [], [], []
    t0 = time.time()
    for n, f in enumerate(frames):
        cap.set(cv2.CAP_PROP_POS_FRAMES, f)
        ok, fr = cap.read()
        if not ok:
            K3s.append(np.zeros((70, 3), np.float32)); K2s.append(np.zeros((70, 2), np.float32))
            CTs.append(np.zeros(3, np.float32)); Ts.append(f / clip["fps"]); oks.append(False)
            continue
        x0, y0, x1, y1 = fmap[f]
        bw, bh = x1 - x0, y1 - y0
        cx0 = int(max(0, x0 - 0.6 * bw)); cy0 = int(max(0, y0 - 0.25 * bh))
        cx1 = int(min(fr.shape[1], x1 + 0.6 * bw)); cy1 = int(min(fr.shape[0], y1 + 0.2 * bh))
        crop = fr[cy0:cy1, cx0:cx1]
        if not crop.size or crop.shape[0] < 30:
            K3s.append(np.zeros((70, 3), np.float32)); K2s.append(np.zeros((70, 2), np.float32))
            CTs.append(np.zeros(3, np.float32)); Ts.append(f / clip["fps"]); oks.append(False)
            continue
        crop = cv2.convertScaleAbs(crop, alpha=1.5, beta=14)
        scale = 1.0
        if bh < 110:
            scale = 2.0
            crop = cv2.resize(crop, (crop.shape[1] * 2, crop.shape[0] * 2),
                              interpolation=cv2.INTER_CUBIC)
        bic = np.array([(x0 - cx0) * scale, (y0 - cy0) * scale,
                        (x1 - cx0) * scale, (y1 - cy0) * scale], np.float32)
        rgb = cv2.cvtColor(crop, cv2.COLOR_BGR2RGB)
        try:
            out = est.process_one_image(rgb, bboxes=bic.reshape(1, 4),
                                        inference_type="body")
        except Exception as e:
            print(f"  frame {f}: {type(e).__name__} {e}", flush=True)
            out = []
        if out:
            o = out[0]
            K3s.append(o["pred_keypoints_3d"][:70].astype(np.float32))
            K2s.append((o["pred_keypoints_2d"][:70].astype(np.float32) / scale
                        + np.array([cx0, cy0], np.float32)))
            CTs.append(o["pred_cam_t"].astype(np.float32))
            oks.append(True)
        else:
            K3s.append(np.zeros((70, 3), np.float32)); K2s.append(np.zeros((70, 2), np.float32))
            CTs.append(np.zeros(3, np.float32)); oks.append(False)
        Ts.append(f / clip["fps"])
        if (n + 1) % 25 == 0:
            print(f"  {name}: {n+1}/{len(frames)} {(time.time()-t0)/(n+1):.2f}s/f",
                  flush=True)
    cap.release()
    K3 = np.stack(K3s); K2 = np.stack(K2s); CT = np.stack(CTs)
    T = np.array(Ts); okm = np.array(oks)
    cdir = WORK / "pose3d"
    cdir.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(cdir / f"{name}.npz", K3=K3, K2=K2, CT=CT, T=T, ok=okm)
    fps_eff = clip["fps"] / plan.get("stride", 1)
    K3o, oko, rep = skelclean.clean3d(K3, okm, fps_eff)
    feet = []
    for i in range(len(frames)):
        if okm[i]:
            for j in (15, 17, 18, 20):   # l_toe, l_heel, r_toe, r_heel
                feet.append(K3[i, j] + CT[i])
    ground = fit_ground(feet)
    frames_out = []
    for i in range(len(frames)):
        hips = K3o[i, [L_HIP, R_HIP]]
        if not oko[i] or not np.isfinite(hips).all():
            frames_out.append(None)
            continue
        root = hips.mean(axis=0)
        row = []
        for j in MHR_IDX:
            v = K3o[i, j]
            if np.isfinite(v).all():
                mm = np.round((v - root) * 1000).astype(int)
                if np.abs(mm).max() >= 3000:
                    row.append(None)
                else:
                    row.append([int(mm[0]), int(mm[1]), int(mm[2])])
            else:
                row.append(None)
        frames_out.append(row)
    g = None
    if ground is not None:
        g = {"n": [round(float(v), 4) for v in ground["n"]],
             "p0": [round(float(v), 4) for v in ground["p0"]],
             "inlier_frac": ground["inlier_frac"]}
    out = {"name": name, "clip": plan["clip"], "track": plan["track"],
           "fps": fps_eff, "t0_clip": round(frames[0] / clip["fps"], 3),
           "n": len(frames_out), "names": MHR_NAMES, "bones": MHR_BONES,
           "frames": frames_out, "ground": g,
           "clean": {k: (round(v, 2) if isinstance(v, float) else v)
                     for k, v in rep.items()},
           "source": "SAM 3D Body (MHR rig) monocular 3D; depth is model-inferred"}
    sdir = STORE / "skel3d"
    sdir.mkdir(parents=True, exist_ok=True)
    jdump(out, sdir / f"{name}.json")
    n_ok = int(oko.sum())
    print(f"[08] {name}: {n_ok}/{len(frames_out)} frames kept, "
          f"ground={g}, body_scale={rep.get('body_scale_m')}")


if __name__ == "__main__":
    for name in sys.argv[1:]:
        run(name)
