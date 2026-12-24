import re
import sys
from collections import Counter

import ezdxf

sys.path.insert(0, "src")
from cad2bim.views.dxf_utils import decode_dxf_escapes  # noqa: E402

doc = ezdxf.readfile("data/preliminary/004/input/structure.dxf")
msp = doc.modelspace()
RE_BEAM = re.compile(r"[A-Z]{0,3}KL[\s\-]*\d+", re.I)

bl = []
for e in msp:
    if e.dxftype() == "TEXT":
        s = decode_dxf_escapes(e.dxf.text or "").strip()
        if RE_BEAM.search(s):
            p = e.dxf.insert
            bl.append((float(p.x), float(p.y), s[:30]))
print("beam labels:", len(bl))
cx = Counter(round(x / 50000) * 50 for x, _, _ in bl)
cy = Counter(round(y / 50000) * 50 for _, y, _ in bl)
print("x 簇(50m):", sorted(cx.items())[:12])
print("y 簇(50m):", sorted(cy.items())[:12])

# 每个大簇中心 100m 内的"图"标题
xs = [k for k, v in sorted(cx.items(), key=lambda a: -a[1])[:4] for _ in range(1)]
for X in sorted(set(int(k) for k in [c[0] for c in bl])):
    pass
# 简化：取前 3 个标注点，看附近标题
seen = set()
for bx, by, s0 in bl[:60]:
    key = (round(bx / 40000), round(by / 40000))
    if key in seen:
        continue
    seen.add(key)
    near = []
    for e in msp:
        if e.dxftype() != "TEXT":
            continue
        t = decode_dxf_escapes(e.dxf.text or "").strip()
        if "图" not in t or len(t) < 4 or len(t) > 30:
            continue
        p = e.dxf.insert
        if abs(p.x - bx) < 40000 and abs(p.y - by) < 40000:
            near.append((round(float(e.dxf.height)), t[:26]))
    print(f"label@({round(bx)},{round(by)}) {s0!r} ->", sorted(set(near), reverse=True)[:4])
    if len(seen) >= 5:
        break
