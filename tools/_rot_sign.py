import math
import sys

sys.path.insert(0, "tools/png2svg")
import extract as X

# 一条 15° 的线段（y 向下坐标系，atan2 角度 = 15）
s = (100.0, 100.0, 100.0 + 100 * math.cos(math.radians(15)), 100.0 + 100 * math.sin(math.radians(15)))
cx, cy = 500.0, 500.0
th = -15.0  # dominant_rotation 对 002 的返回值
for inv in (False, True):
    x1, y1 = X._rot_pt(s[0], s[1], th, cx, cy, inverse=inv)
    x2, y2 = X._rot_pt(s[2], s[3], th, cx, cy, inverse=inv)
    a = math.degrees(math.atan2(y2 - y1, x2 - x1)) % 180
    print("inverse=", inv, "-> angle", round(a, 2))
