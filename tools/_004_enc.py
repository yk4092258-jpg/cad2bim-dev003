import re

import ezdxf

doc = ezdxf.readfile("data/preliminary/004/input/structure.dxf")
print("$DWGCODEPAGE:", doc.header.get("$DWGCODEPAGE", "?"))
msp = doc.modelspace()
n = 0
for e in msp:
    if e.dxftype() == "TEXT":
        s = (e.dxf.text or "")
        if any(ord(ch) > 127 for ch in s) and len(s) >= 3:
            raw = s.encode("gbk", errors="backslashreplace").decode("unicode_escape", errors="replace") if False else s
            print("   raw:", repr(s[:36]), "h=", round(float(e.dxf.height)))
            n += 1
            if n >= 12:
                break
# 尝试 GBK 回环
print("--- gbk roundtrip ---")
n = 0
for e in msp:
    if e.dxftype() == "TEXT":
        s = (e.dxf.text or "")
        try:
            fixed = s.encode("cp1252", errors="ignore").decode("gbk", errors="ignore")
        except Exception:  # noqa: BLE001
            fixed = "?"
        if re.search(r"梁|板|配筋|平法|标高", fixed) and n < 8:
            print("   fixed:", fixed[:40])
            n += 1
print("gbk-fix hits:", n)
