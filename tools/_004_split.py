import json
import sys

import ezdxf

sys.path.insert(0, "src")
from cad2bim.views.struct_splitter import detect_and_align_struct_views  # noqa: E402

q = "004"
base = f"artifacts/prelim_v1/{q}"
spec = json.load(open(base + "/spec.json", encoding="utf-8"))
frames = json.load(open(base + "/frames.json", encoding="utf-8"))
ps = json.load(open(base + "/pipeline_summary.json", encoding="utf-8"))
storeys = ps.get("storeys", [])
doc_struct = ezdxf.readfile(f"data/preliminary/{q}/input/structure.dxf")
f1 = frames.get("F1") if isinstance(frames, dict) else None
print("f1 frame keys:", list(f1)[:8] if isinstance(f1, dict) else type(f1).__name__)
info = detect_and_align_struct_views(doc_struct, f1, storeys, spec, exclusion_keywords=[])
print("beam_plans:", len(info.get("beam_plans", [])))
print("column_plans:", len(info.get("column_plans", [])))
print("foundation_plans:", len(info.get("foundation_plans", [])))
hv = info.get("held_views", [])
print("held:", len(hv))
for h in hv[:15]:
    es = h.get("evidence_summary") or {}
    if not any(k in str(es.get("titles")) for k in ("梁配筋", "板配筋", "模板")):
        continue
    print("==", es.get("view_id"), es.get("titles"))
    for rr in (es.get("qc_reasons") or [es.get("error")]):
        print("   ", str(rr)[:220])
