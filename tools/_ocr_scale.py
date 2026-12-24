import math
import re
import sys
import time

import cv2
import numpy as np

sys.path.insert(0, "tools")
sys.path.insert(0, "tools/png2svg")
import png2svg_eval as ev
import extract as X

q = sys.argv[1] if len(sys.argv) > 1 else "006"
scale = float(sys.argv[2]) if len(sys.argv) > 2 else 2.0
tile, stride = 1200, 1000
ocr = X.get_ocr()
img = cv2.imread(f"data/sample_png2svg/{q}/input/drawing.png", cv2.IMREAD_GRAYSCALE)
H, W = img.shape
out = []
t0 = time.time()
ys0 = 0
while ys0 < H:
    xs0 = 0
    while xs0 < W:
        sub = img[ys0:min(ys0 + tile, H), xs0:min(xs0 + tile, W)]
        if scale != 1.0:
            sub = cv2.resize(sub, None, fx=scale, fy=scale, interpolation=cv2.INTER_CUBIC)
        if sub.shape[0] < 20 or sub.shape[1] < 20:
            xs0 += stride
            continue
        result, _ = ocr(sub)
        for box, txt, score in (result or []):
            if float(score) < 0.4:
                continue
            bx = [p[0] / scale + xs0 for p in box]
            by = [p[1] / scale + ys0 for p in box]
            h = max(by) - min(by)
            out.append(((min(bx) + max(bx)) / 2.0, max(by) - 0.15 * h, h, str(txt).strip()))
        if xs0 + tile >= W:
            break
        xs0 += stride
    if ys0 + tile >= H:
        break
    ys0 += stride

W2, H2, E = ev._elements(f"data/sample_png2svg/{q}/reference.svg")
rt = [e["geom"] for e in E if e["kind"] == "text"]


def norm(s):
    return re.sub(r"\s+", "", s)


keys = {norm(g[3]) for g in rt}
mykeys = {norm(t[3]) for t in out}
print(f"{q} scale={scale}: n_text={len(out)} in {time.time()-t0:.0f}s | content overlap={len(mykeys & keys)}/{len(keys)}")