import math
import re
import sys

import numpy as np

sys.path.insert(0, "tools")
import png2svg_eval as ev

q = sys.argv[1] if len(sys.argv) > 1 else "008"
W, H, E = ev._elements(f"data/sample_png2svg/{q}/reference.svg")
W2, H2, C = ev._elements(f"artifacts/cand_ocr2/{q}.svg")
rt = [e for e in E if e["kind"] == "text"]
ct = [e for e in C if e["kind"] == "text"]


def norm(s):
    return re.sub(r"\s+", "", s)


rows = []
for e in rt:
    _, rx, ry, rtxt, rfs = e["geom"]
    key = norm(rtxt)
    best, bd = None, 1e9
    for c in ct:
        _, cx, cy, ctxt, cfs = c["geom"]
        if norm(ctxt) != key:
            continue
        d = math.hypot(rx - cx, ry - cy)
        if d < bd:
            best, bd = (cx, cy, cfs), d
    if best and bd < 300:
        anchor = e["raw"].get("text-anchor", "start")
        rows.append((rx - best[0], ry - best[1], len(key), rfs, anchor))
        # raw 里 x/y 属性（未变换）与 fs 的关系也看下
arr = np.array([[a, b, n, f] for a, b, n, f, _ in rows])
anch = [r[4] for r in rows]
print(f"{q}: pairs={len(rows)} anchors start/middle = {anch.count('start')}/{anch.count('middle')}")
for lo, hi, lbl in [(0, 0.4, "short<=0.4L"), (0.4, 0.7, "mid"), (0.7, 1.1, "long")]:
    m = (arr[:, 2] >= lo * arr[:, 2].max()) & (arr[:, 2] <= hi * arr[:, 2].max()) if arr[:, 2].max() > 0 else None
sel = arr
print("dx p25/p50/p75:", [round(float(np.percentile(sel[:, 0], p)), 1) for p in (25, 50, 75)])
print("dy p25/p50/p75:", [round(float(np.percentile(sel[:, 1], p)), 1) for p in (25, 50, 75)])
# dx vs len*fs
ratio = sel[:, 0] / np.maximum(1e-9, sel[:, 2] * sel[:, 3])
print("dx/(len*fs) p25/p50/p75:", [round(float(np.percentile(ratio, p)), 3) for p in (25, 50, 75)])
print("fs p50:", float(np.median(sel[:, 3])))