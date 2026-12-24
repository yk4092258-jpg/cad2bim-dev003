import json
import re
import sys
from collections import Counter, defaultdict

import ezdxf

sys.path.insert(0, "src")
from cad2bim.views.dxf_utils import decode_dxf_escapes, get_text_content  # noqa: E402

LBL = re.compile(r"^(?:[1-9]|1[0-9]|2[0-9]|[A-H])$")

def census(doc, bbox, tag):
    x0, y0, x1, y1 = bbox
    msp = doc.modelspace()
    rows = []
    for e in msp:
        t = e.dxftype()
        if t in ("TEXT", "MTEXT"):
            s = get_text_content(e)
            if LBL.match(s):
                p = e.dxf.insert
                if x0 <= p.x <= x1 and y0 <= p.y <= y1:
                    rows.append((s, round(p.x), round(p.y), round(float(e.dxf.height)), e.dxf.layer, "TXT"))
        elif t == "INSERT":
            p = e.dxf.insert
            if not (x0 <= p.x <= x1 and y0 <= p.y <= y1):
                continue
            for a in e.attribs:
                s = decode_dxf_escapes(a.dxf.get("text", "") or "").strip()
                if LBL.match(s):
                    rows.append((s, round(p.x), round(p.y), round(float(a.dxf.get("height", 0))), e.dxf.layer, "ATTR"))
    print(f"--- {tag} 轴号候选 n={len(rows)}")
    lay = Counter((r[5], r[4]) for r in rows)
    print("    载体/图层:", lay.most_common(8))
    by_lbl = defaultdict(list)
    for r in rows:
        by_lbl[r[0]].append(r)
    for k in sorted(by_lbl)[:14]:
        v = by_lbl[k]
        print(f"    {k}: n={len(v)} 例 {v[0][1:4]} layer={v[0][4]}/{v[0][5]}")

arch = ezdxf.readfile("data/preliminary/004/input/architecture.dxf")
st = ezdxf.readfile("data/preliminary/004/input/structure.dxf")

views = json.load(open("artifacts/prelim_v1/004/views.json", encoding="utf-8"))
vlist = views if isinstance(views, list) else views.get("views", [])
f1 = next((v for v in vlist if v["view_id"] == "F1"), None)
if f1:
    census(arch, f1["bbox_mm"], "arch F1 " + str([round(x) for x in f1["bbox_mm"]]))

# ST-18 三~四层梁配筋图：从离线重放拿 bbox（用 detect 函数的 frames 不易取，这里按标题文字位置反推 ±60m）
for e in st.modelspace():
    if e.dxftype() == "TEXT":
        s = get_text_content(e)
        if "三~四层梁配筋图" in s or "二层梁配筋图" in s:
            p = e.dxf.insert
            bb = [p.x - 60000, p.y - 60000, p.x + 90000, p.y + 60000]
            print("\n### 标题:", s, "at", round(p.x), round(p.y))
            census(st, bb, "struct " + s)
            break
