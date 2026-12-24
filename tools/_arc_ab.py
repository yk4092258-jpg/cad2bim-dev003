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
        idx = np.flatnonzero(np.diff(np.r_[pres.astype(int), pres[0:1].astype(int)]) == 1)
        runs = []
        for st0 in idx:
            st = (st0 + 1) % 360
            ln = 0
            while ln < 359 and pres[(st + ln) % 360]:
                ln += 1
            if 55 <= ln <= 135:
                runs.append((st, ln))
        cov = float(pres.mean())
        if runs and cov <= 0.85:
            for st, ln in runs[:2]:
                a0 = math.radians(st)
                a1 = math.radians(st + ln)
                arcs.append((cx, cy, r, a0, a1))

base = open(f"artifacts/cand26/{q}.svg", encoding="utf-8").read()
add = []
for (cx, cy, r, a0, a1) in arcs:
    x0, y0 = cx + r * math.cos(a0), cy + r * math.sin(a0)
    x1, y1 = cx + r * math.cos(a1), cy + r * math.sin(a1)
    large = 1 if (a1 - a0) > math.pi else 0
    add.append(f'<path stroke="black" stroke-width="1.5" fill="none" data-semantic-name="double_leaf_door" '
               f'd="M {x0:.2f} {y0:.2f} A {r} {r} 0 {large} 0 {x1:.2f} {y1:.2f}" />')
out = base.replace("</svg>", "\n".join(add) + "\n</svg>")
path = f"artifacts/arcAB/{q}.svg"
import os
os.makedirs("artifacts/arcAB", exist_ok=True)
open(path, "w", encoding="utf-8").write(out)
r = ev.evaluate_one(f"data/sample_png2svg/{q}/reference.svg", path)
b = ev.evaluate_one(f"data/sample_png2svg/{q}/reference.svg", f"artifacts/cand26/{q}.svg")
print(f"{q}: baseline tot {b['total']} cat {b['category_f1_macro']} -> +arcs tot {r['total']} cat {r['category_f1_macro']}")
print("   double_leaf_door:", r['classes'].get('double_leaf_door'))
