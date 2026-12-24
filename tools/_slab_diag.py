import sys

import ifcopenshell
import ifcopenshell.geom as geom
import numpy as np

def scale_mm(m):
    for ua in m.by_type("IfcUnitAssignment"):
        for u in ua.Units:
            if u.is_a("IfcSIUnit") and u.UnitType == "LENGTHUNIT":
                p = u.Prefix
                return {"MILLI": 1.0, "CENTI": 10.0, "DECI": 100.0}.get(p, 1000.0 if p is None else 1.0)
    return 1.0

for label, path in [("REF", sys.argv[1]), ("CAND", sys.argv[2])]:
    m = ifcopenshell.open(path)
    sc = scale_mm(m)
    s = geom.settings()
    sizes, zrange = [], []
    n = 0
    for e in m.by_type("IfcSlab"):
        try:
            shp = geom.create_shape(s, e)
            v = np.asarray(shp.geometry.verts).reshape(-1, 3) * sc
        except Exception:  # noqa: BLE001
            continue
        n += 1
        d = v.max(0) - v.min(0)
        sizes.append((round(d[0]), round(d[1]), round(d[2])))
        zrange.append((round(v[:, 2].min()), round(v[:, 2].max())))
    arr = np.array([[a, b] for a, b, _ in sizes]) if sizes else np.zeros((1, 2))
    print(f"{label}: slabs={n} 平面尺寸中位={np.median(arr[:,0]):.0f}x{np.median(arr[:,1]):.0f}mm "
          f"p90={np.percentile(arr[:,0],90):.0f}x{np.percentile(arr[:,1],90):.0f} "
          f"厚度中位={np.median([c for _,_,c in sizes]):.0f}mm")
    if zrange:
        zs = sorted(zrange)
        print("   z 层分布(去重):", sorted(set(zs))[:10])
