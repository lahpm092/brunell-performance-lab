"""Fit the shot from measured ball world-track: release speed + direction."""
import sys
import numpy as np
sys.path.insert(0, ".")
from common import WORK, jload, jdump

d = jload(WORK / "ball" / "skc-broadcast.json")
trk = {int(k): v for k, v in d["track"].items()}
fs = sorted(trk)
print(f"{len(fs)} world points, frames {fs[0]}-{fs[-1]}")
# the strike is ~frame 314; take the post-strike flight (314..326) before net
shot = [(f, trk[f]) for f in fs if 312 <= f <= 328]
if len(shot) >= 4:
    t = np.array([f / 30.0 for f, _ in shot])
    xy = np.array([[p[0], p[1]] for _, p in shot])
    # linear fit vx, vy over the flight
    A = np.stack([t - t[0], np.ones_like(t)], 1)
    vx, x0 = np.linalg.lstsq(A, xy[:, 0], rcond=None)[0]
    vy, y0 = np.linalg.lstsq(A, xy[:, 1], rcond=None)[0]
    sp = float(np.hypot(vx, vy))
    print(f"shot ground-plane speed: {sp:.1f} m/s  dir=({vx/sp:.3f},{vy/sp:.3f})")
    print("start:", xy[0].round(1), "end:", xy[-1].round(1))
    jdump({"shot": {"speed_ms": round(sp, 1),
                    "dir2d": [round(vx / sp, 3), round(vy / sp, 3)],
                    "n_pts": len(shot),
                    "note": "ground-plane projection of a rising ball reads slightly fast; z-component not separable from a monocular ground homography"}},
          WORK / "ball" / "skc-fit.json")
# cutback fit (frames 286-312)
cut = [(f, trk[f]) for f in fs if 284 <= f <= 310]
if len(cut) >= 4:
    t = np.array([f / 30.0 for f, _ in cut])
    xy = np.array([[p[0], p[1]] for _, p in cut])
    A = np.stack([t - t[0], np.ones_like(t)], 1)
    vx = np.linalg.lstsq(A, xy[:, 0], rcond=None)[0][0]
    vy = np.linalg.lstsq(A, xy[:, 1], rcond=None)[0][0]
    print(f"cutback speed: {np.hypot(vx,vy):.1f} m/s")
