import sys
import numpy as np
import cv2

sys.path.insert(0, "tools")
import png2svg_eval as ev

q = sys.argv[1] if len(sys.argv) > 1 else "001"
cls = sys.argv[2] if len(sys.argv) > 2 else "double_leaf_door"
W, H, E = ev._elements(f"data/sample_png2svg/{q}/reference.svg")
tgt = [e for e in E if e["cls"] == cls and e["kind"] == "line"]
img = cv2.imread(f"data/sample_png2svg/{q}/input/drawing.png", cv2.IMREAD_GRAYSCALE)
ink = ((img < 160).astype(np.uint8))
n, lab, stats, _ = cv2.connectedComponentsWithStats(ink, 8)
print(f"{q}/{cls}: {len(tgt)} lines")
for e in tgt[:6]:
    (x1, y1), (x2, y2) = e["geom"]
    x, y = int((x1 + x2) / 2), int((y1 + y2) / 2)
    cid = lab[y, x]
    sx, sy, sw, sh, sa = stats[cid]
    print(f"  mid({x},{y}) comp={cid} bbox={sw}x{sh} area={sa}")