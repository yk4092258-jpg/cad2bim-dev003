import re
from collections import Counter

import ezdxf

doc = ezdxf.readfile("data/preliminary/004/input/structure.dxf")
msp = doc.modelspace()
KEY = re.compile(r"(梁|板|柱|基础|配筋|平法|标高|施工图|平面|说明)")

texts = []
for e in msp:
    t = e.dxftype()
    if t == "TEXT":
        s = (e.dxf.text or "").strip()
        p = e.dxf.insert
        texts.append((s, round(p.x), round(p.y), round(float(e.dxf.height), 1), e.dxf.layer))
    elif t == "MTEXT":
        s = (e.text or "").strip()
        p = e.dxf.insert
        try:
            hh = float(e.dxf.char_height)
        except Exception:  # noqa: BLE001
            hh = 0.0
        texts.append((s, round(p.x), round(p.y), round(hh, 1), e.dxf.layer))

print("total texts:", len(texts))
kw = [t for t in texts if KEY.search(t[0])]
print("keyword hits:", len(kw))
hs = Counter(t[3] for t in kw)
print("height dist:", hs.most_common(8))
big = sorted(kw, key=lambda a: -a[3])[:14]
for b in big:
    print("   ", b)
# 图层分布
ly = Counter(t[4] for t in kw)
print("layers:", ly.most_common(8))
# 图框块
ins = Counter(e.dxf.name for e in msp if e.dxftype() == "INSERT")
print("inserts:", ins.most_common(8))
