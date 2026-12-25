# -*- coding: utf-8 -*-
"""R104 · 第三套口径: 构件级属性匹配(与 union 点云覆盖并列, 互相校验读数)。

起因(R103 实测, 推翻了我上一轮的判断):
  001 door 参考 33 件 / 候选 32 件, window 19 / 20; 002 door 71 / 72, window 151 / 153;
  **同位置冗余率 0%**(候选内部没有任何两件中心距 <=600mm), 主尺寸也对得上:
    001 door  宽 990 vs 950、高 2476 vs 2400、厚 309 vs 150
    001 window 宽 1000 vs 1100、高 2400 vs 2400、厚 85 vs 60
  => door/window 既不是"多建"也不是"重复建", 而是**细部形状不同**
     (参考门含门框/门扇/开启弧, 单件 192~944 顶点; 我方是 8 顶点长方体)。
  所以上一轮"door/window 体量收敛能涨 precision"的判断**作废**。

为什么要第三套口径:
  官方原文是"比对构件类别、空间位置、**截面尺寸、厚度、标高**和门窗洞口范围, 空间匹配容差 0.05 米,
  按精确率、召回率和 F1 计分", 同时"**允许符合建模惯例的构件拆分、合并和节点交接**"。
  这两句其实指向两类不同的构件:
    - 连续体类(wall / slab): 怎么切都算合规 -> 只能用**空间占据**(union 点云覆盖)衡量, 即 --mode union;
    - 离散构件类(door / window / column / beam / stair / railing): 天然一洞一件、一柱一件,
      "拆分合并"无从谈起 -> 官方那句"比对截面尺寸/厚度/标高"只能按**构件级属性匹配**实现。
  用同一把尺子量两类, 必然有一类读数失真。本脚本补上离散类那把尺子, 与 union 并列输出互相校验。

判据(全部有官方文字依据, 不含任何按题号/参考件的硬编码):
  两件同类构件匹配 <=> 中心距 <= CENTER_TOL(默认 500mm, 官方 50mm 是"点"容差, 构件中心用 500mm
  是因为参考会把门拆成门框+门扇多件, 中心本就不会重合)
                     且 三轴尺寸比均落在 [0.5, 2.0]
                     且 z 底差 <= SILL_TOL(默认 300mm, 对应官方"标高"项)
  P/R/F1 按 1:1 贪心(按中心距升序)。
用法: python tools/cad_partwise_eval.py --ref data/sample --cand artifacts/sample_v2 --out artifacts/eval_partwise.json
"""
from __future__ import annotations

import argparse
import json
import os
import sys

import numpy as np
import ifcopenshell
from ifcopenshell import geom
from scipy.spatial import cKDTree

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, ".."))
sys.path.insert(0, HERE)
import cad2bim_eval as EV  # noqa: E402  复用 CAT_MAP / CATS

ST = geom.settings()
ST.set(ST.USE_WORLD_COORDS, True)

CENTER_TOL = 500.0     # mm, 构件中心容差
SILL_TOL = 300.0       # mm, 底标高容差(官方"标高"项)
SIZE_LO, SIZE_HI = 0.5, 2.0   # 三轴尺寸比可接受区间
DISCRETE = ("column", "beam", "door", "window", "stair", "railing")


def part_boxes(model):
    """{cat: [(center3, dims3, z0)]}, 每件一个包围盒。

    R117: 这里**不做**聚合还原(与 collect_union 有意不同)。
    实测: 把父+子并成一个包围盒后, 004 参考的 24 个 IfcCurtainWall 各自变成"整面幕墙系统"
    (含 1259 根龙骨 + 479 块面板, 几十米尺度), 而候选是 413 块 1.1m 的窗 ——
    包围盒完全不可比, partwise MEAN 从 52.20 掉到 41.24。
    原因: 件级 1:1 匹配隐含"两侧粒度可比"这一前提, 而题规同时说了两句:
      "同类构件可以拆分或合并"(允许粒度不同) + "子构件须挂载在父级下"(要求聚合结构) ->
      粒度差异在**空间占据**层面才可比, 在**件级**层面不可比。
    所以: 聚合还原只用于 union(点云并集, 不重不漏); partwise 保持逐件包围盒,
          且 window/slab 这类"参考可能是系统级、候选是散件"的类, 一律以 union 为准。
    """
    out = {}
    for e in model:
        cat = EV.CAT_MAP.get(e.is_a())
        if not cat:
            continue
        if getattr(e, "ObjectPlacement", None) is None:
            continue
        try:
            shp = geom.create_shape(ST, e)
            V = np.asarray(shp.geometry.verts, dtype=float).reshape(-1, 3) * 1000.0
        except Exception:  # noqa: BLE001
            continue
        if not len(V):
            continue
        lo, hi = V.min(0), V.max(0)
        out.setdefault(cat, []).append(((lo + hi) / 2.0, dims_for_ratio(cat, hi - lo), float(lo[2])))
    return out


def dims_for_ratio(cat, d):
    """按官方"比对…门窗洞口范围"的口径挑出参与尺寸比的轴。

    R105 实测教训: 002 门 参考厚 279 / 候选 60 —— 一开始我判成"门厚被写死成 60 的 bug",
    但 tests/test_batch_001_005.py 有 4 处断言 `thickness_mm == 60.0 且 host_thickness_mm == 200.0`,
    且测试名就叫 `test_door_leaf_body_thickness_and_full_wall_void`:
    **60mm 是门扇(leaf)自身厚度, 200mm 是宿主墙厚, 洞口 profile 才用墙厚贯穿整墙** —— 是刻意设计, 不是 bug。
    参考件把 IfcDoor 建成"填满墙厚的门樘+门扇组合体"(279mm), 我们建成 60mm 门扇,
    属于官方明文允许的"不限定建模软件和族库命名"的惯例差异。
    => 尺寸比只应约束**洞口范围(宽、高)**; 厚度轴不参与判定, 否则会把合法惯例差异误判为不匹配。
    """
    if cat in ("door", "window"):
        w = max(d[0], d[1])          # 洞口宽 = 水平两轴较大者
        h = d[2]                     # 洞口高
        return np.array([w, h], dtype=float)
    return d


