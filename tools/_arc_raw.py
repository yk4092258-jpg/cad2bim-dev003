import math
import re
import sys

import numpy as np

sys.path.insert(0, "tools")
import png2svg_eval as ev

q = "001"
raw = open(f"data/sample_png2svg/{q}/reference.svg", encoding="utf-8").read()
tags = re.findall(r'<path[^>]*data-semantic-name="double_leaf_door"[^>]*>', raw)
print("double_leaf path tags:", len(tags))
for t in tags[:4]:
    d = re.search(r'[ "\']d="([^"]+)"', t).group(1)
    print("  d:", d[:150])
W, H, E = ev._elements(f"data/sample_png2svg/{q}/reference.svg")
dp = [e for e in E if e["cls"] == "double_leaf_door" and e["kind"] == "path"]
for e in dp[:3]:
    pts = np.asarray(e["geom"])
    print("  samples first/last:", pts[0].round(1), pts[-1].round(1), "n=", len(pts))
    span = pts.max(0) - pts.min(0)
    print("  bbox span:", span.round(1))
