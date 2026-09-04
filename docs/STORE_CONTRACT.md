# brunell-performance-lab store contract

All paths relative to `store/`, served at `/store/…` by `lab/server.py` (Range-request capable).
Written by the pipeline; read by the web app. A value the pipeline could not measure is
`null` (and where a reason exists, a `why` string) — never zero, never guessed.

## store/brunell.json — the manifest

```json
{
  "player": { "name": "Snyder Brunell", "shirt": "37", "position": "MF",
              "height_m": 1.78, "age": 19,
              "teams": {"SEA": "Seattle Sounders FC", "TAC": "Tacoma Defiance"} },
  "clips": [
    { "id": "skc-broadcast",
      "label": "Goal vs Sporting KC · 61' · Lumen Field",
      "match": "Seattle Sounders 5-2 Sporting Kansas City (MLS, Aug 2025)",
      "kit": "green", "team": "SEA",
      "video": "media/skc-broadcast_seg.mp4",
      "video_raw_wh": [1024, 576], "fps": 15.0, "dur_s": 15.8,
      "window": "windows/skc-broadcast.json",
      "skel3d": ["skel3d/skc-broadcast_shot.json"],
      "highlight": true,
      "notes": "SAM 3 masks burned in: Brunell amber #FFB454, teammates bone #EFE6D2, opponents slate #7C8B96" }
  ],
  "metrics": { …see store/metrics.json, inlined here for the overview page… }
}
```

## store/windows/<clipid>.json — one analysis window (Decision-Lab moment shape)

Pitch frame: x ∈ [0,105] along length, y ∈ [0,68], metres, origin corner; z up.
`t` is seconds from the start of the (possibly trimmed) served video for that clip —
i.e. `video.currentTime` IS `t`. Strictly increasing.

```json
{
  "id": "skc-broadcast",
  "pitch": {"length": 105, "width": 68},
  "attack": {"team": "A", "goal": {"x": 105, "y": 34, "halfWidth": 3.66, "height": 2.44}},
  "teams": {"A": {"name": "Seattle Sounders", "kit": "#5D9741"},
            "B": {"name": "Sporting KC", "kit": "#1D2D5C"}},
  "brunell": {"team": "A", "id": 37},
  "fps": 15.0,
  "frames": [
    { "t": 0.0,
      "ball": [66.4, 38.0, 0.11],
      "players": [
        {"id": 37, "team": "A", "gk": false, "p": [61.2, 30.4], "v": [2.1, 0.4]},
        {"id": 1,  "team": "B", "gk": true,  "p": [103.1, 33.7], "v": [0.0, 0.0]}
      ] }
  ],
  "kicks": [
    { "frame": 158, "kicker": 37, "kind": "shot", "speedEst": 24.0,
      "receiverId": null,
      "outcome": "goal",
      "label": "one-timed left-foot near-post finish" }
  ],
  "provenance": {
    "positions": "derived",  "velocities": "derived",
    "ball": "derived|modelled|none", "calibration": "per-frame homography from pitch lines; screen-in-screen absorbed",
    "notes": ["…honest caveats…"]
  }
}
```

Notes:
- `players` per frame: only players actually tracked in that frame. Ids are jersey
  numbers when OCR-verified, else negative synthetic track ids (-1, -2, …).
- Brunell is ALWAYS id 37 team per clip manifest; a frame where he isn't identified
  simply lacks id 37 — the app shows the gap (tick--fail), never invents him.
- `ball: null` when unobserved. Gaps stay gaps.
- `kicks[]` may have several entries (passes + shots). `kind: "pass"|"shot"`.
  `receiverId` set for passes when known. These drive the kick-sphere + geodesics:
  the app calls kickField() with this frame's state, mode from `kind`.

## store/skel3d/<name>.json — SAM 3D Body window (performance-lab viewer schema)

Exactly the kinesis-alpha-performance-lab skel3d schema: 24-joint subset, bones list,
frames = mm ints root-centred y-DOWN, `ground {n, p0, inlier_frac}` metres, fps,
`clean` stats, nulls preserved. (See that repo's store/media/showcase/skel3d/*.json.)

## store/metrics.json — the investor numbers

```json
{
  "generated": "pipeline/40_metrics.py",
  "brunell": {
    "per_clip": [
      { "clip": "tac-por", "minutes_observed": 1.8,
        "distance_m": 210.4, "v_max_ms": 7.9, "v_p95_ms": 6.1,
        "sprints": 3, "accel_peak_ms2": 3.8, "decel_peak_ms2": -4.2,
        "accels_over_2": 6, "decels_under_-2": 4,
        "touches": 5, "passes": 3, "passes_completed": 3, "shots": 0,
        "why_null": {"…metric": "reason"} }
    ],
    "aggregate": { … same keys summed/maxed … }
  },
  "teammates": [ {"id": …, "team": "…", "clip": "…", same movement keys… } ],
  "opponents": [ … ],
  "percentiles": { "v_max": 0.92, "accel_peak": 0.88, "…": "Brunell vs all tracked players across clips" },
  "kicks": [
    { "clip": "skc-broadcast", "kick_idx": 0, "kind": "shot",
      "ball_speed_ms": 24.0, "xg_geodesic": 0.31,
      "chosen_vs_ideal_deg": 4.2,
      "ideal": {"dir": [x,y,z], "value": 0.44},
      "sphere_ctx": "windows/skc-broadcast.json#kicks[0]" }
  ]
}
```

## store/media/

- `<clipid>_seg.mp4` — H.264 yuv420p +faststart segmentation overlay render.
- `<clipid>_track.mp4` — optional debug: boxes + track ids.
- `portraits/brunell_celebration.jpg` — celebration close-up crop.
