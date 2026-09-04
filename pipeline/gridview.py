"""Overlay a labeled coordinate grid on a frame for manual landmark reading."""
import sys
import cv2

src, dst = sys.argv[1], sys.argv[2]
im = cv2.imread(src)
H, W = im.shape[:2]
for x in range(0, W, 50):
    c = (0, 220, 255) if x % 100 == 0 else (0, 120, 140)
    cv2.line(im, (x, 0), (x, H), c, 1)
    if x % 100 == 0:
        cv2.putText(im, str(x), (x + 2, 14), cv2.FONT_HERSHEY_SIMPLEX, 0.35, (0, 240, 255), 1)
        cv2.putText(im, str(x), (x + 2, H - 6), cv2.FONT_HERSHEY_SIMPLEX, 0.35, (0, 240, 255), 1)
for y in range(0, H, 50):
    c = (0, 220, 255) if y % 100 == 0 else (0, 120, 140)
    cv2.line(im, (0, y), (W, y), c, 1)
    if y % 100 == 0:
        cv2.putText(im, str(y), (2, y + 12), cv2.FONT_HERSHEY_SIMPLEX, 0.35, (0, 240, 255), 1)
        cv2.putText(im, str(y), (W - 34, y + 12), cv2.FONT_HERSHEY_SIMPLEX, 0.35, (0, 240, 255), 1)
im2 = cv2.resize(im, (W * 2, H * 2), interpolation=cv2.INTER_LANCZOS4)
cv2.imwrite(dst, im2)
print(dst)
