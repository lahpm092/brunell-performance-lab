"""Stage 12: store/metrics.json + store/brunell.json (the investor numbers).

Methodology (Performance Lab): filtered kinematics with measured noise floors;
every metric carries provenance; a value that cannot be measured is null with
a why. In-play windows exclude celebrations and dead time. Cohorts: all
tracked players with >= 3 s of calibrated observation, split by team letter.
"""
import sys

import numpy as np

sys.path.insert(0, ".")
from common import CLIPS, STORE, WORK, jdump, jload  # noqa: E402

NOISE = {"v_rms": 0.26, "v_p95": 0.44, "a_rms": 0.52, "a_p99": 1.35,
         "basis": "static-pitch-mark drift through the identical filter chain"}
A_CAP = 9.5   # |m/s^2| beyond this is calibration/track error, rejected

# in-play windows (clip seconds); outside = dead ball / celebration / replay
INPLAY = {"skc-broadcast": [[0.0, 12.2]],
          "skc-app": [[0.0, 12.0]],
          "tac-por": None, "tac-vcfc": None, "galaxy-debut": None}

BRUNELL_TRACKS = {"skc-broadcast": 52, "skc-app": 65}


def windowed(track_kin, spans):
    """re-aggregate a kin track's series inside the given time spans"""
    v_all, a_all, dist = [], [], 0.0
    zones = {"walk": 0.0, "jog": 0.0, "run": 0.0, "hsr": 0.0, "sprint": 0.0}
    zdef = [("walk", 0, 2), ("jog", 2, 4), ("run", 4, 5.5),
            ("hsr", 5.5, 7.0), ("sprint", 7.0, 99)]
    obs = 0.0
    for s in track_kin["series"]:
        t = np.array(s["t0"]) + np.arange(len(s["x"])) / s["fs"]
        keep = np.zeros(len(t), bool)
        for a, b in spans:
            keep |= (t >= a) & (t <= b)
        if not keep.any():
            continue
        v = np.array([np.nan if q is None else q for q in s["v"]])
        aa = np.array([np.nan if q is None else q for q in s["a"]])
        x = np.array(s["x"]); y = np.array(s["y"])
        ok = keep & np.isfinite(v) & (v < 9.5)
        step = np.hypot(np.diff(x), np.diff(y))
        dist += float(np.sum(step[(ok[:-1] & ok[1:])]))
        obs += float(ok.sum() / s["fs"])
        v_all.extend(v[ok].tolist())
        aok = keep & np.isfinite(aa) & (np.abs(aa) <= A_CAP) & np.isfinite(v)
        a_all.extend(aa[aok].tolist())
        for name, lo, hi in zdef:
            m = ok & (v >= lo) & (v < hi)
            zones[name] += float(np.sum(v[m] / s["fs"]))
    if not v_all:
        return None
    v = np.array(v_all)
    aa = np.array(a_all) if a_all else np.array([np.nan])
    return {"obs_s": round(obs, 1), "dist_m": round(dist, 1),
            "v_max": round(float(np.percentile(v, 99.5)), 2),
            "v_p95": round(float(np.percentile(v, 95)), 2),
            "v_mean": round(float(np.mean(v)), 2),
            "a_peak": (round(float(np.nanpercentile(aa, 99)), 2)
                       if np.isfinite(aa).any() else None),
            "d_peak": (round(float(np.nanpercentile(aa, 1)), 2)
                       if np.isfinite(aa).any() else None),
            "zones_m": {k: round(z, 1) for k, z in zones.items()}}


