import json
import sys

import ezdxf

sys.path.insert(0, "src")
from cad2bim.geo.grid_aligner import (  # noqa: E402
    _extract_axes_in_view, _collect_axis_lines, _spec_extrapolate_missing,
)

q = sys.argv[1] if len(sys.argv) > 1 else "010"
base = f"artifacts/prelim_v1/{q}"
views = json.load(open(base + "/views.json", encoding="utf-8"))
spec = json.load(open(base + "/spec.json", encoding="utf-8"))
vlist = views if isinstance(views, list) else views.get("views", [])
doc = ezdxf.readfile(f"data/preliminary/{q}/input/architecture.dxf")

req = set(spec["origin_axes"]) | set(spec["pos_x_axes"]) | set(spec["pos_y_axes"])
print("required:", sorted(req))
for v in vlist:
    vid = v.get("view_id")
    if vid not in ("F1", "B1", "F2"):
        continue
    bb = v.get("bbox_mm")
    va, ha = _extract_axes_in_view(doc, bb)
    vx, hy = _collect_axis_lines(doc, bb)
    miss = sorted(req - (set(va) | set(ha)))
    print(f"{vid}: v={list(va)} h={list(ha)} miss={miss} gridlines v={len(vx)} h={len(hy)}")
    va2, ha2 = dict(va), dict(ha)
    added = _spec_extrapolate_missing(miss, va2, ha2, spec, vx, hy)
    print(f"   extrapolated -> {added}  now v={list(va2)} h={list(ha2)}")