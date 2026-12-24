import json
import re
import sys

import ezdxf

q = "004"
doc = ezdxf.readfile(f"data/preliminary/{q}/input/structure.dxf")
msp = doc.modelspace()

# 图框级标题：找含"图"/"平面"/"施工图"的大字
KEY = re.compile(r"(梁|板|柱|基础|配筋|平法|施工图|平面)")
cands = []
for e in msp:
    t = e.dxftype()
    if t == "TEXT":
        s = (e.dxf.text or "").strip()
        if len(s) >= 4 and KEY.search(s) and float(e.dxf.height) >= 250:
            p = e.dxf.insert
            cands.append((round(p.x), round(p.y), round(float(e.dxf.height)), s[:44]))
    elif t == "MTEXT":
        s = (e.text or "").strip()
        if len(s) >= 4 and KEY.search(s):
            p = e.dxf.insert
            cands.append((round(p.x), round(p.y), round(float(e.dxf.height)), s[:44]))
cands.sort(key=lambda a: (a[1], a[0]))
print("大字标题候选:", len(cands))
for c in cands[:24]:
    print("   ", c)

# 已检测视图（views.json 里结构视图）
try:
    views = json.load(open(f"artifacts/prelim_v1/{q}/views.json", encoding="utf-8"))
    vlist = views if isinstance(views, list) else views.get("views", [])
    print("--- views.json ---")
    for v in vlist:
        print("   ", v.get("view_id"), v.get("discipline"), v.get("title_text"), [round(x) for x in v["bbox_mm"][:2]])
except FileNotFoundError:
    print("no views.json")
