import re
import sys
from collections import Counter

import ezdxf

RE_BEAM = re.compile(r"[A-Z]{0,3}KL[\s\-]*\d+", re.I)
RE_XL = re.compile(r"^XL[\s\-]*\d+", re.I)
RE_SEC = re.compile(r"\d{2,4}\s*[×xX]\s*\d{2,4}")

for q in ("004", "007"):
    for f in ("architecture", "structure"):
        path = f"data/preliminary/{q}/input/{f}.dxf"
        try:
            doc = ezdxf.readfile(path)
        except Exception as e:  # noqa: BLE001
            print(q, f, "READ FAIL", repr(e)[:50])
            continue
        hits = Counter()
        samples = []
        for e in doc.modelspace():
            t = e.dxftype()
            s = ""
            if t == "TEXT":
                s = (e.dxf.text or "").strip()
            elif t == "MTEXT":
                s = (e.text or "").strip()
            elif t == "INSERT":
                for a in e.attribs:
                    s2 = (a.dxf.text or "").strip()
                    if RE_BEAM.search(s2) or RE_XL.match(s2):
                        hits["ATTR"] += 1
                        if len(samples) < 6:
                            samples.append(s2[:40])
                continue
            if RE_BEAM.search(s) or RE_XL.match(s):
                hits["beam-label"] += 1
                if RE_SEC.search(s):
                    hits["with-section"] += 1
                if len(samples) < 6:
                    samples.append(s[:40])
        print(f"{q}/{f}: {dict(hits)}")
        for x in samples:
            print("   ", x)
