"""重跑 prelim PNG2SVG 剩余题目（跳过已存在的输出）。"""
import os
import sys
import time

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "png2svg"))
import extract as X  # noqa: E402

root = "data/preliminary_png2svg"
outd = "artifacts/png2svg_prelim"
os.makedirs(outd, exist_ok=True)
for q in sorted(os.listdir(root)):
    png = os.path.join(root, q, "input", "drawing.png")
    out = os.path.join(outd, q + ".svg")
    if not (os.path.isdir(os.path.join(root, q)) and os.path.isfile(png)):
        continue
    if os.path.isfile(out):
        print("skip", q, flush=True)
        continue
    t0 = time.time()
    W, H, nl, nc, ncol, nglyph, ntext = X.run_one(png, out, 160, ocr=True)
    print("%s %dx%d lines=%d circles=%d cols=%d text=%d %.0fs" % (q, W, H, nl, nc, ncol, ntext, time.time() - t0), flush=True)
print("DONE", flush=True)
