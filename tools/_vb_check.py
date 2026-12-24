import glob
import os
import re

import cv2

ok = bad = 0
for f in sorted(glob.glob("artifacts/png2svg_prelim/*.svg")):
    q = os.path.basename(f)[:-4]
    png = f"data/preliminary_png2svg/{q}/input/drawing.png"
    img = cv2.imread(png)
    head = open(f, encoding="utf-8").read(300)
    vb = re.search(r'viewBox="0 0 (\d+) (\d+)"', head)
    if img is not None and vb:
        h, w = img.shape[:2]
        if (int(vb.group(1)), int(vb.group(2))) == (w, h):
            ok += 1
        else:
            bad += 1
            print("MISMATCH", q, (w, h), "vs", vb.groups())
print("viewBox==PNG:", ok, "mismatch:", bad)