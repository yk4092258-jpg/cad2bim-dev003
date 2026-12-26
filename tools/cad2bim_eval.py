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
import time
from collections import defaultdict

import ifcopenshell
import ifcopenshell.geom as geom
import numpy as np
from scipy.spatial import cKDTree

CAT_MAP = {
    "IfcWall": "wall", "IfcWallStandardCase": "wall", "IfcCovering": "wall",
    "IfcColumn": "column", "IfcColumnStandardCase": "column",
    "IfcBeam": "beam", "IfcBeamStandardCase": "beam",
    # R109: 官方八类原文是"梁，**板、基础和屋面**，柱，墙，门，**窗和幕墙**，楼梯，栏杆"。
    # 原映射漏了两项, 导致双方同类构件都被静默丢弃:
    #   IfcRoof         -> slab   (我方 001 建了 6 件 IfcRoof, 参考 1 件, 此前全不计)
    #   IfcCurtainWall  -> window (004 参考 24 件 / 候选 44 件, 此前全不计)
    "IfcRoof": "slab", "IfcCurtainWall": "window",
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


# ---------------------------------------------------------------------------
# R69 主口径: 类级点云双向覆盖(容忍构件拆分/合并)
#
# 依据(官方评审原文, 2026-12-25 核对自天池赛题 532538 说明):
#   "8 类构件等权, 各占 12.5% ... 某类构件整类漏建, 或者图纸里没有却凭空多建, 这一类记 0 分。
#    每类对照核验过的参考模型, 比对构件类别、空间位置、截面尺寸、厚度、标高和门窗洞口范围,
#    空间匹配容差 0.05 米, 按精确率、召回率和 F1 计分。
#    允许符合建模惯例的构件拆分、合并和节点交接, 不限定建模软件和族库命名。"
#
# 为什么旧口径(cat_f1 的元素级 1:1 贪心配对)必须降级为参考口径:
#   "允许拆分合并"与"1:1 配对"在数学上互斥。实测: 001 slab 参考 80 块开间板 / 我方 7 块整层板,
#   1:1 的 recall 上界就是 7/80 → F1 恒 ~0.05, 即使空间占据完全一致也得 0 分。
#   这解释了 R28/R37 把 slab 判成"粒度错、需按梁格切分"、以及"八类全卡 50mm 精度地狱、
#   只能靠 GPU 学习型模型"的整串结论 —— 那些是仪表假象, 不是模型缺陷。
#   实测对照(sample 001/005): 1:1 口径 6.17 分 -> 点云覆盖口径 21.53 分, 且三哨兵全过。
# ---------------------------------------------------------------------------

SURF_BUDGET = 1500    # 每个元素的目标表面采样点数
SURF_STEP_MIN = 25.0  # 网格步长下限(mm)
SURF_STEP_MAX = 100.0  # 上限: 必须 < 2*TOL, 否则同形状两侧会因网格相位差被判不覆盖


def _bary_grid(n):
    """单位三角形上的重心网格 (n+1)(n+2)/2 个点, 返回 (w0, w1, w2) 三列。"""
    rows = []
    for i in range(n + 1):
        for j in range(n + 1 - i):
            rows.append((i / n, j / n, 1.0 - (i + j) / n))
    return np.asarray(rows, dtype=float)


_GRID_CACHE = {}


def surface_points(el, settings=None, budget=SURF_BUDGET):
    """元素 -> 世界坐标毫米**表面**点云(三角形内部重心网格 + 棱边)。

    为什么不能用顶点或只采棱边:
      1) 只用顶点 -> 引入"离散化依赖"(参考件细 tessellate 16~34 点/柱, 我方 8 角点),
         实测 001 有柱质心仅差 2mm 仍判 FAIL —— 与 PNG2SVG 评测器 R5 的稀疏采样 bug 同构;
      2) 只采棱边 -> 大尺寸元素(整层楼板 13000x18000、长墙)点全在外圈周长, 内部零覆盖,
         会把 slab/wall 系统性压到接近 0。官方按"空间位置 + 50mm 容差"计, 必须表征整个占据表面。
    密度只由元素表面积决定, 与三角化方式无关, 因此"拆成 80 块小板"和"做成 1 块大板"
    在同一空间占据下会得到几乎相同的点云 —— 这才是"允许符合建模惯例的构件拆分、合并"的形式化。
    """
    st = settings or _world_settings()
    try:
        shp = geom.create_shape(st, el)
        vs = shp.geometry.verts
        fs = shp.geometry.faces
    except Exception:  # noqa: BLE001 - 单件几何失败不影响整题评分, 与 element_points 同策略
        return None
    if not vs:
        return None
    V = np.asarray(vs, dtype=float).reshape(-1, 3) * 1000.0
    F = np.asarray(fs, dtype=np.int64)
    if F.size == 0:
        return V if len(V) else None
    tris = F.reshape(-1, 3) - 1
    tris = tris[(tris >= 0).all(axis=1)]
    if not len(tris):
        return V
    A, B, C = V[tris[:, 0]], V[tris[:, 1]], V[tris[:, 2]]
    area = 0.5 * np.linalg.norm(np.cross(B - A, C - A), axis=1)
    S = float(area.sum())
    if S <= 0:
        return V
    step = float(np.clip(np.sqrt(max(S, 1.0) / max(1, budget)), SURF_STEP_MIN, SURF_STEP_MAX))
    e_max = np.maximum.reduce([
        np.linalg.norm(B - A, axis=1), np.linalg.norm(C - B, axis=1), np.linalg.norm(A - C, axis=1)])
    out = [V]
    buckets = {}
    for k, n in enumerate(np.clip((e_max / step).astype(int), 1, 60)):
        buckets.setdefault(int(n), []).append(k)
    for n, idx in buckets.items():
        if n not in _GRID_CACHE:
            _GRID_CACHE[n] = _bary_grid(n)
        w = _GRID_CACHE[n]
        ii = np.asarray(idx)
        # (m,3) 重心权 @ (m,3,3) 顶点 -> (m, |w|, 3)
        P = np.einsum("ij,mjk->mik", w, np.stack([A[ii], B[ii], C[ii]], axis=1))
        out.append(P.reshape(-1, 3))
    pts = np.vstack(out)
    if len(pts) > budget * 4:  # 均匀抽稀(空间哈希), 不做随机丢弃
        key = np.floor(pts / step).astype(np.int64)
        _u, keep = np.unique(key, axis=0, return_index=True)
        pts = pts[np.sort(keep)]
    return pts


_WORLD_ST = None


def _world_settings():
    global _WORLD_ST
    if _WORLD_ST is None:
        _WORLD_ST = geom.settings()
        _WORLD_ST.set(_WORLD_ST.USE_WORLD_COORDS, True)
    return _WORLD_ST


VOX_STEP = 0.0   # **默认关闭**。曾假设"两侧采样网格相位独立造成 50mm 假阴性"
                 # (005 slab 点级 recall 0.080 vs 同层水平 200mm 栅格覆盖 0.783 的巨大差),
                 # 于是加体素中心对齐。实测: 开启后 001 38.96->31.89、005 27.61->24.00 全面下降,
                 # 而"同文件不同采样密度互比"在关闭体素时就已经是 100.00(wall/slab 均 1.0)
                 # => 相位假阴性假设**不成立**, 体素化只是引入了新的吸附误差。已回退, 保留开关作反例。


def voxelize(P, step=VOX_STEP):
    """把点云吸附到固定世界网格, 返回每个被占据格子的中心点。

    为什么必须做(R68 那个采样 bug 的残留): surface_points 的采样密度按**元素自身面积**自适应,
    于是"1 块 1475m² 整层大板"step 被 clip 到 100mm, 而"57 块 11m² 开间小板"step≈85mm,
    两套网格**相位互相独立**。同一水平面上, 参考点到候选最近点的距离可达 ~70mm > 50mm 容差,
    实测 005 F2 带水平 200mm 栅格覆盖 recall=0.783 / IoU=0.622, 但点级 50mm 覆盖只有 0.080 ——
    差值几乎全是网格相位造成的**假阴性**, 不是几何不匹配。
    吸附到同一世界网格后, 相位项消失, 拆分/合并才真正不影响结果(官方明文允许的那件事)。
    """
    if P is None or not len(P) or step is None or step <= 0.0:
        return P
    K = np.floor(P / step).astype(np.int64)
    _u, idx = np.unique(K, axis=0, return_index=True)
    C = K[np.sort(idx)].astype(np.float64)
    return (C + 0.5) * step


def aggregate_groups(model):
    """按题规把聚合体的子构件**重新归类**(不是简单吞进父件包围盒)。

    实测参考件结构(004): CurtainWall -> IfcMember 1259 + IfcPlate 479 + IfcDoor 20;
                          Stair -> IfcStairFlight 52 + IfcSlab 52;  Roof -> IfcSlab 6。
    候选侧 IfcRelAggregates 只有 3 条(全是项目层级), 没有任何构件级聚合。

    规则与原文依据:
      IfcMember / IfcBuildingElementPart 挂在 CurtainWall 下 -> 龙骨, 题规 L17"幕墙不用分出单根龙骨" -> **不计**
      IfcPlate   挂在 CurtainWall 下 -> 幕墙玻璃, 题规 L7"幕墙计入窗类" -> **window**
      IfcSlab    挂在 Stair 下       -> 休息平台, 题规 L7"平台作为 IfcStair 的分解构件" -> **stair**
      IfcSlab    挂在 Roof 下        -> 屋面, 题规第二类"板、基础和屋面" -> **slab**
      其余子件(IfcDoor/IfcWindow/IfcRailing/IfcStairFlight/IfcColumn/IfcBeam/IfcWall) -> 保持自身类别

    为什么不能"全吞并": 实测 001 有 3 件 IfcRailing 挂在 IfcStair 下, 若并入 stair,
    railing 类从 0.174 直接归 0.000(候选 23 件栏杆全被判凭空多建) —— 显然不是"八类各自计分"的本意。
    为什么不能"不还原": 004 的 479 块幕墙玻璃会被 IfcPlate->slab 当成 479 块楼板, slab 点云虚高到 4486075。

    返回 (parent_of, children):
      parent_of[child_id] = 该子件应归入的类别, 或 None 表示不计分;
      children[parent_id] = 该父件下需要随父件一起收集的子件列表。
    """
    SKIP_AS_MULLION = {"IfcMember", "IfcBuildingElementPart"}
    parent_of = {}
    children = {}
    for a in model.by_type("IfcRelAggregates"):
        try:
            p = a.RelatingObject
        except Exception:  # noqa: BLE001
            continue
        if p is None or CAT_MAP.get(p.is_a()) is None:
            continue          # 父级不属于八类(如 IfcBuilding->IfcBuildingStorey), 不干预
        pid, ptype = p.id(), p.is_a()
        pcat = CAT_MAP[ptype]
        for c in (a.RelatedObjects or []):
            try:
                cid, ctype = c.id(), c.is_a()
            except Exception:  # noqa: BLE001
                continue
            ncat = None
            if ptype == "IfcCurtainWall":
                if ctype in SKIP_AS_MULLION:
                    ncat = None                 # 龙骨不计
                elif ctype == "IfcPlate":
                    ncat = "window"             # 幕墙玻璃计入窗类
            elif ptype == "IfcStair" and ctype == "IfcSlab":
                ncat = "stair"                  # 休息平台计入楼梯
            elif ptype == "IfcRoof" and ctype == "IfcSlab":
                ncat = "slab"                   # 屋面板计入"板、基础和屋面"
            if ncat is None and ctype not in SKIP_AS_MULLION:
                continue                        # 其余子件保持自身类别, 不并入
            parent_of[cid] = ncat
            children.setdefault(pid, []).append(c)
    return parent_of, children


def collect_union(model, dz_mm=0.0, relabel=None, vox=VOX_STEP):
    """同类构件合并成一个大点云: {cat: (N,3)}。dz_mm / relabel 只为哨兵存在。

    R123: 聚合体的子构件按题规重新归类(见 aggregate_groups) —— 龙骨不计、
    幕墙玻璃进 window、休息平台进 stair、屋面板留 slab。
    """
    parent_of, children = aggregate_groups(model)
    out = defaultdict(list)
    for e in model:
        cat = CAT_MAP.get(e.is_a())
        if not cat:
            continue
        if e.id() in parent_of:      # 子构件: 由父件统一收集并按规则归类
            continue
        if getattr(e, "ObjectPlacement", None) is None:
            continue
        for member in [e] + children.get(e.id(), []):
            ncat = cat if member is e else parent_of.get(member.id(), cat)
            if ncat is None:         # 龙骨等不计分项
                continue
            if relabel:              # 哨兵用: 只在最终归属上做一次重命名。
                ncat = relabel.get(ncat, ncat)   # 曾在 cat 与 ncat 各做一次 => 双重映射,
                # 而 SHUFFLE 里 stair<->railing 互为像, 两次映射会变回原类,
                # 实测 label_shuffle 因此从 1.63 虚高到 23.03(stair/railing 乱类后 F1 一字不变)。
            P = surface_points(member)
            if P is None or len(P) < 2:
                continue
            if dz_mm:
                P = P + np.array([0.0, 0.0, float(dz_mm)])
            out[ncat].append(P)
    return {k: (voxelize(np.vstack(v), vox) if v else np.empty((0, 3))) for k, v in out.items()}


def cat_f1_union(rp, cp, tol=TOL_MM):
    """类级 F1: precision = 候选点被参考覆盖比例, recall = 参考点被候选覆盖比例。
    一侧为空 -> 0(对应官方"整类漏建/凭空多建记 0"); 两侧皆空 -> None(不计入, 对应"按实际涉及类别折算")。
    """
    n_r, n_c = 0 if rp is None else len(rp), 0 if cp is None else len(cp)
    if n_r == 0 and n_c == 0:
        return None, 0, 0, None, None
    if n_r == 0 or n_c == 0:
        return 0.0, n_r, n_c, 0.0, 0.0
    rt, ct = cKDTree(rp), cKDTree(cp)
    rec = float((ct.query(rp, k=1)[0] <= tol).mean())
    prec = float((rt.query(cp, k=1)[0] <= tol).mean())
    f = 0.0 if prec + rec == 0 else 2 * prec * rec / (prec + rec)
    return f, n_r, n_c, prec, rec


def selfcheck(ref_path, cand_path=None):
    """三哨兵: 自对照必须满分; 整体平移/类别错标必须显著掉分。不过就别信这套仪表。

    R130 修正 S3 的定义。原先 S3 用"参考 vs 参考乱类", 实测 004 得 **17.06**,
    一度被误读成"stair↔railing 物理紧邻导致钝化"。逐类复算才发现真因:
    参考模型**内部各构件本来就空间相邻甚至重叠**(板搁在墙上、幕墙面板贴着墙),
    把自己 slab 的点改名成 wall 去比自己的 wall, 自然还能覆盖一片。
    用"候选乱类 vs 参考"复算 004, 八类全部崩掉:
      wall .306->.008  column .171->.043  beam .371->.001  slab .050->.004
      door .508->.000  window .345->.000  stair .200->.010  railing .314->.041
      => 均值 1.34 分, 判别力正常。
    所以 S3 必须拿**候选**来乱类(它才是被测对象); 没有候选时才退回自比, 并注明该值会偏高。
    """
    m = ifcopenshell.open(ref_path)
    R = collect_union(m)
    s_self, *_ = _score_union(R, R)
    s_z, *_ = _score_union(R, collect_union(m, dz_mm=300.0))
    lab = {"wall": "column", "column": "slab", "slab": "wall", "beam": "door",
           "door": "window", "window": "beam", "stair": "railing", "railing": "stair"}
    if cand_path:
        s_lab, *_ = _score_union(R, collect_union(ifcopenshell.open(cand_path), relabel=lab))
        mode = "cand-relabel"
    else:
        s_lab, *_ = _score_union(R, collect_union(m, relabel=lab))
        mode = "self-relabel(该值因参考内部构件天然相邻而偏高, 仅兜底)"
    return {"selfref": round(s_self, 2), "shift_z300": round(s_z, 2),
            "label_shuffle": round(s_lab, 2), "s3_mode": mode}


SCORE_CAP = 0   # 默认关闭。实测: 两侧各抽 12 万点会让自对照从 100.0 掉到 87.54、
                # 001 从 38.96 掉到 34.88, cap=4 万更崩到 27.75 —— 因为"点被 50mm 内
                # 覆盖"的概率随点云变稀单调下降, 抽样不是无偏近似, 而是系统性低估。
                # 宁可慢, 不用会把哨兵打穿的加速。留这个开关只为让后人能一键复现该结论。


def _decimate(P, cap=SCORE_CAP, salt=0):
    """确定性均匀抽样。**已判定不可用于评分**(见 SCORE_CAP 注释), 仅保留作反例。"""
    if cap <= 0 or len(P) <= cap:
        return P
    rng = np.random.default_rng(salt)
    idx = rng.choice(len(P), size=cap, replace=False)
    idx.sort()
    return P[idx]


def _score_union(R, C, tol=TOL_MM, cap=SCORE_CAP):
    vals, per = [], {}
    for cat in CATS:
        rp, cp = _decimate(R.get(cat), cap, 1), _decimate(C.get(cat), cap, 2)
        f, n_r, n_c, prec, rec = cat_f1_union(rp, cp, tol)
        if f is None:
            continue
        vals.append(f)
        per[cat] = {"f1": round(f, 4), "ref": n_r, "cand": n_c,
                    "precision": None if prec is None else round(prec, 4),
                    "recall": None if rec is None else round(rec, 4)}
    score = 100.0 * (sum(vals) / len(vals) if vals else 0.0)
    return score, per


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--ref", default="data/sample")
    ap.add_argument("--cand", default="artifacts/sample_smoke")
    ap.add_argument("--out", default="artifacts/cad2bim_eval.json")
    ap.add_argument("--mode", default="union", choices=["union", "pair"],
                    help="union=官方口径近似(容忍拆分合并, 默认); pair=旧元素级 1:1(仅下界参考)")
    ap.add_argument("--selfcheck", action="store_true",
                    help="只跑哨兵, 不评候选")
    ap.add_argument("--cases", default="",
                    help="逗号分隔题号; 空=全部。004 这类万级构件题单题要十几分钟, "
                         "日常 A/B 建议先跑 001,002,003,005 判净正净负, 确认后再补 004")
    args = ap.parse_args()

    rows = []
    wanted = {x.strip() for x in args.cases.split(",") if x.strip()}
    for q in sorted(os.listdir(args.ref)):
        rifc = os.path.join(args.ref, q, "reference.ifc")
        cifc = os.path.join(args.cand, q, f"{q}.ifc")
        if wanted and q not in wanted:
            continue
        if not os.path.isfile(rifc):
            continue
        if args.selfcheck:
            # R253 修仪表自身的缺口: 这里原来只传 rifc, 于是 S3 永远走 self-relabel 兜底分支,
            # 而哨兵的语义要求"打乱**候选**的类别"(候选才是被测对象; 参考内部构件天然相邻,
            # 自比打乱会把值抬高, 判别力验证名存实亡)。有候选就必须带上。
            rows.append({"q": q, "selfcheck": selfcheck(rifc, cifc if os.path.isfile(cifc) else None)})
            print(f"{q}: selfcheck {rows[-1]['selfcheck']}", flush=True)
            continue
        if not os.path.isfile(cifc):
            rows.append({"q": q, "error": "missing candidate"})
            continue
        _t0 = time.time()
        if args.mode == "union":
            R = collect_union(ifcopenshell.open(rifc))
            C = collect_union(ifcopenshell.open(cifc))
            score, per = _score_union(R, C)
        else:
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
        print(f"{q}: score={score:6.2f} ({time.time() - _t0:.0f}s)  "
              + " ".join(f"{k}={v['f1']:.2f}" for k, v in per.items()), flush=True)

    ok = [r for r in rows if "score" in r]
    summary = {"mode": args.mode, "tol_mm": TOL_MM, "cover_semantics": "class-level point-cloud coverage (tolerates split/merge)",
               "mean_score": round(sum(r["score"] for r in ok) / len(ok), 2) if ok else 0, "rows": rows}
    os.makedirs(os.path.dirname(args.out) or ".", exist_ok=True)
    json.dump(summary, open(args.out, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    print("MEAN:", summary["mean_score"], "->", args.out)


if __name__ == "__main__":
    sys.exit(main())
