import json
import sys

import ezdxf

sys.path.insert(0, "src")
from cad2bim.geo.grid_aligner import VALID_AXIS_LABEL_RE  # noqa: E402
from cad2bim.views.dxf_utils import get_text_content, get_text_candidate_points  # noqa: E402

doc = ezdxf.readfile("data/preliminary/004/input/architecture.dxf")
msp = doc.modelspace()
want = {"1", "2", "A", "B"}
locs = []
for e in msp:
    if e.dxftype() in ("TEXT", "MTEXT"):
        t = get_text_content(e)
        if t in want:
            p = get_text_candidate_points(e)
            if p:
                locs.append((t, round(p[0][0]), round(p[0][1]), e.dxf.layer))
    elif e.dxftype() == "INSERT" and e.attribs:
        p = e.dxf.insert
        for a in e.attribs:
            t = (a.dxf.text or "").strip()
            if t in want:
                locs.append((t, round(p.x), round(p.y), "ATTR:" + e.dxf.layer))
print("exact 1/2/A/B hits:", len(locs))
from collections import Counter
cl = Counter((x // 50000 * 50, y // 50000 * 50) for _, x, y, _ in locs)
print("位置簇(50m):", cl.most_common(10))
for l in locs[:16]:
    print("   ", l)
