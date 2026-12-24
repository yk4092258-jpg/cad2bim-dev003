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

blur = cv2.GaussianBlur(ink, (3, 3), 0)
cand = cv2.HoughCircles(blur, cv2.HOUGH_GRADIENT, dp=1, minDist=25,
                        param1=100, param2=18, minRadius=25, maxRadius=110)
arcs = []
if cand is not None:
    for c0 in np.round(np.asarray(cand)[0]).astype(int):
        cx, cy, r = (float(v) for v in c0)
        if r < 25 or r > 110 or cx - r < 1 or cy - r < 1 or cx + r >= W - 1 or cy + r >= H - 1:
            continue
        # 环带像素
        d = np.hypot(pts_all[:, 0] - cx, pts_all[:, 1] - cy)
        band = pts_all[np.abs(d - r) <= 4.0]
        if len(band) < 20:
            continue
        ang = np.degrees(np.arctan2(band[:, 1] - cy, band[:, 0] - cx)) % 360
        hist = np.zeros(360, dtype=bool)
        hist[ang.astype(int)] = True
        # 环形 run（含 2° 以内的桥接，抗采样洞）
        brid = hist.astype(np.int8)
        idx = np.flatnonzero(np.diff(np.r_[brid, brid[0:1]]) == 1)
        runs = []
        for st0 in idx:
            st = (st0 + 1) % 360
            ln = 0
            while ln < 359 and brid[(st + ln) % 360]:
                ln += 1
            if 50 <= ln <= 140:
                runs.append((st, ln))
        if len(runs) > 2 or not runs:
            continue
        if hist.mean() > 0.85:
            continue
        for st, ln in runs:
            sel = band[(ang >= st) & (ang <= st + ln)] if st + ln <= 360 else \
                band[(ang >= st) | (ang <= (st + ln) % 360)]
            if len(sel) < 15:
                continue
            # Kasa 最小二乘圆拟合
            A = np.c_[2 * sel[:, 0], 2 * sel[:, 1], np.ones(len(sel))]
            b = sel[:, 0] ** 2 + sel[:, 1] ** 2
            try:
                sol, *_ = np.linalg.lstsq(A, b, rcond=None)
            except np.linalg.LinAlgError:
                continue
            fx, fy = sol[0], sol[1]
            fr = math.sqrt(max(1e-9, sol[2] + fx * fx + fy * fy))
            if abs(fr - r) > 8 or math.hypot(fx - cx, fy - cy) > 10:
                continue
            a0 = math.radians(st)
            a1 = math.radians(st + ln)
            arcs.append((fx, fy, fr, a0, a1))

print(f"{q}: refined arcs = {len(arcs)}")
W1, H1, E = ev._elements(f"data/sample_png2svg/{q}/reference.svg")
dpaths = [e for e in E if e["cls"] in ("single_leaf_door", "double_leaf_door") and e["kind"] == "path"]
# 端点匹配统计
hit = 0
for e in dpaths:
    pts = np.asarray(e["geom"])
    c = pts.mean(0)
    for (fx, fy, fr, a0, a1) in arcs:
        p0 = (fx + fr * math.cos(a0), fy + fr * math.sin(a0))
        p1 = (fx + fr * math.cos(a1), fy + fr * math.sin(a1))
        if math.hypot(p0[0] - pts[0][0], p0[1] - pts[0][1]) < 12 and \
           math.hypot(p1[0] - pts[-1][0], p1[1] - pts[-1][1]) < 12:
            hit += 1
            break
        if math.hypot(p1[0] - pts[0][0], p1[1] - pts[0][1]) < 12 and \
           math.hypot(p0[0] - pts[-1][0], p0[1] - pts[-1][1]) < 12:
            hit += 1
            break
print(f"endpoint-match vs ref door paths: {hit}/{len(dpaths)}")
