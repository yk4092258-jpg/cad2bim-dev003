import sys
import numpy as np

sys.path.insert(0, "tools")
import png2svg_eval as ev

W1, H1, R = ev._elements("data/sample_png2svg/001/reference.svg")
W2, H2, C = ev._elements("artifacts/cand8/001.svg")
rg = [e for e in R if e["cls"] == "grid" and e["kind"] == "line"]
cg = [e for e in C if e["cls"] == "grid" and e["kind"] == "line"]
print("REF grid lines:")
for e in rg[:12]:
    (x1, y1), (x2, y2) = e["geom"]
    print("   (%.0f,%.0f)-(%.0f,%.0f) len=%.0f" % (x1, y1, x2, y2, np.hypot(x2 - x1, y2 - y1)))
print("CAND grid lines:")
for e in cg[:12]:
    (x1, y1), (x2, y2) = e["geom"]
    print("   (%.0f,%.0f)-(%.0f,%.0f) len=%.0f" % (x1, y1, x2, y2, np.hypot(x2 - x1, y2 - y1)))
# 对每个参考 grid 线，找候选里最近的线（任意类），报距离
from scipy.spatial import cKDTree

allc = np.vstack([ev._samples(e["geom"]) for e in C if e["kind"] != "text"])
ct = cKDTree(allc)
for e in rg[:8]:
    sm = ev._samples(e["geom"])
    d, _ = ct.query(sm, k=1, distance_upper_bound=50)
    print("ref grid @%.0f: cov@4px=%.2f cov@10px=%.2f med_d=%.1f" % (
        (e["geom"][0][0] + e["geom"][1][0]) / 2,
        float(np.mean(np.isfinite(d) & (d <= 4))),
        float(np.mean(np.isfinite(d))),
        float(np.median(d[np.isfinite(d)])) if np.isfinite(d).any() else -1))