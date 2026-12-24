import json
import re
import sys
from collections import defaultdict

import ezdxf

doc = ezdxf.readfile("data/preliminary/010/input/architecture.dxf")
msp = doc.modelspace()
RE = re.compile(r"^([A-K]|1\d?|[0-9])$")

# 每个视图 y 段内的轴号文字 x 分布
views = json.load(open("artifacts/prelim_v1/010/views.json", encoding="utf-8"))
vlist = views if isinstance(views, list) else views.get("views", [])
pts = []
for e in msp:
    if e.dxftype() in ("TEXT", "MTEXT"):
        t = ((e.dxf.text if e.dxftype() == "TEXT" else e.text) or "").strip()
        if RE.match(t):
            p = e.dxf.insert
            pts.append((t, float(p.x), float(p.y)))

for v in vlist:
    x0, y0, x1, y1 = v["bbox_mm"]
    # 放宽 x：±25m，y 不变
    band = [(t, x, y) for t, x, y in pts if y0 - 500 <= y <= y1 + 500 and x0 - 25000 <= x <= x1 + 25000]
    xs = sorted({round(x / 500) * 500 for _, x, _ in band})
    print(v["view_id"], "bbox_x", [round(x0), round(x1)], "| ±25m 内轴号文字数:", len(band), "| x 簇:", xs[:14])
