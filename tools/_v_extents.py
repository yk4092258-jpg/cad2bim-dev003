import json
import sys

import ezdxf

doc = ezdxf.readfile("data/preliminary/010/input/architecture.dxf")
msp = doc.modelspace()
views = json.load(open("artifacts/prelim_v1/010/views.json", encoding="utf-8"))
vlist = views if isinstance(views, list) else views.get("views", [])
for v in vlist:
    print(v["view_id"], "bbox", [round(x) for x in v["bbox_mm"]])

# 全图轴号文字分布（判断每个视图真实范围）
print("--- axis texts (VALID labels) ---")
import re

RE = re.compile(r"^([A-K]|1\d?|[0-9])$")
pts = []
for e in msp:
    if e.dxftype() in ("TEXT", "MTEXT"):
        t = ((e.dxf.text if e.dxftype() == "TEXT" else e.text) or "").strip()
        if RE.match(t):
            p = e.dxf.insert
            pts.append((t, round(p.x), round(p.y)))
pts.sort(key=lambda a: (a[1], a[2]))
print("count:", len(pts))
for t in pts[:40]:
    print("  ", t)
