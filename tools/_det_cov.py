import sys
import numpy as np
from scipy.spatial import cKDTree

sys.path.insert(0, "tools")
import png2svg_eval as ev

q = sys.argv[1] if len(sys.argv) > 1 else "001"
W1, H1, R = ev._elements(f"data/sample_png2svg/{q}/reference.svg")
W2, H2, C = ev._elements(f"artifacts/cand/{q}.svg")

cand_pts = []
for e in C:
    if e["kind"] == "text":
        continue
    cand_pts.append(ev._samples(e["geom"]))
cand_pts = np.vstack(cand_pts)
ct = cKDTree(cand_pts)

by_cls = {}
for e in R:
    if e["kind"] == "text" or not e["cls"]:
        continue
    sm = ev._samples(e["geom"])
    d, _ = ct.query(sm, k=1, distance_upper_bound=4.0)
    cov = float(np.mean(np.isfinite(d)))
    by_cls.setdefault(e["cls"], []).append((cov, e))

print(f"q={q} 参考几何按类的『被候选任意线覆盖』比例（检测召回上限）")
for cls, rows in sorted(by_cls.items(), key=lambda kv: -len(kv[1])):
    covs = np.array([r[0] for r in rows])
    good = float(np.mean(covs >= 0.85))
    lens = []
    for _, e in rows:
        g = e["geom"]
        if e["kind"] == "line":
            lens.append(float(np.hypot(g[1][0] - g[0][0], g[1][1] - g[0][1])))
    med = round(float(np.median(lens)), 1) if lens else None
    print(f"  {cls:22s} n={len(rows):5d} covered>=85%: {good:5.1%}  中位长={med}")