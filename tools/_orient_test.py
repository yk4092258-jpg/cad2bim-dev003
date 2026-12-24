import ifcopenshell
import ifcopenshell.geom as geom
import numpy as np
from scipy.spatial import cKDTree

s = geom.settings()

def cloud(path):
    m = ifcopenshell.open(path)
    pts = []
    for cls in ("IfcWall", "IfcColumn", "IfcBeam"):
        for e in m.by_type(cls):
            try:
                v = np.asarray(geom.create_shape(s, e).geometry.verts).reshape(-1, 3)
            except Exception:  # noqa: BLE001
                continue
            if len(v):
                pts.append(v[:: max(1, len(v) // 40)])
    return np.vstack(pts) * 1000.0

R = cloud("data/sample/001/reference.ifc")
C = cloud("artifacts/sample_smoke/001/001.ifc")
print("ref pts", R.shape, "cand pts", C.shape)

transforms = {
    "identity": lambda a: a,
    "swapXY": lambda a: a[:, [1, 0, 2]],
    "mirrorX": lambda a: a * [-1, 1, 1],
    "mirrorY": lambda a: a * [1, -1, 1],
    "swap+mirrorX": lambda a: a[:, [1, 0, 2]] * [-1, 1, 1],
    "swap+mirrorY": lambda a: a[:, [1, 0, 2]] * [1, -1, 1],
    "rot180": lambda a: a * [-1, -1, 1],
}
rt = cKDTree(R)
for name, f in transforms.items():
    Cf = f(C)
    # 先粗对齐质心，再测分位数（区分"朝向错"与"平移偏"）
    d0 = (rt.query(Cf, k=1)[0])
    shift = Cf.mean(0) - R.mean(0)
    d1 = rt.query(Cf - shift, k=1)[0]
    print(f"{name:14s} raw p50={np.median(d0):7.0f} | 质心对齐后 p50={np.median(d1):7.1f} p90={np.percentile(d1,90):7.1f} mm")
