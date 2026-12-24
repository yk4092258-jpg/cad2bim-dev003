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

# 参考门弧（path）位置真值
W1, H1, E = ev._elements(f"data/sample_png2svg/{q}/reference.svg")
doors = [e for e in E if e["cls"] in ("single_leaf_door", "double_leaf_door") and e["kind"] == "path"]
print("ref door paths:", len(doors))

blur = cv2.GaussianBlur(ink, (3, 3), 0)
for p2 in (40, 30, 24, 18):
    cand = cv2.HoughCircles(blur, cv2.HOUGH_GRADIENT, dp=1, minDist=25,
                            param1=100, param2=p2, minRadius=25, maxRadius=110)
    print("param2=", p2, "circles:", 0 if cand is None else len(np.asarray(cand)[0]))
cand = cv2.HoughCircles(blur, cv2.HOUGH_GRADIENT, dp=1, minDist=25,
                        param1=100, param2=18, minRadius=25, maxRadius=110)
print("hough circles:", 0 if cand is None else len(np.asarray(cand)[0]))
arcs = []
if cand is not None:
    for cx, cy, r in np.round(np.asarray(cand)[0]).astype(int):
        if r < 25 or r > 110 or cx - r < 1 or cy - r < 1 or cx + r >= W - 1 or cy + r >= H - 1:
            continue
        ts = np.linspace(0, 2 * math.pi, 360, endpoint=False)
        xs = np.clip((cx + r * np.cos(ts)).astype(int), 0, W - 1)
        ys = np.clip((cy + r * np.sin(ts)).astype(int), 0, H - 1)
        pres = m[ys, xs] | m[np.clip(ys - 1, 0, H - 1), xs] | m[np.clip(ys + 1, 0, H - 1), xs] \
            | m[ys, np.clip(xs - 1, 0, W - 1)] | m[ys, np.clip(xs + 1, 0, W - 1)]
        # 最长连续 run（环形）
        best = cur = 0
        doubled = np.r_[pres, pres]
        for v in doubled:
            cur = cur + 1 if v else 0
            best = max(best, min(cur, 359))
        cov = float(pres.mean())
        if 55 <= best <= 135 and cov <= 0.85:
            arcs.append((cx, cy, r, best, cov))
print("quarter-arc candidates:", len(arcs))
# 与参考门弧端点距离
hit = 0
for e in doors:
    pts = np.asarray(e["geom"])
    c = pts.mean(0)
    if any(math.hypot(a[0] - c[0], a[1] - c[1]) < a[2] + 30 for a in arcs):
        hit += 1
print(f"ref door arcs covered: {hit}/{len(doors)}")