def match_f1(refs, cands, center_tol=CENTER_TOL, sill_tol=SILL_TOL):
    if not refs and not cands:
        return None, 0, 0, 0
    if not refs or not cands:
        return 0.0, len(refs), len(cands), 0
    rc = np.array([r[0] for r in refs])
    cc = np.array([c[0] for c in cands])
    t = cKDTree(rc)
    pairs = []
    for j, c in enumerate(cands):
        for i in t.query_ball_point(cc[j], r=center_tol):
            r = refs[i]
            d = float(np.linalg.norm(cc[j] - rc[i]))
            if d > center_tol:
                continue
            if abs(c[2] - r[2]) > sill_tol:
                continue
            sr = [c[1][k] / max(1.0, r[1][k]) for k in range(len(c[1]))]
            if not all(SIZE_LO <= x <= SIZE_HI for x in sr):
                continue
            pairs.append((d, i, j))
    pairs.sort()
    used_r, used_c, m = set(), set(), 0
    for _d, i, j in pairs:
        if i in used_r or j in used_c:
            continue
        used_r.add(i)
        used_c.add(j)
        m += 1
    p = m / len(cands)
    rr = m / len(refs)
    return (0.0 if p + rr == 0 else 2 * p * rr / (p + rr)), len(refs), len(cands), m


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--ref", default="data/sample")
    ap.add_argument("--cand", default="artifacts/sample_v2")
    ap.add_argument("--out", default="artifacts/eval_partwise.json")
    ap.add_argument("--cases", default="")
    ap.add_argument("--compare-union", default="artifacts/eval_union_surface.json")
    a = ap.parse_args()

    want = {x.strip() for x in a.cases.split(",") if x.strip()}
    union_ref = {}
    cp = os.path.join(ROOT, a.compare_union) if not os.path.isabs(a.compare_union) else a.compare_union
    if os.path.exists(cp):
        d = json.load(open(cp, encoding="utf-8"))
        for r in d.get("rows", []):
            if "score" in r:
                union_ref[r["q"]] = {k: v["f1"] for k, v in (r.get("categories") or {}).items()}

    rows, scores = [], []
    for q in sorted(os.listdir(os.path.join(ROOT, a.ref))):
        if want and q not in want:
            continue
        rif = os.path.join(ROOT, a.ref, q, "reference.ifc")
        cif = os.path.join(ROOT, a.cand, q, q + ".ifc")
        if not (os.path.isfile(rif) and os.path.isfile(cif)):
            continue
        R = part_boxes(ifcopenshell.open(rif))
        C = part_boxes(ifcopenshell.open(cif))
        per, vals = {}, []
        for cat in EV.CATS:
            f, nr, nc, m = match_f1(R.get(cat, []), C.get(cat, []))
            if f is None:
                continue
            vals.append(f)
            u = (union_ref.get(q) or {}).get(cat)
            per[cat] = {"partwise": round(f, 4), "union": u, "ref_parts": nr, "cand_parts": nc,
                        "matched": m}
        score = 100.0 * (sum(vals) / len(vals) if vals else 0.0)
        # 混合口径: 连续体类(wall/slab)取 union 点云覆盖(官方允许拆分合并, 构件级 1:1 对它们无意义),
        # 离散构件类取 partwise(官方"比对截面尺寸/厚度/标高"只能按件实现)。
        CONT = ("wall", "slab")
        us = union_ref.get(q)
        mv = []
        for cat, v in per.items():
            if cat in CONT and us and cat in us:
                mv.append(us[cat])
            else:
                mv.append(v["partwise"])
        mixed = 100.0 * (sum(mv) / len(mv) if mv else 0.0)
        uscore = 100.0 * (sum(us.values()) / len(us)) if us else None
        scores.append((score, uscore, mixed))
        rows.append({"q": q, "partwise_score": round(score, 2),
                     "union_score": None if uscore is None else round(uscore, 2),
                     "mixed_score": round(mixed, 2), "categories": per})
        print("%s  partwise=%6.2f  union=%s  mixed=%6.2f   %s" % (
            q, score, "  n/a" if uscore is None else "%6.2f" % uscore, mixed,
            " ".join("%s:%.2f/%s" % (k, v["partwise"], "-" if v["union"] is None else "%.2f" % v["union"])
                     for k, v in per.items())), flush=True)

    if scores:
        pw = np.mean([s[0] for s in scores])
        un = np.mean([s[1] for s in scores if s[1] is not None]) if any(s[1] is not None for s in scores) else None
        mx = np.mean([s[2] for s in scores])
        print("\nMEAN  partwise = %.2f   union = %s   mixed = %.2f"
              % (pw, "n/a" if un is None else "%.2f" % un, mx))
    out = os.path.join(ROOT, a.out) if not os.path.isabs(a.out) else a.out
    os.makedirs(os.path.dirname(out), exist_ok=True)
    json.dump({"center_tol_mm": CENTER_TOL, "sill_tol_mm": SILL_TOL,
               "size_ratio": [SIZE_LO, SIZE_HI], "rows": rows,
               "mean_partwise": round(float(np.mean([s[0] for s in scores])), 2) if scores else 0,
               "mean_mixed": round(float(np.mean([s[2] for s in scores])), 2) if scores else 0},
              open(out, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("WROTE", out)


if __name__ == "__main__":
    main()
