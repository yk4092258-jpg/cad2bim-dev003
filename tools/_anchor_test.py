import math
import re
import sys

sys.path.insert(0, "tools")
import png2svg_eval as ev
import numpy as np

q = sys.argv[1] if len(sys.argv) > 1 else "008"
W, H, E = ev._elements(f"data/sample_png2svg/{q}/reference.svg")
W2, H2, C = ev._elements(f"artifacts/cand_ocr2/{q}.svg")
rt = [e["geom"] for e in E if e["kind"] == "text"]
ct = [e["geom"] for e in C if e["kind"] == "text"]


def norm(s):
    return re.sub(r"\s+", "", s)


# 候选锚点变体：我的 geom=(kind,x,y,txt,fs)，x=left, y=bottom-0.15h, h=fs
def cands_for(mode):
    out = []
    for (k, x, y, s, fs) in ct:
        h = fs
        if mode == "as-is":
            out.append((x, y))
        elif mode == "center":
            out.append((x + len(norm(s)) * fs * 0.3, y - h / 2))
        elif mode == "topleft":
            out.append((x, y + 0.85 * h))
        elif mode == "bottom":
            out.append((x, y + 0.15 * h))
        elif mode == "left-mid":
            out.append((x, y - 0.35 * h))
    return out


for mode in ("as-is", "center", "topleft", "bottom", "left-mid"):
    cp = cands_for(mode)
    dists = []
    for g in rt:
        key = norm(g[3])
        best = 1e9
        for j, (cx, cy) in enumerate(cp):
            if norm(ct[j][3]) != key:
                continue
            d = math.hypot(g[1] - cx, g[2] - cy)
            if d < best:
                best = d
        if best < 1e9:
            dists.append(best)
    arr = np.array(dists)
    within20 = float(np.mean(arr <= 20)) if len(arr) else 0
    print(f"{mode:10s} n={len(dists):4d} p25={np.percentile(arr,25) if len(arr) else -1:6.1f} p50={np.median(arr) if len(arr) else -1:6.1f} <=20px: {within20:.2f}")