"""Stage 06: field-coordinate kinematics per track (Performance Lab method).

Foot point = bottom-center of each box -> world via per-frame homography.
Per continuous segment (gap > 0.5 s splits, >= 1.2 s kept):
  positions: Butterworth 4th order 1.5 Hz  -> velocity (np.gradient)
  speed:     Butterworth 2nd order 2.0 Hz  -> acceleration
  filter edges trimmed 0.4 s. Thresholds: HSR 5.5, sprint 7.0 m/s;
  accel events >= 2.0, decel <= -2.5 m/s^2 held 0.4 s with >= 1.0 m/s dv.
Noise floor: apparent world speed of the two goal-post bases (or pitch
corners) under the same chained homographies - reported, not hidden.

Output: work/kin/<clip>.json {tracks: {k: {segs: [...], dist_m, v_max, ...}},
  noise: {...}}   Only frames with calibration are used.
"""
import numpy as np
from scipy.signal import butter, filtfilt

from common import CLIPS, STRIDE, WORK, jdump, jload

GAP_S = 0.6
MIN_SEG_S = 1.2
EDGE_S = 0.4
HSR, SPRINT = 5.5, 7.0
ACC_EV, DEC_EV = 2.0, -2.5
HOLD_S = 0.4
MIN_DV = 1.0
ZONES = [("walk", 0, 2), ("jog", 2, 4), ("run", 4, 5.5),
         ("hsr", 5.5, 7.0), ("sprint", 7.0, 99)]
VMAX_CAP = 9.5   # m/s; anything above is calibration/track error, rejected


def world_of(box, Hinv):
    foot = np.array([(box[0] + box[2]) / 2.0, box[3], 1.0])
    w = Hinv @ foot
    return w[:2] / w[2]


def efforts(t, x, thr, above, v=None):
    out = []
    on = None
    for i in range(len(x)):
        ok = (x[i] >= thr) if above else (x[i] <= thr)
        if ok and np.isfinite(x[i]):
            if on is None:
                on = i
        else:
            if on is not None and t[i - 1] - t[on] >= HOLD_S:
                if v is None or abs(v[i - 1] - v[on]) >= MIN_DV:
                    out.append((t[on], t[i - 1]))
            on = None
    if on is not None and t[-1] - t[on] >= HOLD_S:
        if v is None or abs(v[-1] - v[on]) >= MIN_DV:
            out.append((t[on], t[-1]))
    return out


def analyze_track(frames, boxes, cal, fps, src_fps):
    """returns segments of (t, xy) -> kinematic series + aggregates"""
    pts = []
    for f, b in zip(frames, boxes):
        Hrow = cal["frames"].get(str(f))
        if Hrow is None:
            continue
        H = np.array(Hrow).reshape(3, 3)
        try:
            w = world_of(b, np.linalg.inv(H))
        except np.linalg.LinAlgError:
            continue
        if -8 <= w[0] <= 113 and -8 <= w[1] <= 76:
            pts.append((f / src_fps, float(w[0]), float(w[1])))
    if len(pts) < 5:
        return None
    pts = np.array(pts)
    t, xy = pts[:, 0], pts[:, 1:]
    segs = []
    cut = np.where(np.diff(t) > GAP_S)[0]
    bounds = [0] + (cut + 1).tolist() + [len(t)]
    fs = fps
    b_pos = butter(4, min(1.5 / (fs / 2), 0.9), "low")
    b_acc = butter(2, min(2.0 / (fs / 2), 0.95), "low")
    agg = {"dist_m": 0.0, "zones_m": {z[0]: 0.0 for z in ZONES},
           "obs_s": 0.0, "v_all": [], "a_all": [],
           "sprints": [], "hsr_runs": [], "accels": [], "decels": [],
           "series": []}
    for a, b in zip(bounds[:-1], bounds[1:]):
        if b - a < max(5, int(MIN_SEG_S * fs)):
            continue
        ts, ps = t[a:b], xy[a:b]
        # resample to uniform grid (chained frames may skip)
        tg = np.arange(ts[0], ts[-1], 1.0 / fs)
        if len(tg) < max(5, int(MIN_SEG_S * fs)):
            continue
        px = np.interp(tg, ts, ps[:, 0])
        py = np.interp(tg, ts, ps[:, 1])
        if len(tg) > 15:
            px = filtfilt(*b_pos, px)
            py = filtfilt(*b_pos, py)
        vel = np.stack([np.gradient(px, tg), np.gradient(py, tg)], 1)
        spd = np.linalg.norm(vel, axis=1)
        acc = np.gradient(filtfilt(*b_acc, spd) if len(tg) > 9 else spd, tg)
        edge = int(EDGE_S * fs)
        if edge and len(tg) > 2 * edge:
            spd_v = spd.copy(); spd_v[:edge] = np.nan; spd_v[-edge:] = np.nan
            acc_v = acc.copy(); acc_v[:edge] = np.nan; acc_v[-edge:] = np.nan
        else:
            spd_v, acc_v = spd, acc
        ok = np.isfinite(spd_v) & (spd_v < VMAX_CAP)
        step = np.linalg.norm(np.diff(np.stack([px, py], 1), axis=0), axis=1)
        agg["dist_m"] += float(np.sum(step[ok[:-1] & ok[1:]] if len(ok) > 1 else 0))
        for name, lo, hi in ZONES:
            m = ok & (spd_v >= lo) & (spd_v < hi)
            agg["zones_m"][name] += float(np.sum(spd_v[m] / fs))
        agg["obs_s"] += float(tg[-1] - tg[0])
        agg["v_all"].extend(spd_v[ok].tolist())
        agg["a_all"].extend(acc_v[np.isfinite(acc_v) & ok].tolist())
        agg["sprints"] += efforts(tg, np.where(ok, spd_v, np.nan), SPRINT, True)
        agg["hsr_runs"] += efforts(tg, np.where(ok, spd_v, np.nan), HSR, True)
        agg["accels"] += efforts(tg, np.where(ok, acc_v, np.nan), ACC_EV, True, v=spd)
        agg["decels"] += efforts(tg, np.where(ok, acc_v, np.nan), DEC_EV, False, v=spd)
        agg["series"].append({
            "t0": round(float(tg[0]), 3), "fs": fs,
            "x": [round(float(v), 2) for v in px],
            "y": [round(float(v), 2) for v in py],
            "v": [None if not np.isfinite(v) else round(float(v), 2) for v in spd_v],
            "a": [None if not np.isfinite(v) else round(float(v), 2) for v in acc_v]})
    if not agg["v_all"]:
        return None
    v = np.array(agg["v_all"]); aa = np.array(agg["a_all"]) if agg["a_all"] else np.array([np.nan])
    out = {"obs_s": round(agg["obs_s"], 2), "dist_m": round(agg["dist_m"], 1),
           "zones_m": {k: round(vv, 1) for k, vv in agg["zones_m"].items()},
           "v_max": round(float(np.percentile(v, 99.5)), 2),
           "v_p95": round(float(np.percentile(v, 95)), 2),
           "v_mean": round(float(np.mean(v)), 2),
           "a_peak": round(float(np.nanpercentile(aa, 99.5)), 2) if len(aa) else None,
           "d_peak": round(float(np.nanpercentile(aa, 0.5)), 2) if len(aa) else None,
           "n_sprints": len(agg["sprints"]), "n_hsr": len(agg["hsr_runs"]),
           "n_accels": len(agg["accels"]), "n_decels": len(agg["decels"]),
           "sprints": [[round(a, 2), round(b, 2)] for a, b in agg["sprints"]],
           "accel_events": [[round(a, 2), round(b, 2)] for a, b in agg["accels"]],
           "decel_events": [[round(a, 2), round(b, 2)] for a, b in agg["decels"]],
           "series": agg["series"]}
    return out