def main():
    cohorts = {"teammates": [], "opponents": []}
    per_clip = []
    brunell_by_clip = {}
    for clip in CLIPS["clips"]:
        cid = clip["id"]
        kin = jload(WORK / "kin" / f"{cid}.json")
        tm = jload(WORK / "teams" / f"{cid}.json")
        if not kin:
            per_clip.append({"clip": cid, "why_null":
                             "no field calibration for this capture"})
            continue
        spans = INPLAY.get(cid)
        bk = BRUNELL_TRACKS.get(cid)
        for k, tk in kin["tracks"].items():
            team = tm["tracks"].get(k, {}).get("team")
            spans_k = spans or [[0.0, 1e9]]
            w = windowed(tk, spans_k)
            if w is None:
                continue
            row = {"clip": cid, "track": int(k), **w}
            if bk is not None and int(k) == bk:
                if w["obs_s"] >= 1.5:
                    row["short_window"] = w["obs_s"] < 5.0
                    brunell_by_clip[cid] = row
                continue
            if w["obs_s"] < 3.0:
                continue
            if team == "A":
                cohorts["teammates"].append(row)
            elif team == "B":
                cohorts["opponents"].append(row)
        if bk is None:
            per_clip.append({
                "clip": cid,
                "brunell": None,
                "why_null": ("Brunell on the pitch (substitution caption 74:57) "
                             "but not attributable to a single track at this "
                             "capture quality" if cid == "tac-por" else
                             "Brunell not individually identified in this clip"),
                "team_tracks_measured": sum(1 for r in cohorts["teammates"]
                                            if r["clip"] == cid) +
                                        sum(1 for r in cohorts["opponents"]
                                            if r["clip"] == cid)})
        else:
            row = brunell_by_clip.get(cid)
            e = {"clip": cid, "brunell": row}
            if row is None:
                e["why_null"] = ("Brunell's track enters the calibrated view "
                                 "too briefly for movement metrics")
            per_clip.append(e)

    # percentiles of Brunell's SKC numbers vs everyone measured
    allrows = cohorts["teammates"] + cohorts["opponents"]
    b = brunell_by_clip.get("skc-broadcast")
    pct = {}
    if b and allrows:
        for key in ("v_max", "v_p95", "dist_m"):
            vals = np.array([r[key] for r in allrows if r.get(key) is not None])
            if len(vals) >= 10 and b.get(key) is not None:
                pct[key] = round(float((vals < b[key]).mean()), 2)
    metrics = {
        "generated": "pipeline/s12_metrics.py",
        "noise_floor": NOISE,
        "inplay_windows_s": INPLAY,
        "brunell": {"per_clip": per_clip,
                    "skc_goal_sequence": brunell_by_clip.get("skc-broadcast"),
                    "celebration_note":
                        "track 52 post-goal celebration sprint excluded from "
                        "in-play metrics (v_max there 8.7 m/s highlights his "
                        "top speed but occurred after the whistle-dead moment)"},
        "cohorts": {
            "teammates": cohorts["teammates"],
            "opponents": cohorts["opponents"],
            "gate": "tracks with >= 3 s calibrated observation",
        },
        "percentiles": {"vs_all_tracked": pct,
                        "note": ("percentile of Brunell's goal-sequence values "
                                 "vs every measured player-track across clips; "
                                 "short windows - directional, not definitive")},
        "kicks": jload(WORK / "kickeval.json", []),
    }
    jdump(metrics, STORE / "metrics.json")

    clips_out = []
    for clip in CLIPS["clips"]:
        cid = clip["id"]
        seg = WORK / "masks" / f"{cid}_seg.mp4"
        entry = {
            "id": cid,
            "label": clip["moment"][:80],
            "match": clip["match"],
            "team": clip["brunell"]["team_kit"],
            "video": f"media/{cid}_seg.mp4" if seg.exists() else None,
            "video_raw_wh": clip["wh"],
            "fps": round(clip["fps"] / 2, 3),   # every seg render uses stride 2
            "dur_s": clip["duration_s"],
            "window": (f"windows/{cid}.json"
                       if (STORE / "windows" / f"{cid}.json").exists() else None),
            "skel3d": [f"skel3d/{n}.json" for n in
                       ("brunell-skc-goal", "brunell-celebration")
                       if (STORE / "skel3d" / f"{n}.json").exists()
                       and jload(WORK / "poseplan.json")[n]["clip"] == cid],
            "highlight": cid in ("skc-broadcast", "skc-app"),
        }
        clips_out.append(entry)
    manifest = {
        "player": {"name": "Snyder Brunell", "shirt": "37", "position": "MF",
                   "height_m": 1.78, "age": 19,
                   "teams": {"SEA": "Seattle Sounders FC",
                             "TAC": "Tacoma Defiance"}},
        "clips": clips_out,
        "metrics": metrics,
    }
    jdump(manifest, STORE / "brunell.json")
    print(f"[12] metrics + manifest written; cohorts: "
          f"{len(cohorts['teammates'])} teammates, "
          f"{len(cohorts['opponents'])} opponents; pct={pct}")


if __name__ == "__main__":
    main()
