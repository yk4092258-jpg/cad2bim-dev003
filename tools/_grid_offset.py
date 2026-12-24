import sys
import numpy as np

sys.path.insert(0, "tools")
import png2svg_eval as ev

W1, H1, R = ev._elements("data/sample_png2svg/001/reference.svg")
W2, H2, C = ev._elements("artifacts/cand9/001.svg")
# 参考竖 grid 线 x 值（y 中段）
ref_vx = sorted({round(e["geom"][0][0], 1) for e in R
                 if e["cls"] == "grid" and e["kind"] == "line"
                 and abs(e["geom"][0][0] - e["geom"][1][0]) < 2})
cand_vx = sorted({round(e["geom"][0][0], 1) for e in C
                  if e["cls"] == "grid" and e["kind"] == "line"
                  and abs(e["geom"][0][0] - e["geom"][1][0]) < 2})
print("REF vertical grid x:", ref_vx[:20])
print("CAND vertical grid x:", cand_vx[:20])
# 最近距离
for x in ref_vx[:12]:
    if not cand_vx:
        break
    d = min(abs(x - c) for c in cand_vx)
    near = min(cand_vx, key=lambda c: abs(c - x))
    print(f"  ref x={x} -> nearest cand {near} (Δ={round(near-x,1)})")
# y 范围对比
print("REF y-extent of vertical grids:", sorted({(round(e['geom'][0][1]), round(e['geom'][1][1])) for e in R if e['cls']=='grid' and abs(e['geom'][0][0]-e['geom'][1][0])<2})[:6])
print("CAND y-extent:", sorted({(round(e['geom'][0][1]), round(e['geom'][1][1])) for e in C if e['cls']=='grid' and abs(e['geom'][0][0]-e['geom'][1][0])<2})[:6])