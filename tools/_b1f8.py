import json
import re

import ezdxf

doc = ezdxf.readfile("data/preliminary/010/input/architecture.dxf")
msp = doc.modelspace()
RE = re.compile(r"^([A-K]|1\d?|[0-9])$")
views = json.load(open("artifacts/prelim_v1/010/views.json", encoding="utf-8"))
vlist = views if isinstance(views, list) else views.get("views", [])
pts = []
for e in msp:
    if e.dxftype() in ("TEXT", "MTEXT"):
        t = ((e.dxf.text if e.dxftype() == "TEXT" else e.text) or "").strip()
        if RE.match(t):
            p = e.dxf.insert
            pts.append((t, float(p.x), float(p.y)))

for vid in ("B1", "F8", "F2"):
    v = next(x for x in vlist if x["view_id"] == vid)
    x0, y0, x1, y1 = v["bbox_mm"]
    band = sorted([(t, round(x), round(y)) for t, x, y in pts
                   if y0 - 8000 <= y <= y1 + 8000 and x0 - 8000 <= x <= x1 + 8000])
    print(f"--- {vid} bbox {[round(v) for v in v['bbox_mm']]}  轴号文字(含±8m边距) n={len(band)}")
    for b in band[:16]:
        print("   ", b)
