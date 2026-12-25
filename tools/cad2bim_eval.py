"""CAD2BIM 官方口径本地评分器（sample 集，reference.ifc 仅作评分对照，绝不进管线）。

口径（复赛作战方案 v3 记录的官方规则）：
  单题得分 = 100 × 所涉类别平均 F1；位置容差 50mm；类别 = 墙/柱/梁/板/门/窗/楼梯/栏杆。
实现：
  · 两侧都用 ifcopenshell.geom 三角化取世界坐标顶点（含 MappedItem 展开），按各自
    IFC 长度单位换算到毫米；
  · 元素级匹配：同类别内，双向最近点均值 ≤ 50mm 且覆盖 ≥80% 视为匹配（贪心 1:1，
    质心距离 3m 预筛）；
  · 类别 F1 = 2PR/(P+R)，题目分 = 参考件出现类别的 F1 均值 ×100。

用法：
  python tools/cad2bim_eval.py --ref data/sample --cand artifacts/sample_smoke
"""

import argparse
import json
import os
import sys
from collections import defaultdict

import ifcopenshell
import ifcopenshell.geom as geom
import numpy as np
from scipy.spatial import cKDTree

CAT_MAP = {
    "IfcWall": "wall", "IfcWallStandardCase": "wall", "IfcCovering": "wall",
    "IfcColumn": "column", "IfcColumnStandardCase": "column",
    "IfcBeam": "beam", "IfcBeamStandardCase": "beam",
    "IfcSlab": "slab", "IfcPlate": "slab", "IfcFoundation": "slab",
    "IfcDoor": "door", "IfcWindow": "window",
    "IfcStair": "stair", "IfcStairFlight": "stair",
    "IfcRailing": "railing",
}
CATS = ["wall", "column", "beam", "slab", "door", "window", "stair", "railing"]
TOL_MM = 50.0
COVER = 0.8
MAXPTS = 96


def length_scale_mm(model):
    for ua in model.by_type("IfcUnitAssignment"):
        for u in ua.Units:
            if u.is_a("IfcSIUnit") and u.UnitType == "LENGTHUNIT":
                pref = u.Prefix
                if pref == "MILLI":
                    return 1.0
                if pref == "CENTI":
                    return 10.0
                if pref == "DECI":
                    return 100.0
                if pref is None or pref == "MILLI_EVENT":
                    return 1000.0  # metre
                if pref == "MICRO":
                    return 0.001
    return 1.0


def element_points(el, scale, settings):
    try:
        shp = geom.create_shape(settings, el)
    except Exception:  # noqa: BLE001
        return None
    try:
        vs = shp.geometry.verts
    except Exception:  # noqa: BLE001
        return None
    if not vs:
        return None
    # 实测（12-25 03:20 _unit_check.py）：ifcopenshell 0.9 create_shape 恒输出 SI 米
    # （MILLI 声明的 12m 建筑顶点值=0.44），故统一 ×1000 到毫米；
    # scale 参数保留为"若某版本输出文件单位"的兜底，默认按米处理。
    a = np.asarray(vs, dtype=float).reshape(-1, 3) * 1000.0
    if len(a) > MAXPTS:
        idx = np.linspace(0, len(a) - 1, MAXPTS).astype(int)
        a = a[idx]
    return a


def collect(model):
    scale = length_scale_mm(model)
    settings = geom.settings()
    # R31 修复：create_shape 默认 USE_WORLD_COORDS=False 只返回元素局部坐标
    # （参考件墙顶点 0..4.5m 没叠加 (3179,11980,-800) 的放置），两侧坐标系错位
    # → 先前 4.04 分与"自对照 100"都是假象。必须开世界坐标再比。
    settings.set(settings.USE_WORLD_COORDS, True)
    out = defaultdict(list)
    for e in model:
        t = e.is_a()
        cat = CAT_MAP.get(t)
        if not cat:
            continue
        if getattr(e, "ObjectPlacement", None) is None:
            continue
        pts = element_points(e, scale, settings)
        if pts is None or len(pts) < 2:
            continue
        out[cat].append(pts)
    return out


