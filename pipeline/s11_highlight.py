"""Stage 11: the highlights cut - labeled concatenation of seg overlays."""
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, ".")
from common import FFMPEG, STORE, WORK

FONT = "/System/Library/Fonts/Helvetica.ttc"

SEGMENTS = [
    ("skc-broadcast_seg.mp4", None, None,
     "GOAL vs SPORTING KC 61 min - SEATTLE 5-2 (AUG 2025)"),
    ("skc-app_seg.mp4", 9.0, None,
     "THE FINISH AND THE CELEBRATION - S. BRUNELL"),
    ("tac-por_seg.mp4", None, None,
     "TACOMA DEFIANCE vs TIMBERS2 - ON FROM 75 min"),
    ("galaxy-debut_seg.mp4", None, None,
     "MLS DEBUT AT LA GALAXY - TEAM VIEW MINUTES BEFORE HIS GOAL"),
    ("tac-vcfc_seg.mp4", None, None,
     "TACOMA DEFIANCE vs VENTURA COUNTY - TEAM VIEW"),
]


def main():
    media = STORE / "media"
    media.mkdir(parents=True, exist_ok=True)
    parts = []
    for name, ss, to, label in SEGMENTS:
        src = WORK / "masks" / name
        if not src.exists():
            print(f"skip {name} (not rendered)")
            continue
        out = media / f"cut_{name}"
        # ffmpeg here has no drawtext; banner rendered with cv2 + overlay
        import cv2
        import numpy as np
        banner = np.zeros((40, 1024, 3), np.uint8)
        banner[:] = (10, 16, 20)
        cv2.putText(banner, label, (16, 26), cv2.FONT_HERSHEY_SIMPLEX,
                    0.62, (203, 228, 239), 1, cv2.LINE_AA)
        bp = media / f"_label_{name}.png"
        cv2.imwrite(str(bp), banner)
        cmd = [FFMPEG, "-v", "error"]
        if ss:
            cmd += ["-ss", str(ss)]
        cmd += ["-i", str(src), "-i", str(bp)]
        if to:
            cmd += ["-t", str(to)]
        cmd += ["-filter_complex",
                "[0:v]scale=1024:576,fps=15[v];[v][1:v]overlay=0:536",
                "-c:v", "libx264", "-crf", "21", "-preset", "veryfast",
                "-pix_fmt", "yuv420p", "-an", str(out), "-y"]
        subprocess.run(cmd, check=True)
        bp.unlink()
        parts.append(out)
        # also publish the raw seg video
        subprocess.run([FFMPEG, "-v", "error", "-i", str(src), "-c", "copy",
                        str(media / name), "-y"], check=True)
    lst = media / "concat.txt"
    lst.write_text("".join(f"file '{p.name}'\n" for p in parts))
    subprocess.run([FFMPEG, "-v", "error", "-f", "concat", "-safe", "0",
                    "-i", str(lst), "-c:v", "libx264", "-crf", "21",
                    "-preset", "veryfast", "-pix_fmt", "yuv420p",
                    "-movflags", "+faststart",
                    str(media / "highlights_cut.mp4"), "-y"],
                   cwd=media, check=True)
    lst.unlink()
    print(f"[11] highlights cut: {len(parts)} segments -> store/media/highlights_cut.mp4")


if __name__ == "__main__":
    main()
