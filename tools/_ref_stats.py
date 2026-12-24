import sys
import numpy as np

sys.path.insert(0, "tools")
import png2svg_eval as ev

for q in sys.argv[1:] or ["001"]:
    W, H, E = ev._elements(f"data/sample_png2svg/{q}/reference.svg")
    circles = [e["geom"] for e in E if e["kind"] == "circle"]
    lines = [e["geom"] for e in E if e["kind"] == "line"]
    paths = [e for e in E if e["kind"] == "path"]
    lens = np.array([np.hypot(b[0] - a[0], b[1] - a[1]) for a, b in lines])
    ang = np.array([abs(np.degrees(np.arctan2(b[1] - a[1], b[0] - a[0]))) % 180 for a, b in lines])
    print(f"--- {q} W={W} H={H}")
    print("circles n=", len(circles), "r:", sorted(round(c[3], 1) for c in circles)[:40])
    print("line len pct:", [round(float(np.percentile(lens, p)), 1) for p in (5, 25, 50, 75, 95)])
    print("axis-aligned:", int(((ang < 1) | (ang > 179) | (np.abs(ang - 90) < 1)).sum()), "/", len(lines))
    print("paths n=", len(paths), "cls:", [p["cls"] for p in paths][:12])
    # 短线(<20px)占比：Hough 抓不到的碎片
    print("short<20:", int((lens < 20).sum()), "short<40:", int((lens < 40).sum()))