def noise_floor(cal, src_fps, stride):
    """apparent speed of static world points under chained homographies"""
    marks = [(105.0, 30.34), (105.0, 37.66), (88.5, 34.0), (52.5, 34.0),
             (0.0, 30.34), (0.0, 37.66), (16.5, 34.0)]
    frames = sorted(int(k) for k in cal["frames"])
    if len(frames) < 10:
        return None
    speeds = []
    for wx, wy in marks:
        prev = None
        for f in frames:
            H = np.array(cal["frames"][str(f)]).reshape(3, 3)
            p = H @ np.array([wx, wy, 1.0])
            if abs(p[2]) < 1e-9:
                continue
            img = p[:2] / p[2]
            if not (0 <= img[0] < 1024 and 0 <= img[1] < 576):
                prev = None
                continue
            # this mark is visible; its world position is fixed, so any
            # apparent motion of the IMAGE point back-projected through the
            # NEXT frame's H measures chaining drift
            if prev is not None and f - prev[0] == stride:
                Hp = np.array(cal["frames"][str(prev[0])]).reshape(3, 3)
                w2 = np.linalg.inv(Hp) @ np.array([*img, 1.0])
                w2 = w2[:2] / w2[2]
                dt = stride / src_fps
                speeds.append(float(np.hypot(w2[0] - wx, w2[1] - wy)) / dt)
            prev = (f, img)
    if not speeds:
        return None
    s = np.array(speeds)
    return {"n": len(s), "rms_ms": round(float(np.sqrt(np.mean(s ** 2))), 2),
            "p95_ms": round(float(np.percentile(s, 95)), 2)}


def run(clip):
    out_p = WORK / "kin" / f"{clip['id']}.json"
    tr = jload(WORK / "tracks" / f"{clip['id']}.json")
    cal = jload(WORK / "calib" / f"H_{clip['id']}.json")
    if not (tr and cal):
        print(f"[06] {clip['id']}: missing tracks or calibration")
        return
    stride = STRIDE[clip["id"]]
    fps = clip["fps"] / stride
    res = {}
    for t in tr["tracks"]:
        r = analyze_track(t["frames"], t["boxes"], cal, fps, clip["fps"])
        if r:
            res[str(t["k"])] = r
    noise = noise_floor(cal, clip["fps"], stride)
    jdump({"fps": fps, "tracks": res, "noise": noise}, out_p)
    print(f"[06] {clip['id']}: {len(res)} tracks with kinematics; noise={noise}")


if __name__ == "__main__":
    import sys
    for cid in sys.argv[1:] or [c["id"] for c in CLIPS["clips"]]:
        run(next(c for c in CLIPS["clips"] if c["id"] == cid))
