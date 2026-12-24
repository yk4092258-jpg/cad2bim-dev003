import re
import sys

import ezdxf

sys.path.insert(0, "src")
from cad2bim.views.dxf_utils import decode_dxf_escapes  # noqa: E402

doc = ezdxf.readfile("data/preliminary/004/input/structure.dxf")
msp = doc.modelspace()
out = open("artifacts/_004_titles.txt", "w", encoding="utf-8")
KEY = re.compile(r"(梁|板|配筋|平法|结构|施工图)")
rows = []
for e in msp:
    if e.dxftype() != "TEXT":
        continue
    s = decode_dxf_escapes(e.dxf.text or "").strip()
    if KEY.search(s) and "图" in s and 3 <= len(s) <= 30:
        p = e.dxf.insert
        rows.append((round(float(e.dxf.height)), round(p.x), round(p.y), s))
rows.sort(reverse=True)
for r in rows[:40]:
    out.write(repr(r) + "\n")
out.close()
print("wrote", len(rows))
