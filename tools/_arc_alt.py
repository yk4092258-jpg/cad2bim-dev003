import math
import sys

import cv2
import numpy as np

sys.path.insert(0, "tools")
sys.path.insert(0, "tools/png2svg")
import png2svg_eval as ev
import extract as X

q = sys.argv[1] if len(sys.argv) > 1 else "001"
img, ink = X.load_ink(f"data/sample_png2svg/{q}/input/drawing.png")
m = ink > 0
H, W = m.shape
ys, xs = np.nonzero(m)
pts_all = np.stack([xs, ys], axis=1).astype(float)

blur = cv2.GaussianBlur(ink, (5, 5), 1.2)
try:
    cand = cv2.HoughCircles(blur, cv2.HOUGH_GRADIENT_ALT, dp=1.5, minDist=20,
                            param1=300, param2=0.6, minRadius=20, maxRadius=60)
except cv2.error as e:
    print("ALT failed:", e)
    cand = None
print("ALT circles:", 0 if cand is None else len(np.asarray(cand)[0]))
if cand is None:
    sys.exit()

W1, H1, E = ev._elements(f"data/sample_png2svg/{q}/reference.svg")
dp = [e for e in E if e["cls"] in ("single_leaf_door", "double_leaf_door") and e["kind"] == "path"]
ref_c = []
for e in dp:
    pts = np.asarray(e["geom"])
    ref_c.append(pts.mean(0))

hit = 0
used = set()
for c0 in np.asarray(cand)[0]:
    cx, cy, r = (float(v) for v in c0)
    if not (20 <= r <= 60):
        continue
    d = np.hypot(pts_all[:, 0] - cx, pts_all[:, 1] - cy)
    band = pts_all[np.abs(d - r) <= 3.0]
    if len(band) < 15:
        continue
    ang = np.degrees(np.arctan2(band[:, 1] - cy, band[:, 0] - cx)) % 360
    hist = np.zeros(360, dtype=bool)
    hist[ang.astype(int)] = True
    best = cur = 0
    for v in np.r_[hist, hist]:
        cur = cur + 1 if v else 0
        best = max(best, min(cur, 359))
    if not (50 <= best <= 140) or hist.mean() > 0.85:
        continue
    # 与参考弧质心距离
    for k, rc in enumerate(ref_c):
        if k in used:
            continue
        if math.hypot(cx - rc[0], cy - rc[1]) < r:
            used.add(k)
            hit += 1
            break
print(f"quarter-arcs matched to ref door arcs: {hit}/{len(dp)}")
