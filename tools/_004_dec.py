import re
import sys

import ezdxf

sys.path.insert(0, "src")
from cad2bim.views.dxf_utils import decode_dxf_escapes  # noqa: E402

KEY = re.compile(r"(梁|板|柱|基础|配筋|平法|标高|施工图|平面|说明)")
doc = ezdxf.readfile("data/preliminary/004/input/structure.dxf")
msp = doc.modelspace()
hits = []
for e in msp:
    if e.dxftype() != "TEXT":
        continue
    s = decode_dxf_escapes(e.dxf.text or "").strip()
    if KEY.search(s):
        p = e.dxf.insert
        hits.append((round(float(e.dxf.height)), round(p.x), round(p.y), s[:46]))
hits.sort(reverse=True)
print("decoded keyword hits:", len(hits))
for h in hits[:20]:
    print("   ", h)
