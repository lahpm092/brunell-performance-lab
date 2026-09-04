"""Probe a frame for white-line segments: overlay + printed list for seeding."""
import sys

import cv2
import numpy as np

sys.path.insert(0, str(__import__("pathlib").Path(__file__).parent))
from s05_calib import white_mask  # noqa: E402

video, frame_idx, out = sys.argv[1], int(sys.argv[2]), sys.argv[3]
cap = cv2.VideoCapture(video)
cap.set(cv2.CAP_PROP_POS_FRAMES, frame_idx)
ok, im = cap.read()
cap.release()
assert ok
m = white_mask(im, cv2) * 255
hsv = cv2.cvtColor(im, cv2.COLOR_BGR2HSV)
grass = ((hsv[:, :, 0] > 25) & (hsv[:, :, 0] < 95) & (hsv[:, :, 1] > 30)).astype(np.uint8)
grass = cv2.dilate(grass, np.ones((15, 15), np.uint8))
m = m * grass
lines = cv2.HoughLinesP(m, 1, np.pi / 360, threshold=50, minLineLength=55, maxLineGap=10)
out_im = im.copy()
if lines is not None:
    L = np.asarray(lines).reshape(-1, 4)
    # keep longest 60
    order = np.argsort(-np.hypot(L[:, 2] - L[:, 0], L[:, 3] - L[:, 1]))[:60]
    for j in order.tolist():
        x0, y0, x1, y1 = [int(v) for v in L[j]]
        cv2.line(out_im, (x0, y0), (x1, y1), (0, 0, 255), 1)
        cv2.putText(out_im, str(j), ((x0 + x1) // 2, (y0 + y1) // 2),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.45, (0, 255, 255), 1)
        print(j, (x0, y0, x1, y1))
cv2.imwrite(out, cv2.resize(out_im, (2048, 1152), interpolation=cv2.INTER_LANCZOS4))
