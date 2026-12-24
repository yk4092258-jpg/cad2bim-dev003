import sys
import xml.etree.ElementTree as ET

sys.path.insert(0, "tools")
import png2svg_eval as ev

W1, H1, R = ev._elements("data/sample_png2svg/001/reference.svg")
W2, H2, C = ev._elements("artifacts/cand_ocr/001.svg")
rt = [e["geom"] for e in R if e["kind"] == "text"]
ct = [e["geom"] for e in C if e["kind"] == "text"]
print("REF text (n=%d):" % len(rt))
for g in rt[:14]:
    print("   (%.0f,%.0f) fs=%.0f  %r" % (g[1], g[2], g[4], g[3][:18]))
print("CAND text (n=%d):" % len(ct))
for g in ct[:14]:
    print("   (%.0f,%.0f) fs=%.0f  %r" % (g[1], g[2], g[4], g[3][:18]))