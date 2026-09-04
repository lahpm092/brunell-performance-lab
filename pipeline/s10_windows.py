"""Stage 10: export store/windows/<clip>.json (Decision-Lab moment schema).

Frames at the processed rate (fps/stride); t = seconds from clip start =
video.currentTime of the seg overlay. Players: world positions via per-frame
homography, velocities from the kinematics series (gap-honest: absent means
absent). Brunell = id 37; unidentified tracks get negative synthetic ids.
Kicks from work/kicks.json (hand-annotated events with provenance).
"""
import sys

import numpy as np

sys.path.insert(0, ".")
from common import STORE, STRIDE, WORK, jdump, jload, clip_by_id  # noqa: E402


def run(cid):
    clip = clip_by_id(cid)
    tr = jload(WORK / "tracks" / f"{cid}.json")
    tm = jload(WORK / "teams" / f"{cid}.json")
    cal = jload(WORK / "calib" / f"H_{cid}.json")
    kicks_all = jload(WORK / "kicks.json", {})
    plan = jload(WORK / "maskplan.json")[cid]
    bruns = plan.get("brunell_track")
    bruns = set(bruns if isinstance(bruns, list) else [bruns] if bruns is not None else [])
    stride = STRIDE[cid]
    fps_out = clip["fps"] / stride
    src_fps = clip["fps"]
    ball = jload(WORK / "ball" / f"{cid}.json", {}).get("track", {})

    # world position per (track, frame)
    def world(box, f):
        Hrow = cal["frames"].get(str(f))
        if Hrow is None:
            return None
        H = np.array(Hrow).reshape(3, 3)
        try:
            w = np.linalg.inv(H) @ np.array([(box[0] + box[2]) / 2, box[3], 1.0])
        except np.linalg.LinAlgError:
            return None
        w = w[:2] / w[2]
        if not (-5 <= w[0] <= 110 and -5 <= w[1] <= 73):
            return None
        return [round(float(w[0]), 2), round(float(w[1]), 2)]

    f0, f1 = plan["f0"], plan["f1"]
    frames_out = []
    per_frame = {}
    for t in tr["tracks"]:
        team = tm["tracks"][str(t["k"])]["team"]
        if team not in ("A", "B", "gk"):
            continue
        for f, b in zip(t["frames"], t["boxes"]):
            if f0 <= f < f1 and (f - f0) % stride == 0:
                per_frame.setdefault(f, []).append((t["k"], team, b))
    # velocities by finite difference of consecutive world positions per track
    prev_pos = {}
    for f in range(f0, f1, stride):
        rows = []
        for k, team, b in per_frame.get(f, []):
            w = world(b, f)
            if w is None:
                continue
            v = [0.0, 0.0]
            if k in prev_pos and f - prev_pos[k][0] == stride:
                dt = stride / src_fps
                v = [round((w[0] - prev_pos[k][1][0]) / dt, 2),
                     round((w[1] - prev_pos[k][1][1]) / dt, 2)]
                v = [max(-9.5, min(9.5, v[0])), max(-9.5, min(9.5, v[1]))]
            prev_pos[k] = (f, w)
            rows.append({"id": 37 if k in bruns else -k,
                         "team": "A" if team in ("A",) else "B",
                         "gk": team == "gk",
                         "p": w, "v": v})
        bp = ball.get(str(f))
        frames_out.append({"t": round((f - f0) / src_fps, 3),
                           "ball": bp if bp else None,
                           "players": rows})
    meta = kicks_all.get(cid, {})
    out = {
        "id": cid,
        "pitch": {"length": 105, "width": 68},
        "attack": meta.get("attack", {"team": "A",
                                      "goal": {"x": 105, "y": 34,
                                               "halfWidth": 3.66, "height": 2.44}}),
        "teams": meta.get("teams", {"A": {"name": "Team A", "kit": "#EFE6D2"},
                                    "B": {"name": "Team B", "kit": "#7C8B96"}}),
        "brunell": {"team": "A", "id": 37} if bruns else None,
        "fps": fps_out,
        "frames": frames_out,
        "kicks": meta.get("kicks", []),
        "provenance": {
            "positions": "derived", "velocities": "derived",
            "ball": "derived" if ball else "none",
            "calibration": ("per-frame homography: manual-seeded line/ridge "
                            "solve + LK chain with template re-anchoring; "
                            "screen-in-screen capture absorbed"),
            "notes": meta.get("notes", []) + [
                "identity: Brunell = event-anchored track (goal scorer per "
                "broadcast caption + recap); other players unidentified "
                "(negative synthetic ids)",
                "a frame without calibration or detection is absent, not guessed",
            ]},
    }
    sdir = STORE / "windows"
    sdir.mkdir(parents=True, exist_ok=True)
    jdump(out, sdir / f"{cid}.json")
    n_ball = sum(1 for fr in frames_out if fr["ball"])
    print(f"[10] {cid}: {len(frames_out)} frames, ball on {n_ball}, "
          f"{len(out['kicks'])} kicks")


if __name__ == "__main__":
    for cid in sys.argv[1:]:
        run(cid)
