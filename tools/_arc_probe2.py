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
dpaths = [e for e in E if e["cls"] in ("single_leaf_door", "double_leaf_door") and e["kind"] == "path"]
dlines = [e for e in E if e["cls"] in ("single_leaf_door", "double_leaf_door") and e["kind"] == "line"]

blur = cv2.GaussianBlur(ink, (3, 3), 0)
cand = cv2.HoughCircles(blur, cv2.HOUGH_GRADIENT, dp=1, minDist=25,
                        param1=100, param2=18, minRadius=25, maxRadius=110)
arcs_out = []
if cand is not None:
    for cx, cy, r in np.round(np.asarray(cand)[0]).astype(int):
        if r < 25 or r > 110 or cx - r < 1 or cy - r < 1 or cx + r >= W - 1 or cy + r >= H - 1:
            continue
        ts = np.linspace(0, 2 * math.pi, 360, endpoint=False)
        xs = np.clip((cx + r * np.cos(ts)).astype(int), 0, W - 1)
        ys = np.clip((cy + r * np.sin(ts)).astype(int), 0, H - 1)
        pres = (m[ys, xs] | m[np.clip(ys - 1, 0, H - 1), xs] | m[np.clip(ys + 1, 0, H - 1), xs]
                | m[ys, np.clip(xs - 1, 0, W - 1)] | m[ys, np.clip(xs + 1, 0, W - 1)])
        # 环形所有连续 run（diff[i]=v[i+1]-v[i]，起点是 i+1）
        idx = np.flatnonzero(np.diff(np.r_[pres.astype(int), pres[0:1].astype(int)]) == 1)
        runs = []
        for st0 in idx:
            st = (st0 + 1) % 360
            ln = 0
            while ln < 359 and pres[(st + ln) % 360]:
                ln += 1
            if 55 <= ln <= 135:
                runs.append((st, ln))
        # 去掉被包含的 run
        runs = [a for a in runs if not any(b is not a and b[0] <= a[0] and (b[0] + b[1]) >= (a[0] + a[1]) for b in runs)]
        cov = float(pres.mean())
        if runs and cov <= 0.85:
            for st, ln in runs[:2]:
                a0, a1 = math.radians(st), math.radians(st + ln)
                arcs_out.append((cx, cy, r, a0, a1, len(runs)))

print(f"{q}: arc paths out={len(arcs_out)} (doors with 2 runs: {sum(1 for a in arcs_out if a[5] >= 2)})")
# 与参考 path 端点距离
hitd = 0
for e in dpaths:
    pts = np.asarray(e["geom"])
    c = pts.mean(0)
    for (cx, cy, r, a0, a1, nr) in arcs_out:
        if math.hypot(cx - c[0], cy - c[1]) < r * 0.5:
            hitd += 1
            break
print(f"ref door paths hit: {hitd}/{len(dpaths)}  (lines ref={len(dlines)})")
