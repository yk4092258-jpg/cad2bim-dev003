import json
import sys
from collections import Counter

import ezdxf

q = "010"
views = json.load(open(f"artifacts/prelim_v1/{q}/views.json", encoding="utf-8"))
vlist = views if isinstance(views, list) else views.get("views", [])
spec = json.load(open(f"artifacts/prelim_v1/{q}/spec.json", encoding="utf-8"))
doc = ezdxf.readfile(f"data/preliminary/{q}/input/architecture.dxf")
msp = doc.modelspace()

f1 = next(v for v in vlist if v["view_id"] == "F1")
x0, y0, x1, y1 = f1["bbox_mm"]
A = -58387.0
Bcand = A + 8500.0  # -49887
print("F1 bbox", [round(v) for v in (x0, y0, x1, y1)], "A=", A, "B候选=", Bcand)

# 1) F1 窗口内所有层上的长水平线（不限网格层），找 y 接近 B候选 的
layers = Counter()
near = []
for e in msp:
    t = e.dxftype()
    if t == "LINE":
        s, p = e.dxf.start, e.dxf.end
        my = (s.y + p.y) / 2
        mx = (s.x + p.x) / 2
        if not (x0 <= mx <= x1 and y0 <= my <= y1):
            continue
        if abs(p.y - s.y) < 10 and abs(p.x - s.x) >= 4000:
            layers[e.dxf.layer] += 1
            if abs(my - Bcand) <= 3000 or abs(my - A) <= 3000:
                near.append(("LINE", e.dxf.layer, round(my), round(abs(p.x - s.x))))
    elif t == "LWPOLYLINE":
        pts = [(float(p[0]), float(p[1])) for p in e.get_points()]
        for (ax, ay), (bx, by) in zip(pts, pts[1:]):
            my = (ay + by) / 2
            mx = (ax + bx) / 2
            if not (x0 <= mx <= x1 and y0 <= my <= y1):
                continue
            if abs(by - ay) < 10 and abs(bx - ax) >= 4000:
                layers[e.dxf.layer] += 1
                if abs(my - Bcand) <= 3000:
                    near.append(("LWPOLY", e.dxf.layer, round(my), round(abs(bx - ax))))
print("F1 长水平线图层分布:", dict(layers.most_common(8)))
print("A/B 候选附近(±3m)的线:", near[:10])

# 2) "B" 文字在哪
for e in msp:
    if e.dxftype() in ("TEXT", "MTEXT"):
        txt = (e.dxf.text if e.dxftype() == "TEXT" else e.text) or ""
        txt = txt.strip()
        if txt in ("B", "1", "2", "3"):
            p = e.dxf.insert
            if x0 <= p.x <= x1 and y0 <= p.y <= y1:
                print(f"text {txt!r} @ ({round(p.x)},{round(p.y)}) layer={e.dxf.layer}")
