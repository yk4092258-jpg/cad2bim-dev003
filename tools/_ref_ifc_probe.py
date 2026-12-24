import sys
from collections import Counter

import ifcopenshell

p = sys.argv[1] if len(sys.argv) > 1 else "data/sample/001/reference.ifc"
m = ifcopenshell.open(p)
print("schema:", m.schema)
cnt = Counter(e.is_a() for e in m)
for k, v in cnt.most_common(18):
    print(f"  {k:36s} {v}")

prods = [e for e in m.by_type("IfcProduct") if e.is_a() in (
    "IfcWall", "IfcWallStandardCase", "IfcColumn", "IfcBeam", "IfcSlab",
    "IfcDoor", "IfcWindow", "IfcStair", "IfcStairFlight", "IfcRailing", "IfcPlate", "IfcFooting")]
print("products of interest:", len(prods))
kinds = Counter(e.is_a() for e in prods)
print("kinds:", dict(kinds))
# 几何表示类型
reps = Counter()
for e in prods[:200]:
    r = e.Representation
    if r is None:
        reps["None"] += 1
        continue
    for it in r.Representations:
        reps[it.RepresentationType + "/" + ",".join(x.is_a() for x in it.Items[:1])] += 1
print("reps:", reps.most_common(8))
# 坐标范围（用 placement 近似）
import itertools
xs, ys, zs = [], [], []
for e in prods:
    try:
        o = e.ObjectPlacement
        while o is not None and not hasattr(o, "RelativeLocation"):
            o = o.PlacementRelTo
        if o is not None and o.RelativeLocation:
            c = o.RelativeLocation.Coordinates
            xs.append(c[0]); ys.append(c[1]); zs.append(c[2])
    except Exception:
        pass
if xs:
    print("bbox(placement):", round(min(xs)), round(max(xs)), "|", round(min(ys)), round(max(ys)), "|", round(min(zs)), round(max(zs)))
