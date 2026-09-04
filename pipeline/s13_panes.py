"""Stage 13: the three synchronized panes for the dossier (fight-lab style).

pane1  segmentation overlay (downscaled from the s07 render)
pane2  cleaned 2D pose over the raw broadcast (K2 from SAM 3D Body)
pane3  the 3D reconstruction: 24-joint skeleton, ground-aligned, slow orbit,
       amber on black; frames the cleaner withheld stay dark - absent, not
       guessed.
All 15 fps, 512x288, same 0..15.83 s timeline as the seg render.
"""
import subprocess
import sys

import numpy as np

sys.path.insert(0, ".")
from common import FFMPEG, PLAB, WORK, STORE, jload, video_path, clip_by_id  # noqa: E402

sys.path.insert(0, str(PLAB))
from pipeline import skelclean  # noqa: E402
from pipeline.build_showcase import MHR_BONES, MHR_IDX  # noqa: E402

AMBER = (84, 180, 255)
BONE = (203, 228, 239)
COAL = (10, 16, 20)
W, H = 512, 288
FPS = 15.0


def encoder(path):
    return subprocess.Popen(
        [FFMPEG, "-v", "error", "-f", "rawvideo", "-pix_fmt", "bgr24",
         "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
         "-c:v", "libx264", "-crf", "26", "-preset", "veryfast",
         "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(path), "-y"],
        stdin=subprocess.PIPE)


def pane2_pose():
    import cv2
    clip = clip_by_id("skc-broadcast")
    z = np.load(WORK / "pose3d" / "brunell-skc-goal.npz")
    K2, okm = z["K2"], z["ok"]
    K3 = z["K3"]
    fps_eff = 30.0
    K3o, oko, _ = skelclean.clean3d(K3, okm, fps_eff)
    # the pose rows follow the TRACK's frames (non-contiguous); T = f/src_fps
    pose_frames = np.round(z["T"] * 30.0).astype(int)
    fmap = {int(f): i for i, f in enumerate(pose_frames)}
    enc = encoder(WORK / "panes" / "pane2_pose.mp4")
    cap = cv2.VideoCapture(str(video_path(clip)))
    for f in range(0, 475, 2):
        ok, fr = cap.read()
        if not ok:
            break
        _ = cap.read()  # skip odd frame
        fr = cv2.resize(fr, (W, H), interpolation=cv2.INTER_AREA)
        i = fmap.get(f)
        if i is not None and oko[i]:
            pts = K2[i][MHR_IDX] * (W / 1024.0)
            good = np.isfinite(K3o[i][MHR_IDX]).all(1)
            for a, b in MHR_BONES:
                if good[a] and good[b]:
                    pa = tuple(np.round(pts[a]).astype(int))
                    pb = tuple(np.round(pts[b]).astype(int))
                    cv2.line(fr, pa, pb, AMBER, 1, cv2.LINE_AA)
            for j in range(24):
                if good[j]:
                    cv2.circle(fr, tuple(np.round(pts[j]).astype(int)), 2,
                               BONE, -1, cv2.LINE_AA)
        enc.stdin.write(fr.tobytes())
    cap.release()
    enc.stdin.close(); enc.wait()
    print("pane2 done")


def pane3_skel():
    import cv2
    d = jload(STORE / "skel3d" / "brunell-skc-goal.json")
    frames = d["frames"]
    bones = d["bones"]
    g = d["ground"]
    # Rodrigues: rotate ground normal to display up (y down in data)
    n = np.array(g["n"], float); n /= np.linalg.norm(n)
    if n[1] > 0:
        n = -n
    up = np.array([0.0, -1.0, 0.0])
    c = float(n @ up)
    ax = np.cross(n, up)
    s = np.linalg.norm(ax)
    if s > 1e-6:
        ax /= s
        Kx = np.array([[0, -ax[2], ax[1]], [ax[2], 0, -ax[0]], [-ax[1], ax[0], 0]])
        R = np.eye(3) + s * Kx + (1 - c) * (Kx @ Kx)
    else:
        R = np.eye(3)
    z = np.load(WORK / "pose3d" / "brunell-skc-goal.npz")
    pose_frames = np.round(z["T"] * 30.0).astype(int)
    fmap = {int(fr_): i for i, fr_ in enumerate(pose_frames)}
    n_pose = len(frames)
    enc = encoder(WORK / "panes" / "pane3_skel.mp4")
    scale = H * 0.42 / 1000.0
    for f in range(0, 475, 2):
        im = np.zeros((H, W, 3), np.uint8)
        im[:] = COAL
        i = fmap.get(f, -1)
        row = frames[i] if 0 <= i < n_pose else None
        yaw = 0.6 + 0.05 * np.sin(f / 90.0)
        cy, sy = np.cos(yaw), np.sin(yaw)
        if row is not None:
            P = []
            for j in range(24):
                v = row[j]
                if v is None:
                    P.append(None)
                    continue
                p = R @ np.array(v, float)
                x1 = p[0] * cy + p[2] * sy
                P.append((W / 2 + x1 * scale, H * 0.52 + p[1] * scale))
            # ground line
            cv2.line(im, (int(W*0.12), int(H*0.86)), (int(W*0.88), int(H*0.86)),
                     (35, 47, 58), 1, cv2.LINE_AA)
            for a, b in bones:
                if P[a] and P[b]:
                    cv2.line(im, tuple(np.round(P[a]).astype(int)),
                             tuple(np.round(P[b]).astype(int)), AMBER, 2, cv2.LINE_AA)
            for p in P:
                if p:
                    cv2.circle(im, tuple(np.round(p).astype(int)), 3, BONE, -1, cv2.LINE_AA)
        else:
            cv2.putText(im, "NO RECONSTRUCTION IN THIS SPAN" if i < 0
                        else "FRAME WITHHELD BY THE CLEANING RULES",
                        (int(W*0.16), int(H*0.52)), cv2.FONT_HERSHEY_SIMPLEX, 0.42,
                        (130, 163, 179), 1, cv2.LINE_AA)
        enc.stdin.write(im.tobytes())
    enc.stdin.close(); enc.wait()
    print("pane3 done")


def pane1_seg():
    subprocess.run(
        [FFMPEG, "-v", "error", "-i", str(WORK / "masks" / "skc-broadcast_seg.mp4"),
         "-vf", f"scale={W}:{H}", "-c:v", "libx264", "-crf", "26",
         "-preset", "veryfast", "-pix_fmt", "yuv420p", "-movflags", "+faststart",
         str(WORK / "panes" / "pane1_seg.mp4"), "-y"], check=True)
    print("pane1 done")


if __name__ == "__main__":
    (WORK / "panes").mkdir(parents=True, exist_ok=True)
    pane1_seg()
    pane2_pose()
    pane3_skel()
    import os
    for p in sorted((WORK / "panes").glob("*.mp4")):
        print(p.name, os.path.getsize(p) // 1024, "KB")
