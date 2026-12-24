import math
import re

import ezdxf

doc = ezdxf.readfile("data/preliminary/010/input/architecture.dxf")
msp = doc.modelspace()
RE = re.compile(r"^([A-K]|1\d?|[0-9])$")
x0, y0, x1, y1 = -14010, -91581, 2731, -48414

# 1) B1 内所有轴号类文字（含 INSERT 属性）
found = []
for e in msp:
    t = e.dxftype()
    if t in ("TEXT", "MTEXT"):
        s = ((e.dxf.text if t == "TEXT" else e.text) or "").strip()
        if RE.match(s):
            p = e.dxf.insert
            if x0 - 8000 <= p.x <= x1 + 8000 and y0 <= p.y <= y1:
                found.append((s, round(p.x), round(p.y), "TXT", e.dxf.layer))
    elif t == "INSERT":
        p = e.dxf.insert
        if not (x0 - 8000 <= p.x <= x1 + 8000 and y0 <= p.y <= y1):
            continue
        for a in e.attribs:
            s = (a.dxf.text or "").strip()
            if RE.match(s):
                found.append((s, round(p.x), round(p.y), "ATTR", e.dxf.layer))
print("B1 轴号候选:", len(found))
for f in found[:20]:
    print("   ", f)

# 2) B1 内长竖线（任意层，>=8m）
vs, hs = [], []
for e in msp:
    if e.dxftype() != "LINE":
        continue
    s, p = e.dxf.start, e.dxf.end
    mx, my = (s.x + p.x) / 2, (s.y + p.y) / 2
    if not (x0 <= mx <= x1 and y0 <= my <= y1):
        continue
    if abs(p.x - s.x) < 10 and abs(p.y - s.y) >= 8000:
        vs.append((round(mx), round(abs(p.y - s.y)), e.dxf.layer))
    elif abs(p.y - s.y) < 10 and abs(p.x - s.x) >= 8000:
        hs.append((round(my), round(abs(p.x - s.x)), e.dxf.layer))
print("B1 长竖线:", sorted(vs)[:14])
print("B1 长横线:", sorted(hs)[:14])
