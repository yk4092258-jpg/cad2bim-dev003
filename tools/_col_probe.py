import sys
import numpy as np
import cv2

sys.path.insert(0, "tools")
import png2svg_eval as ev

for q in ["006", "009", "010"]:
    W, H, E = ev._elements(f"data/sample_png2svg/{q}/reference.svg")
    cc = [e for e in E if e["cls"] == "concrete_column"]
    kinds = {}
    for e in cc:
        kinds[e["kind"]] = kinds.get(e["kind"], 0) + 1
    print(f"--- {q} concrete_column n={len(cc)} kinds={kinds}")
    lens = []
    for e in cc:
        g = e["geom"]
        if e["kind"] == "line":
            lens.append(float(np.hypot(g[1][0] - g[0][0], g[1][1] - g[0][1])))
    if lens:
        arr = np.array(lens)
        print("line len pct:", [round(float(np.percentile(arr, p)), 1) for p in (5, 50, 95)],
              "min", round(arr.min(), 1), "max", round(arr.max(), 1))
    if cc:
        e = cc[0]
        g = e["geom"]
        if e["kind"] == "line":
            xs = [g[0][0], g[1][0]]
            ys = [g[0][1], g[1][1]]
        else:
            xs = [g[1] - g[3], g[1] + g[3]]
            ys = [g[2] - g[3], g[2] + g[3]]
        x0, x1 = int(min(xs)) - 35, int(max(xs)) + 35
        y0, y1 = int(min(ys)) - 35, int(max(ys)) + 35
        img = cv2.imread(f"data/sample_png2svg/{q}/input/drawing.png", cv2.IMREAD_GRAYSCALE)
        crop = img[max(0, y0):y1, max(0, x0):x1]
        ink = ((crop < 160).astype(np.uint8)) * 255
        print("crop", crop.shape, "ink_frac", round(float((ink > 0).mean()), 3))
        big = cv2.resize(ink, (60, 30), interpolation=cv2.INTER_AREA)
        for row in big:
            print("".join("#" if v > 120 else ("+" if v > 30 else ".") for v in row))