import sys
import numpy as np
from scipy.spatial import cKDTree

sys.path.insert(0, "tools")
import png2svg_eval as ev

W1, H1, R = ev._elements("data/sample_png2svg/001/reference.svg")
W2, H2, C = ev._elements("artifacts/cand9/001.svg")
refs = [e for e in R if e["cls"] == "grid" and e["kind"] != "text"]
cands = [e for e in C if e["cls"] == "grid" and e["kind"] != "text"]
print("n_ref_grid", len(refs), "n_cand_grid", len(cands))
rp = np.vstack([ev._samples(r["geom"]) for r in refs])
cp = np.vstack([ev._samples(c["geom"]) for c in cands])
rt, ct = cKDTree(rp), cKDTree(cp)
tol = ev.TOL

for i, r in enumerate(refs[:6]):
    sm = ev._samples(r["geom"])
    d, _ = rt.query(sm, k=1, distance_upper_bound=tol)  # sanity ~0
    d2, _ = ct.query(sm, k=1, distance_upper_bound=tol)
    (x1, y1), (x2, y2) = r["geom"]
    print("ref%d (%.0f,%.0f)-(%.0f,%.0f) cov_by_cand_grid=%.2f" % (
        i, x1, y1, x2, y2, float(np.mean(np.isfinite(d2)))))
for j, c in enumerate(cands[:6]):
    sm = ev._samples(c["geom"])
    d, _ = rt.query(sm, k=1, distance_upper_bound=tol)
    (x1, y1), (x2, y2) = c["geom"]
    print("cand%d (%.0f,%.0f)-(%.0f,%.0f) cov_by_ref_grid=%.2f" % (
        j, x1, y1, x2, y2, float(np.mean(np.isfinite(d)))))