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
W1, H1, E = ev._elements(f"data/sample_png2svg/{q}/reference.svg")
doors = [e for e in E if e["cls"] in ("single_leaf_door", "double_leaf_door") and e["kind"] == "path"]

blur = cv2.GaussianBlur(ink, (3, 3), 0)
cand = cv2.HoughCircles(blur, cv2.HOUGH_GRADIENT, dp=1, minDist=25,
                        param1=100, param2=18, minRadius=25, maxRadius=110)
arcs = []
if cand is not None:
    for cx, cy, r in np.round(np.asarray(cand)[0]).astype(int):
        if r < 25 or r > 110 or cx - r < 1 or cy - r < 1 or cx + r >= W - 1 or cy + r >= H - 1:
            continue
        ts = np.linspace(0, 2 * math.pi, 360, endpoint=False)
        xs = np.clip((cx + r * np.cos(ts)).astype(int), 0, W - 1)
        ys = np.clip((cy + r * np.sin(ts)).astype(int), 0, H - 1)
        pres = (m[ys, xs] | m[np.clip(ys - 1, 0, H - 1), xs] | m[np.clip(ys + 1, 0, H - 1), xs]
                | m[ys, np.clip(xs - 1, 0, W - 1)] | m[ys, np.clip(xs + 1, 0, W - 1)])
        best = cur = 0
        for v in np.r_[pres, pres]:
            cur = cur + 1 if v else 0
            best = max(best, min(cur, 359))
        cov = float(pres.mean())
        if 55 <= best <= 135 and cov <= 0.85:
            arcs.append((cx, cy, r, best, cov))

from collections import Counter
cls_hit = Counter()
matched = set()
for i, e in enumerate(doors):
    pts = np.asarray(e["geom"])
    c = pts.mean(0)
    for (cx, cy, r, run, cov) in arcs:
        if math.hypot(cx - c[0], cy - c[1]) < r + 30:
            cls_hit[e["cls"]] += 1
            matched.add((cx, cy, r))
            break
print("arcs:", len(arcs), "matched-to-ref classes:", dict(cls_hit))
print("unmatched arcs (false?):", len(arcs) - len(matched))
for a in arcs:
    if a not in matched:
        print("   false?", a)
