import sys
import numpy as np

sys.path.insert(0, "tools")
import png2svg_eval as ev

for q in ("005", "002"):
    W, H, E = ev._elements(f"data/sample_png2svg/{q}/reference.svg")
    st = [e for e in E if e["cls"] == "stairs" and e["kind"] == "line"]
    if not st:
        print(q, "no stairs lines"); continue
    lens, horiz = [], 0
    ys_by_x = {}
    for e in st:
        (x1, y1), (x2, y2) = e["geom"]
        L = float(np.hypot(x2 - x1, y2 - y1))
        lens.append(L)
        if abs(y2 - y1) <= abs(x2 - x1):
            horiz += 1
            ys_by_x.setdefault(round((x1 + x2) / 2 / 30), []).append((y1 + y2) / 2)
    arr = np.array(lens)
    gaps = []
    for v in ys_by_x.values():
        v = sorted(v)
        gaps += [b - a for a, b in zip(v, v[1:]) if 2 < b - a < 80]
    g = np.array(gaps) if gaps else np.array([np.nan])
    print(f"{q}: stairs n={len(st)} horiz={horiz} len p10/p50/p90={np.percentile(arr,10):.0f}/{np.percentile(arr,50):.0f}/{np.percentile(arr,90):.0f} gap p50={np.nanmedian(g):.1f} n_gaps={len(g)}")
