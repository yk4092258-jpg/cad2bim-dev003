import collections
import sys

import ezdxf

for f in sys.argv[1:] or ["data/preliminary/005/input/architecture.dxf", "data/preliminary/005/input/structure.dxf"]:
    try:
        doc = ezdxf.readfile(f)
    except Exception as e:  # noqa: BLE001
        print(f, "READ FAIL", repr(e)[:80])
        continue
    hits = []

    def scan(entity, where):
        t = entity.dxftype()
        if t == "TEXT":
            s = (entity.dxf.text or "").strip()
            if "D-" in s or "D－" in s or "D—" in s:
                hits.append((where, t, s, round(entity.dxf.insert.x), round(entity.dxf.insert.y)))
        elif t == "MTEXT":
            s = (entity.text or "").strip()
            if "D-" in s:
                hits.append((where, t, s[:24], round(entity.dxf.insert.x), round(entity.dxf.insert.y)))
        elif t == "INSERT":
            try:
                for a in entity.attribs:
                    s = (a.dxf.text or "").strip()
                    if "D-" in s:
                        hits.append((where, "ATTR", s, round(entity.dxf.insert.x), round(entity.dxf.insert.y)))
            except Exception:  # noqa: BLE001
                pass
            # 块定义内部（炸开看）
            try:
                blk = doc.blocks.get(entity.dxf.name)
                for sub in blk:
                    if sub.dxftype() == "TEXT" and "D-" in (sub.dxf.text or ""):
                        hits.append((where, "BLOCK:" + entity.dxf.name, (sub.dxf.text or "").strip(),
                                     round(entity.dxf.insert.x), round(entity.dxf.insert.y)))
                        break
            except Exception:  # noqa: BLE001
                pass

    for e in doc.modelspace():
        scan(e, "msp")
    print("===", f, "hits:", len(hits))
    for h in hits[:20]:
        print("   ", h)