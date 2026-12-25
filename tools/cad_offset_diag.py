# -*- coding: utf-8 -*-
"""CAD2BIM 失分定位: 逐类全局位移 + 竖向偏移扫描（官方口径配套的诊断仪表）。

配合 `cad2bim_eval.py --mode union` 使用。评测器只告诉你"哪类分低"，
本工具回答两个决策问题:

  Q1 失分是**整体配准偏了**还是**逐件精度不够**？
     对每类算"参考点 -> 候选最近点"的位移向量场，取各分量分位数。
     中位数≈0 且分布紧 -> 无系统偏移; 中位数显著非零 -> 原点/标高基准理解错。
  Q2 某类分低是不是**竖向基准语义差**（结构顶 vs 建筑完成面 vs 板底）？
     把候选整体加 dz 扫 ±900mm 找覆盖峰值。峰值在 0 -> 不是标高问题，
     该去查水平覆盖范围/漏建; 峰值在 -120/-150 这类有工程含义的值 -> 才值得按图面证据修标高。

实测结论沉淀（sample 001，见 docs/决策日志.md R69/R70）:
  column/door/beam/slab/stair/window 最优 dz 全 = 0 且 ±100mm 即腰斩 -> 竖向基准是对的;
  slab F1 只有 0.07 的原因在**水平覆盖范围**（参考含踏步板/檐口薄板/基础板等子类），不是标高;
  wall 已取双线中线（geo/wall_edges.py `centerline_mm=line(0.5)`），"边线 vs 中线"假设已证伪。

用法:
  python tools/cad_offset_diag.py --case 001
  python tools/cad_offset_diag.py --case 005 --cats slab,railing --dz 1200 --step 50
"""
from __future__ import annotations

import argparse
import os
import sys

import numpy as np
from scipy.spatial import cKDTree
import ifcopenshell

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, ".."))
sys.path.insert(0, HERE)
import cad2bim_eval as EV  # noqa: E402


def load_pair(ref_pack: str, cand_root: str, case: str):
    rifc = os.path.join(ROOT, ref_pack, case, "reference.ifc")
    cifc = os.path.join(ROOT, cand_root, case, case + ".ifc")
    for p in (rifc, cifc):
        if not os.path.isfile(p):
            raise SystemExit("缺文件: %s" % p)
    return EV.collect_union(ifcopenshell.open(rifc)), EV.collect_union(ifcopenshell.open(cifc))


def displacement_field(rp, cp, tol):
    """参考点 -> 候选最近点的位移分布, 以及"按中位位移整体平移后"的 F1 变化。"""
    ct = cKDTree(cp)
    rt = cKDTree(rp)
    d, i = ct.query(rp, k=1)
    off = cp[i] - rp
    rec0 = float((d <= tol).mean())
    prec0 = float((rt.query(cp, k=1)[0] <= tol).mean())
    f0 = 0.0 if prec0 + rec0 == 0 else 2 * prec0 * rec0 / (prec0 + rec0)
    med = np.median(off, axis=0)
    rec1 = float((ct.query(rp + med, k=1)[0] <= tol).mean())
    prec1 = float((rt.query(cp - med, k=1)[0] <= tol).mean())
    f1 = 0.0 if prec1 + rec1 == 0 else 2 * prec1 * rec1 / (prec1 + rec1)
    return {
        "p10": np.percentile(off, 10, axis=0),
        "p50": med,
        "p90": np.percentile(off, 90, axis=0),
        "recall": rec0, "precision": prec0, "f1": f0,
        "shift": med, "f1_after_shift": f1,
    }


def dz_scan(rp, cp, grid, tol):
    rt = cKDTree(rp)
    scores = []
    for dz in grid:
        shifted = cp + np.array([0.0, 0.0, float(dz)])
        rec = float((rt.query(shifted, k=1)[0] <= tol).mean())
        prec = float((cKDTree(shifted).query(rp, k=1)[0] <= tol).mean())
        scores.append(0.0 if prec + rec == 0 else 2 * prec * rec / (prec + rec))
    scores = np.asarray(scores)
    k = int(scores.argmax())
    z = int(np.argmin(np.abs(grid)))          # dz=0 处才是真实基线
    return float(grid[k]), float(scores[k]), float(scores[z]), scores


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--case", default="001")
    ap.add_argument("--ref-pack", default=os.path.join("data", "sample"))
    ap.add_argument("--cand-root", default=os.path.join("artifacts", "sample_v2"))
    ap.add_argument("--cats", default=",".join(EV.CATS))
    ap.add_argument("--dz", type=float, default=900.0, help="竖向扫描半径(mm), 0=只跑位移场")
    ap.add_argument("--step", type=float, default=50.0)
    ap.add_argument("--tol", type=float, default=EV.TOL_MM)
    a = ap.parse_args()

    R, C = load_pair(a.ref_pack, a.cand_root, a.case)
    print("case=%s tol=%gmm  官方口径=类级点云双向覆盖(容忍拆分合并)\n" % (a.case, a.tol))
    print("cat       P      R      F1     | 位移p10/p50/p90 (x,y,z)                 | dz*   F1@dz*  lift")
    for cat in [c.strip() for c in a.cats.split(",") if c.strip()]:
        rp, cp = R.get(cat), C.get(cat)
        if rp is None or cp is None or not len(rp) or not len(cp):
            print("%-9s 缺一侧 (ref=%s cand=%s)" % (
                cat, 0 if rp is None else len(rp), 0 if cp is None else len(cp)))
            continue
        d = displacement_field(rp, cp, a.tol)
        line = ("%-9s %.3f  %.3f  %.3f  | p10=%s p50=%s p90=%s" % (
            cat, d["precision"], d["recall"], d["f1"],
            np.round(d["p10"], 0).tolist(), np.round(d["p50"], 0).tolist(), np.round(d["p90"], 0).tolist()))
        if a.dz > 0:
            grid = np.arange(-a.dz, a.dz + 1, a.step)
            best, bestf, basef, _ = dz_scan(rp, cp, grid, a.tol)
            line += " | %+5.0f  %.3f  %+.3f" % (best, bestf, bestf - basef)
        else:
            line += " |   --     --      --"
        print(line)
        print("          └ 按中位位移整体平移 %s -> F1 %.4f -> %.4f (%+.4f)" % (
            np.round(d["shift"], 0).tolist(), d["f1"], d["f1_after_shift"],
            d["f1_after_shift"] - d["f1"]))
    print("\n读法: p50≈0 且 dz*≈0 -> 该类失分不在整体偏移, 查水平覆盖范围/漏建/多建;"
          "\n      dz* 落在有工程含义的常数(板厚/面层/梁高) -> 才考虑按图面证据修标高语义。")


if __name__ == "__main__":
    main()
