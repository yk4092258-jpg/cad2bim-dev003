import math
import sys
from collections import defaultdict

import numpy as np

sys.path.insert(0, "tools")
sys.path.insert(0, "tools/png2svg")
import png2svg_eval as ev
import extract as X

q = "005"
img, ink = X.load_ink(f"data/sample_png2svg/{q}/input/drawing.png")
line_img, cols, nr, ng = X.split_components(ink)
mseg, hm, vm = X.detect_morph_lines(line_img)
hseg = X.detect_lines(line_img)

def _ang(s):
    return math.degrees(math.atan2(s[3] - s[1], s[2] - s[0])) % 180.0

diag = [s for s in hseg if min(_ang(s), abs(_ang(s) - 90), abs(_ang(s) - 180)) > 8]
segs = X.merge_segments(mseg + diag)
cls, _ = X.classify(segs, [], *ink.shape[:2][::-1])
print("segs:", len(segs), "ann:", cls.count("annotation"), "wall:", cls.count("wall"))

# 复刻 label 阶段的楼梯分组，看候选组在哪一步断掉
by_dir = {}
for i, s in enumerate(segs):
    if cls[i] not in ("annotation", "wall"):
        continue
    L = math.hypot(s[2] - s[0], s[3] - s[1])
    if not (40 <= L <= 500):
        continue
    horiz = abs(s[3] - s[1]) <= abs(s[2] - s[0])
    along = (s[0] + s[2]) / 2 if horiz else (s[1] + s[3]) / 2
    stack = (s[1] + s[3]) / 2 if horiz else (s[0] + s[2]) / 2
    by_dir.setdefault((horiz, int(round(along / 25))), []).append((stack, i))
sizes = sorted(((len(v), k) for k, v in by_dir.items()), reverse=True)[:6]
print("最大桶:", sizes)

# 对最大的几个桶打印 stack 间距，看 8~45 判据是否卡掉
for n, k in sizes[:3]:
    items = sorted(by_dir[k])
    poss = [p for p, _ in items]
    gaps = np.diff(poss)
    inr = [g for g in gaps if 8 <= g <= 45]
    print(f"桶 {k} n={n} gaps中8~45的: {len(inr)}/{len(gaps)} 例 {[round(float(g),1) for g in gaps[:10]]}")
