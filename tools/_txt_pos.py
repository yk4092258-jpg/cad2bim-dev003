import sys
import math
import numpy as np

sys.path.insert(0, "tools")
import png2svg_eval as ev

W, H, E = ev._elements("data/sample_png2svg/009/reference.svg")
W2, H2, C = ev._elements("artifacts/cand_ocr2/009.svg")
rt = [e for e in E if e["kind"] == "text"]
ct = [e for e in C if e["kind"] == "text"]
import re

def norm(s):
    return re.sub(r"\s+", "", s)

ctn = {}
for e in ct:
    ctn.setdefault(norm(e["geom"][3]), []).append(e["geom"])

dists = []
for e in rt[:20]:
    _, x, y, txt, fs = e["geom"]
    key = norm(txt)
    if key not in ctn:
        continue
    best = min(math.hypot(x - g[1], y - g[2]) for g in ctn[key])
    dists.append((round(best, 1), key[:10], round(x), round(y), fs))
dists.sort()
print("matched-content position distances (sorted):")
for d in dists[:16]:
    print("  ", d)