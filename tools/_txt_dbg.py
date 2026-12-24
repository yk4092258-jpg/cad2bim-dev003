import math
import re
import sys

sys.path.insert(0, "tools")
import png2svg_eval as ev

q = sys.argv[1] if len(sys.argv) > 1 else "008"
W, H, E = ev._elements(f"data/sample_png2svg/{q}/reference.svg")
W2, H2, C = ev._elements(f"artifacts/cand_ocr2/{q}.svg")
rt = [e["geom"] for e in E if e["kind"] == "text"]
ct = [e["geom"] for e in C if e["kind"] == "text"]


def norm(s):
    return re.sub(r"\s+", "", s)


ctn = {}
for g in ct:
    ctn.setdefault(norm(g[3]), []).append(g)

hit = 0
dists = []
for g in rt:
    key = norm(g[3])
    if key in ctn:
        hit += 1
        d = min(math.hypot(g[1] - u[1], g[2] - u[2]) for u in ctn[key])
        dists.append(d)
import numpy as np

arr = np.array(dists) if dists else np.array([np.nan])
print(f"{q}: ref={len(rt)} cand={len(ct)} content_hits={hit}")
if dists:
    print("dist pct: p25=%.0f p50=%.0f p75=%.0f (tol=max(20,0.5fs))" % tuple(np.nanpercentile(arr, [25, 50, 75])))
    print("ref fs 样例", [round(g[4], 1) for g in rt[:6]], " cand fs 样例", [round(g[4], 1) for g in ct[:6]])
    print("样例 ref_xy:", [(round(g[1]), round(g[2])) for g in rt[:4]], "vs cand_xy:", [(round(u[1]), round(u[2])) for u in ct[:4]])