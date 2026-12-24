import os
import sys

import cv2
import numpy as np

p = sys.argv[1] if len(sys.argv) > 1 else "data/preliminary_png2svg/001/input/drawing.png"
img = cv2.imread(p, cv2.IMREAD_GRAYSCALE)
print("shape", img.shape, "dtype", img.dtype)
print("min/max", int(img.min()), int(img.max()))
ink = img < 128
print("ink_frac", round(float(ink.mean()), 4))
hist = np.histogram(img, bins=8, range=(0, 256))[0]
print("hist8", hist.tolist())
print("unique_gray_sample", np.unique(img)[:20], "...", np.unique(img)[-10:])

# 行/列方向的暗像素投影，看是否大量水平/垂直线
rows = ink.sum(axis=1)
cols = ink.sum(axis=0)
print("rows_max", int(rows.max()), "cols_max", int(cols.max()))
print("row_peaks", np.argsort(rows)[-10:][::-1].tolist())
print("col_peaks", np.argsort(cols)[-10:][::-1].tolist())

prev = cv2.resize(img, (1100, int(1100 * img.shape[0] / img.shape[1])), interpolation=cv2.INTER_AREA)
out = "artifacts/preview_%s.png" % os.path.basename(os.path.dirname(os.path.dirname(p)))
cv2.imwrite(out, prev)
print("preview", out, os.path.getsize(out))