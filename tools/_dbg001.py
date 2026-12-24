import sys

import cv2
import numpy as np

sys.path.insert(0, "tools")
import png2svg_eval as ev

png = sys.argv[1] if len(sys.argv) > 1 else "data/sample_png2svg/001/input/drawing.png"
ref = sys.argv[2] if len(sys.argv) > 2 else "data/sample_png2svg/001/reference.svg"
cand = sys.argv[3] if len(sys.argv) > 3 else "artifacts/cand/001.svg"

img = cv2.imread(png, cv2.IMREAD_GRAYSCALE)
ink = img < 160
ys, xs = np.where(ink)
print("ink bbox", xs.min(), ys.min(), xs.max(), ys.max(), "frac", round(float(ink.mean()), 4))
print("border ink: top", int(ink[:50].sum()), "bottom", int(ink[-50:].sum()),
      "left", int(ink[:, :50].sum()), "right", int(ink[:, -50:].sum()))

W1, H1, R = ev._elements(ref)
W2, H2, C = ev._elements(cand)
print("ref", W1, H1, "elems", len(R), "cand", W2, H2, "elems", len(C))


def bbox(elems):
    xs, ys = [], []
    for e in elems:
        g = e["geom"]
        if isinstance(g, tuple) and len(g) == 4 and isinstance(g[0], str):
            xs += [g[1], g[1]]
            ys += [g[2], g[2]]
        elif isinstance(g, tuple) and len(g) == 4 and g[0] == "circle":
            cx, cy, r = g[1], g[2], g[3]
            xs += [cx - r, cx + r]
            ys += [cy - r, cy + r]
        else:
            for p in g:
                xs.append(p[0])
                ys.append(p[1])
    return (min(xs), min(ys), max(xs), max(ys)) if xs else None


print("ref bbox", bbox([e for e in R if e["kind"] != "text"]))
print("cand bbox", bbox([e for e in C if e["kind"] != "text"]))
from collections import Counter

print("ref classes", Counter(e["cls"] for e in R))
print("cand classes", Counter(e["cls"] for e in C))