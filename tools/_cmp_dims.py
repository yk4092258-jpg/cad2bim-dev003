import os
import re
import sys

import cv2

root = sys.argv[1] if len(sys.argv) > 1 else "data/sample_png2svg"
for q in sorted(os.listdir(root)):
    d = os.path.join(root, q)
    if not os.path.isdir(d):
        continue
    png = os.path.join(d, "input", "drawing.png")
    svg = os.path.join(d, "reference.svg")
    if not os.path.isfile(png) or not os.path.isfile(svg):
        print(q, "missing", os.path.isfile(png), os.path.isfile(svg))
        continue
    img = cv2.imread(png, cv2.IMREAD_GRAYSCALE)
    txt = open(svg, encoding="utf-8").read(400)
    m = re.search(r'viewBox="([^"]+)"', txt)
    print(q, "png", img.shape[1], "x", img.shape[0], "svg_vb", m.group(1) if m else None)