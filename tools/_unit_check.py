import ifcopenshell
import ifcopenshell.geom as geom

for label, path in [("REF001", "data/sample/001/reference.ifc"),
                    ("CAND001", "artifacts/sample_smoke/001/001.ifc")]:
    m = ifcopenshell.open(path)
    units = []
    for ua in m.by_type("IfcUnitAssignment"):
        for u in ua.Units:
            if u.is_a("IfcSIUnit") and u.UnitType == "LENGTHUNIT":
                units.append((u.Name, u.Prefix))
    s = geom.settings()
    w = m.by_type("IfcWall")[0] if m.by_type("IfcWall") else m.by_type("IfcWallStandardCase")[0]
    shp = geom.create_shape(s, w)
    vs = list(shp.geometry.verts)[:6]
    print(label, "declared:", units, "| raw first verts:", [round(v, 2) for v in vs])