def cat_f1(refs, cands):
    if not refs and not cands:
        return 1.0, 0, 0
    if not refs or not cands:
        return 0.0, 0, 0
    rc = np.array([r.mean(axis=0) for r in refs])
    cc = np.array([c.mean(axis=0) for c in cands])
    rt = cKDTree(rc)
    # 每元素树只建一次（此前在配对循环里重建，O(n_pairs) 建树导致 001 单题 20 分钟未完）
    rTrees = [cKDTree(r) for r in refs]
    cTrees = [cKDTree(c) for c in cands]
    # 廉价几何预筛：质心距 + 对角线差（004 候选 1.1 万件时 3m 球筛会退化成全对）
    rdiag = np.array([float(np.linalg.norm(r.max(axis=0) - r.min(axis=0))) for r in refs])
    cdiag = np.array([float(np.linalg.norm(c.max(axis=0) - c.min(axis=0))) for c in cands])
    pairs = []
    for j in range(len(cands)):
        for i in rt.query_ball_point(cc[j], r=min(3000.0, (rdiag.max() + cdiag[j]) / 2 + 1500.0)):
            if abs(rdiag[i] - cdiag[j]) > max(1500.0, 0.35 * max(rdiag[i], cdiag[j])):
                continue
            d1, _ = rTrees[i].query(cands[j], k=1)
            d2, _ = cTrees[j].query(refs[i], k=1)
            if float(np.mean(d1 <= TOL_MM)) >= COVER and float(np.mean(d2 <= TOL_MM)) >= COVER:
                cost = float(np.mean(np.minimum(d1, TOL_MM + 1)) + np.mean(np.minimum(d2, TOL_MM + 1)))
                pairs.append((cost, i, j))
    pairs.sort()
    used_r, used_c, m = set(), set(), 0
    for _d, i, j in pairs:
        if i in used_r or j in used_c:
            continue
        used_r.add(i)
        used_c.add(j)
        m += 1
    p = m / len(cands)
    r = m / len(refs)
    return (2 * p * r / (p + r) if p + r else 0.0), p, r


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--ref", default="data/sample")
    ap.add_argument("--cand", default="artifacts/sample_smoke")
    ap.add_argument("--out", default="artifacts/cad2bim_eval.json")
    args = ap.parse_args()

    rows = []
    for q in sorted(os.listdir(args.ref)):
        rifc = os.path.join(args.ref, q, "reference.ifc")
        cifc = os.path.join(args.cand, q, f"{q}.ifc")
        if not os.path.isfile(rifc):
            continue
        if not os.path.isfile(cifc):
            rows.append({"q": q, "error": "missing candidate"})
            continue
        R = collect(ifcopenshell.open(rifc))
        C = collect(ifcopenshell.open(cifc))
        per = {}
        for cat in CATS:
            if not R.get(cat) and not C.get(cat):
                continue
            f1, p, r = cat_f1(R.get(cat, []), C.get(cat, []))
            per[cat] = {"f1": round(f1, 4), "ref": len(R.get(cat, [])), "cand": len(C.get(cat, []))}
        score = 100.0 * (sum(v["f1"] for v in per.values()) / len(per) if per else 0.0)
        rows.append({"q": q, "score": round(score, 2), "categories": per})
        print(f"{q}: score={score:6.2f}  " + " ".join(f"{k}={v['f1']:.2f}({v['ref']}/{v['cand']})" for k, v in per.items()), flush=True)

    ok = [r for r in rows if "score" in r]
    summary = {"mean_score": round(sum(r["score"] for r in ok) / len(ok), 2) if ok else 0, "rows": rows}
    os.makedirs(os.path.dirname(args.out) or ".", exist_ok=True)
    json.dump(summary, open(args.out, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    print("MEAN:", summary["mean_score"], "->", args.out)


if __name__ == "__main__":
    sys.exit(main())
