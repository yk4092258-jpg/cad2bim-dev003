import sys
import numpy as np

sys.path.insert(0, "tools")
import png2svg_eval as ev

for q in ["008", "009", "010", "006"]:
    W, H, E = ev._elements(f"data/sample_png2svg/{q}/reference.svg")
    bs = [e for e in E if e["cls"] == "concrete_beam" and e["kind"] == "line"]
    if not bs:
        print(q, "no beams")
        continue
    lens = np.array([np.hypot(b[0][0]-a[0], b[0][1]-a[1]) if False else np.hypot(g[1][0]-g[0][0], g[1][1]-g[0][1]) for g in (e["geom"] for e in bs)])
    ang = np.array([np.degrees(np.arctan2(g[1][1]-g[0][1], g[1][0]-g[0][0])) % 180 for g in (e["geom"] for e in bs)])
    ax = int(((ang < 1) | (ang > 179) | (np.abs(ang-90) < 1)).sum())
    print(f"{q}: beam lines n={len(bs)} axis-aligned={ax} len p25/p50/p75={np.percentile(lens,25):.0f}/{np.percentile(lens,50):.0f}/{np.percentile(lens,75):.0f}")
    # 平行对间距：取水平线，按 y 聚类看间距
    hy = sorted({round((e["geom"][0][1]+e["geom"][1][1])/2) for e in bs if abs(e["geom"][0][1]-e["geom"][1][1]) < 2})
    dy = np.diff(hy)
    near = dy[(dy > 8) & (dy < 60)]
    print(f"   水平线层级={len(hy)} 8~60px 相邻间距样本={len(near)} 中位={np.median(near) if len(near) else '-'}")