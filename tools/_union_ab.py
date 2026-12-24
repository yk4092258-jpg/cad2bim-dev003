import math
import re
import sys

import numpy as np

sys.path.insert(0, "tools")
import png2svg_eval as ev

q = sys.argv[1] if len(sys.argv) > 1 else "002"
A = f"artifacts/cand26/{q}.svg"   # 基线（形态学+斜Hough）
B = f"artifacts/rot4/{q}.svg"     # 规范系 Hough-only（旋转模式产物，已映回画布系）

Wa, Ha, Ea = ev._elements(A)
Wb, Hb, Eb = ev._elements(B)
la = [e for e in Ea if e["kind"] == "line"]
lb = [e for e in Eb if e["kind"] == "line"]


def mid(s):
    g = s["geom"]
    return ((g[0][0] + g[1][0]) / 2, (g[0][1] + g[1][1]) / 2)


def ang(s):
    g = s["geom"]
    return math.degrees(math.atan2(g[1][1] - g[0][1], g[1][0] - g[0][0])) % 180


# B 中相对 A 的“新线”：中点距 >8px 或角度差 >8°
ma = np.array([mid(s) for s in la])
aa = np.array([ang(s) for s in la])
new = []
for s in lb:
    mx, my = mid(s)
    d = np.hypot(ma[:, 0] - mx, ma[:, 1] - my)
    j = int(np.argmin(d))
    da = min(abs(aa[j] - ang(s)), 180 - abs(aa[j] - ang(s)))
    if d[j] > 8.0 or da > 8.0:
        new.append(s)
print(f"A lines={len(la)} B lines={len(lb)} B-new={len(new)}")

# 写并集 SVG：取 A 全文，把 new 线以 annotation/wall 原类追加
src = open(A, encoding="utf-8").read()
add = []
for s in new:
    (x1, y1), (x2, y2) = s["geom"]
    add.append('<line stroke="black" stroke-width="1.5" fill="none" data-semantic-name="%s" '
               'x1="%.2f" y1="%.2f" x2="%.2f" y2="%.2f" />' % (s["cls"] or "annotation", x1, y1, x2, y2))
import os
os.makedirs("artifacts/union", exist_ok=True)
out = f"artifacts/union/{q}.svg"
open(out, "w", encoding="utf-8").write(src.replace("</svg>", "\n".join(add) + "\n</svg>"))

ra = ev.evaluate_one(f"data/sample_png2svg/{q}/reference.svg", A)
rb = ev.evaluate_one(f"data/sample_png2svg/{q}/reference.svg", out)
print(f"{q}: A tot {ra['total']} (iou {ra['geom_iou']} cat {ra['category_f1_macro']}) -> union {rb['total']} (iou {rb['geom_iou']} cat {rb['category_f1_macro']})")
