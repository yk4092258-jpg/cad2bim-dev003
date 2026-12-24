import sys
from collections import Counter

import ezdxf

sys.path.insert(0, "src")
from cad2bim.views.dxf_utils import is_grid_line_layer, is_grid_bubble_layer  # noqa: E402

doc = ezdxf.readfile("data/preliminary/004/input/structure.dxf")
msp = doc.modelspace()
lay_all = Counter()
lay_grid = Counter()
for e in msp:
    if e.dxftype() in ("LINE", "LWPOLYLINE"):
        ly = e.dxf.layer
        lay_all[ly] += 1
        if is_grid_line_layer(ly):
            lay_grid[ly] += 1
print("结构图 LINE/LWPOLY 图层 top:", lay_all.most_common(10))
print("其中判为网格层:", lay_grid.most_common(10))
# 圆（气泡）
circ = Counter(e.dxf.layer for e in msp if e.dxftype() == "CIRCLE")
print("CIRCLE 图层:", circ.most_common(8))
print("CIRCLE 在气泡层:", sum(1 for e in msp if e.dxftype() == "CIRCLE" and is_grid_bubble_layer(e.dxf.layer)))
