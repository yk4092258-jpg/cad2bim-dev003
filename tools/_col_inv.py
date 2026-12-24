import sys
import numpy as np

sys.path.insert(0, "tools")
import png2svg_eval as ev

for q in ["009", "010", "006", "005"]:
    W, H, E = ev._elements(f"data/sample_png2svg/{q}/reference.svg")
    cc = [e for e in E if e["cls"] == "concrete_column"]
    kinds = {}
    for e in cc:
        kinds[e["kind"]] = kinds.get(e["kind"], 0) + 1
    lens = []
    for e in cc:
        g = e["geom"]
        if e["kind"] == "line":
            lens.append(float(np.hypot(g[1][0] - g[0][0], g[1][1] - g[0][1])))
    arr = np.array(lens) if lens else np.array([0])
    print(f"{q}: n={len(cc)} kinds={kinds} len_p5/p50/p95={np.percentile(arr,5):.0f}/{np.percentile(arr,50):.0f}/{np.percentile(arr,95):.0f}")
    # 柱是否成组：取 4 条线看是否围成矩形
    if len(cc) >= 8:
        gs = [e["geom"] for e in cc[:8] if e["kind"] == "line"]
        for g in gs[:8]:
            (x1, y1), (x2, y2) = g
            print(f"    ({x1:.0f},{y1:.0f})-({x2:.0f},{y2:.0f}) len={np.hypot(x2-x1,y2-y1):.0f}")