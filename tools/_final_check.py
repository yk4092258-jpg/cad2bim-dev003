import glob
import xml.etree.ElementTree as ET

SVG = "{http://www.w3.org/2000/svg}"
n_mid = n_start = n_text = 0
bad = []
for f in sorted(glob.glob("artifacts/png2svg_prelim/*.svg")):
    try:
        root = ET.parse(f).getroot()
    except Exception as e:  # noqa: BLE001
        bad.append((f, repr(e)[:60]))
        continue
    for el in root.iter():
        tag = el.tag.replace(SVG, "")
        if tag == "text":
            n_text += 1
            a = el.get("text-anchor", "")
            if a == "middle":
                n_mid += 1
            elif a == "start":
                n_start += 1
        elif tag in ("rect", "polyline", "polygon", "g", "ellipse"):
            bad.append((f, "forbidden tag " + tag))
print("texts:", n_text, "middle:", n_mid, "start:", n_start, "bad:", bad[:5], "n_bad:", len(bad))
