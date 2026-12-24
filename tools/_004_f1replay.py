import json
import re
import sys

import ezdxf

sys.path.insert(0, "src")
from cad2bim.views.dxf_utils import (  # noqa: E402
    get_text_content, get_text_candidate_points, is_grid_line_layer,
    is_grid_bubble_layer,
)
from cad2bim.geo.grid_aligner import VALID_AXIS_LABEL_RE  # noqa: E402

q = "004"
doc = ezdxf.readfile(f"data/preliminary/{q}/input/architecture.dxf")
msp = doc.modelspace()
views = json.load(open(f"artifacts/prelim_v1/{q}/views.json", encoding="utf-8"))
vlist = views if isinstance(views, list) else views.get("views", [])
f1 = next(v for v in vlist if v["view_id"] == "F1")
x0, y0, x1, y1 = f1["bbox_mm"]
print("F1 bbox", [round(v) for v in f1["bbox_mm"]])

# 复刻 _extract_axes_in_view 的采集，打印每步来源
v_xs, h_ys = [], []
attribs, circles, texts = [], [], []
for ent in msp:
    et = ent.dxftype()
    ly = ent.dxf.layer
    if et == "LINE" and is_grid_line_layer(ly):
        s, t = ent.dxf.start, ent.dxf.end
        mx, my = (s.x + t.x) * 0.5, (s.y + t.y) * 0.5
        if not (x0 <= mx <= x1 and y0 <= my <= y1):
            continue
        dx, dy = abs(t.x - s.x), abs(t.y - s.y)
        if dx < 10.0 and dy >= 4000.0:
            v_xs.append(round(mx))
        elif dy < 10.0 and dx >= 4000.0:
            h_ys.append(round(my))
    elif et == "INSERT" and ent.attribs:
        p = ent.dxf.insert
        if x0 <= p.x <= x1 and y0 <= p.y <= y1:
            for a in ent.attribs:
                lbl = (a.dxf.text or "").strip()
                if VALID_AXIS_LABEL_RE.match(lbl):
                    attribs.append((lbl, round(p.x), round(p.y), ly))
    elif et == "CIRCLE" and is_grid_bubble_layer(ly):
        r = float(ent.dxf.radius)
        if 120.0 <= r <= 1500.0:
            c = ent.dxf.center
            if x0 <= c.x <= x1 and y0 <= c.y <= y1:
                circles.append((round(c.x), round(c.y), round(r)))
    elif et in ("TEXT", "MTEXT"):
        txt = get_text_content(ent)
        if VALID_AXIS_LABEL_RE.match(txt or ""):
            pts = get_text_candidate_points(ent)
            if pts and any(x0 <= px <= x1 and y0 <= py <= y1 for px, py in pts):
                texts.append((txt, [round(v) for v in pts[0]], ly, round(float(getattr(ent.dxf, "height", 0)))))

print("网格长线: v_xs", sorted(set(v_xs)), "| h_ys", sorted(set(h_ys)))
print("ATTR 轴号:", attribs[:12])
print("气泡圆:", circles[:8])
print("TEXT 轴号:", texts[:12])
