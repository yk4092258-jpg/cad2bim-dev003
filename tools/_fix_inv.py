import sys
import numpy as np

sys.path.insert(0, "tools")
import png2svg_eval as ev

for q, cls in [("005", "sink"), ("005", "bathtub"), ("004", "sink"), ("005", "single_leaf_door"), ("001", "double_leaf_door")]:
    W, H, E = ev._elements(f"data/sample_png2svg/{q}/reference.svg")
    tg = [e for e in E if e["cls"] == cls]
    kinds = {}
    for e in tg:
        kinds[e["kind"]] = kinds.get(e["kind"], 0) + 1
    lens = []
    for e in tg:
        g = e["geom"]
        if e["kind"] == "line":
            lens.append(float(np.hypot(g[1][0] - g[0][0], g[1][1] - g[0][1])))
        elif e["kind"] == "path":
            pts = np.asarray(g)
            lens.append(float(np.linalg.norm(pts.max(0) - pts.min(0))))
    arr = np.array(lens) if lens else np.array([0.0])
    print(f"{q}/{cls}: n={len(tg)} kinds={kinds} span p25/p50/p75={np.percentile(arr,25):.0f}/{np.percentile(arr,50):.0f}/{np.percentile(arr,75):.0f}")