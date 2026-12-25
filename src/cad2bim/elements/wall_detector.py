# -*- coding: utf-8 -*-
"""
双线墙识别模块（v0.1 最小版）。

底层原理：
1. 在建筑平面图内抽取墙图层（layer 含 WALL 或 墙，排除 PRHT/文字/填充等非主体线）的线段，
   并全部转换至全局毫米坐标；
2. 利用 shapely.STRtree 空间索引召回邻近候选线段对（避免 O(N²) 暴力两两配对）；
3. 用叉积绝对值判平行（自带起终点方向无关性），用局部投影计算墙厚与沿线重叠段；
4. 按墙厚从小到大贪心保留无严重重叠（重叠面积比 ≤ 0.5）的墙段，防止跨窄走廊把两堵远墙错配成厚墙。
"""

from __future__ import annotations

import math

from shapely.geometry import LineString, Polygon
from shapely.strtree import STRtree

from cad2bim.geo.grid_aligner import apply_transform_2d


def _is_wall_layer(layer_name: str) -> bool:
    u = layer_name.upper()
    if any(
        skip in u
        for skip in (
            "PRHT", "TEXT", "DIM", "HATH", "HATCH", "SYMB", "STONE", "GRID",
            "PATT", "FNSH", "CURTWALL",
        )
    ):
        return False
    if any(skip_cn in layer_name for skip_cn in ("景墙", "挡墙")):
        return False
    return ("WALL" in u) or ("墙" in layer_name)


def pair_wall_edges(
    seg_a: tuple[tuple[float, float], tuple[float, float]],
    seg_b: tuple[tuple[float, float], tuple[float, float]],
    angle_tol_deg: float = 1.5,
    min_thick_mm: float = 80.0,
    max_thick_mm: float = 500.0,
    min_overlap_mm: float = 100.0,
) -> dict | None:
    """
    判断两条毫米级平面线段是否构成一对有效墙边。

    返回：
        匹配成功时返回字典（含 thickness_mm、overlap_length_mm、centerline_mm、polygon_mm）；
        否则返回 None。
    """
    (ax1, ay1), (ax2, ay2) = seg_a
    (bx1, by1), (bx2, by2) = seg_b

    vx, vy = ax2 - ax1, ay2 - ay1
    wx, wy = bx2 - bx1, by2 - by1
    la, lb = math.hypot(vx, vy), math.hypot(wx, wy)
    if la < 1e-6 or lb < 1e-6:
        return None

    # 用叉积绝对值判平行：即使其中一条线的起点和终点对调，sin_theta 仍然完全不变
    ux, uy = vx / la, vy / la
    sin_theta = abs(ux * (wy / lb) - uy * (wx / lb))
    if sin_theta > math.sin(math.radians(angle_tol_deg)):
        return None

    # 投影到 seg_a 的局部坐标系：t 为沿线坐标，d 为垂距（即候选墙厚）
    t1 = (bx1 - ax1) * ux + (by1 - ay1) * uy
    t2 = (bx2 - ax1) * ux + (by2 - ay1) * uy
    d1 = -(bx1 - ax1) * uy + (by1 - ay1) * ux
    d2 = -(bx2 - ax1) * uy + (by2 - ay1) * ux
    thickness = abs(0.5 * (d1 + d2))
    if not (min_thick_mm <= thickness <= max_thick_mm):
        return None

    # 沿线投影重叠区间
    ov_start = max(0.0, min(t1, t2))
    ov_end = min(la, max(t1, t2))
    overlap = ov_end - ov_start
    if overlap < min_overlap_mm:
        return None

    # 计算墙矩形四角点与中心线（保证闭合 CCW 顺序）
    signed_d = 0.5 * (d1 + d2)
    nx, ny = -uy * signed_d, ux * signed_d
    p1 = (ax1 + ux * ov_start, ay1 + uy * ov_start)
    p2 = (ax1 + ux * ov_end, ay1 + uy * ov_end)
    p3 = (p2[0] + nx, p2[1] + ny)
    p4 = (p1[0] + nx, p1[1] + ny)
    if signed_d >= 0:
        poly_pts = [p1, p2, p3, p4]
    else:
        poly_pts = [p1, p4, p3, p2]

    mid_start = (p1[0] + 0.5 * nx, p1[1] + 0.5 * ny)
    mid_end = (p2[0] + 0.5 * nx, p2[1] + 0.5 * ny)

    return {
        "thickness_mm": round(thickness, 2),
        "overlap_length_mm": round(overlap, 2),
        "centerline_mm": [[round(mid_start[0], 2), round(mid_start[1], 2)],
                          [round(mid_end[0], 2), round(mid_end[1], 2)]],
        "profile_mm": [[round(px, 2), round(py, 2)] for px, py in poly_pts],
    }


def _extract_wall_segments_global(doc, view: dict, frame: dict) -> list[dict]:
    """抽取视图边界内全部墙图层线段并转换至全局毫米坐标。"""
    x0, y0, x1, y1 = view["bbox_mm"]
    mat = frame["transform_2d"]
    segs: list[dict] = []
    msp = doc.modelspace()

    for ent in msp:
        if not _is_wall_layer(ent.dxf.layer):
            continue
        et = ent.dxftype()
        raw_pairs = []
        if et == "LINE":
            s, t = ent.dxf.start, ent.dxf.end
            raw_pairs.append(((float(s.x), float(s.y)), (float(t.x), float(t.y))))
        elif et == "LWPOLYLINE":
            pts = [(float(p[0]), float(p[1])) for p in ent.get_points()]
            for k in range(len(pts) - 1):
                raw_pairs.append((pts[k], pts[k + 1]))
            if ent.closed and len(pts) >= 3:
                raw_pairs.append((pts[-1], pts[0]))

        for p_a, p_b in raw_pairs:
            mx, my = (p_a[0] + p_b[0]) * 0.5, (p_a[1] + p_b[1]) * 0.5
            if not (x0 <= mx <= x1 and y0 <= my <= y1):
                continue
            ga = apply_transform_2d(p_a, mat)
            gb = apply_transform_2d(p_b, mat)
            if math.hypot(gb[0] - ga[0], gb[1] - ga[1]) < 50.0:
                continue
            segs.append({
                "handle": ent.dxf.handle,
                "layer": ent.dxf.layer,
                "seg_mm": (ga, gb),
                "geom": LineString([ga, gb]),
            })
    return segs


def detect_walls_in_view(
    doc,
    view: dict,
    frame: dict,
    z_bottom_mm: float,
    z_top_mm: float,
    min_thick_mm: float = 80.0,
    max_thick_mm: float = 420.0,
    min_overlap_mm: float = 120.0,
) -> tuple[list[dict], list[dict]]:
    """
    在单个楼层平面图内识别双线墙，输出符合 CanonicalElement 规范的墙记录与原始线段（供叠图核查）。

    返回：
        (walls, raw_wall_segments_global)
    """
    segs = _extract_wall_segments_global(doc, view, frame)
    if len(segs) < 2:
        return [], segs

    # 用 STRtree 空间索引召回邻近线段对
    geoms = [s["geom"] for s in segs]
    tree = STRtree(geoms)
    candidates: list[dict] = []
    search_dist = max_thick_mm + 20.0

    for i, sa in enumerate(segs):
        nearby = tree.query(sa["geom"].buffer(search_dist))
        for j in nearby:
            j = int(j)
            if j <= i:
                continue
            sb = segs[j]
            res = pair_wall_edges(
                sa["seg_mm"],
                sb["seg_mm"],
                angle_tol_deg=1.5,
                min_thick_mm=min_thick_mm,
                max_thick_mm=max_thick_mm,
                min_overlap_mm=min_overlap_mm,
            )
            if res is None:
                continue
            poly = Polygon(res["profile_mm"])
            if not poly.is_valid or poly.area < 1000.0:
                continue
            candidates.append({
                "res": res,
                "poly": poly,
                "handles": [sa["handle"], sb["handle"]],
                "layers": sorted({sa["layer"], sb["layer"]}),
            })

    # 优先选薄墙再选长墙，抑制“跨过小房间把两堵远墙误配成厚墙”的问题
    candidates.sort(key=lambda c: (round(c["res"]["thickness_mm"] / 10.0), -c["res"]["overlap_length_mm"]))

    accepted: list[dict] = []
    indexed_polys: list[Polygon] = []
    pending_polys: list[Polygon] = []
    acc_tree = None
    rebuild_batch = 50

    for cand in candidates:
        poly: Polygon = cand["poly"]
        skip = False

        if acc_tree is not None:
            for hi in acc_tree.query(poly):
                other = indexed_polys[int(hi)]
                if poly.intersects(other):
                    inter_area = poly.intersection(other).area
                    min_area = min(poly.area, other.area)
                    if min_area > 0 and (inter_area / min_area) > 0.45:
                        skip = True
                        break

        if not skip and pending_polys:
            for other in pending_polys:
                if poly.intersects(other):
                    inter_area = poly.intersection(other).area
                    min_area = min(poly.area, other.area)
                    if min_area > 0 and (inter_area / min_area) > 0.45:
                        skip = True
                        break

        if skip:
            continue

        pending_polys.append(poly)
        if len(pending_polys) >= rebuild_batch:
            indexed_polys.extend(pending_polys)
            pending_polys.clear()
            acc_tree = STRtree(indexed_polys)

        res = cand["res"]
        elem_id = f"W-{view['view_id']}-{len(accepted) + 1:03d}"
        accepted.append({
            "element_id": elem_id,
            "category": "wall",
            "ifc_class": "IfcWall",
            "predefined_type": None,
            "storey_id": view["view_id"],
            "storey_name": view["storey_name"],
            "geometry_type": "vertical_extrusion",
            "profile_mm": res["profile_mm"],
            "centerline_mm": res["centerline_mm"],
            "thickness_mm": res["thickness_mm"],
            "length_mm": res["overlap_length_mm"],
            "z_bottom_mm": round(float(z_bottom_mm), 2),
            "z_top_mm": round(float(z_top_mm), 2),
            "host_id": None,
            "parent_id": None,
            "provenance": {
                "file": "architecture.dxf",
                "view_id": view["view_id"],
                "handles": cand["handles"],
                "layers": cand["layers"],
                "source_type": "computed_double_line",
            },
            "confidence": 0.7,
            "warnings": ["v0.1 未扣除门窗洞口、未屏蔽柱嵌入段，待阶段六优化"],
        })

    # 同向共线连通段合并：把同一堵长墙在 CAD 中被切成的多段短墙拼回一段，
    # 避免候选墙过多、短段无法与参考长墙一一对应（F1 长期为 0）。
    # 参考 BIM 约定 = 一面墙连续跨过门窗洞口为一整条（005 实测参考 317 墙、
    # diag 中位 6001mm）。故 gap 放宽到门/窗洞级别（2500mm）、法向容差放宽到
    # 墙厚级别（120mm，同墙双线中心线法向差≈0，相邻平行墙间距通常>1m 不会误合）。
    accepted = merge_collinear_walls(
        accepted,
        angle_tol_deg=2.0,
        normal_tol_mm=120.0,
        gap_tol_mm=2500.0,
    )

    return accepted, segs


def _wall_axis(w: dict) -> dict | None:
    """返回墙中心线的规范化轴信息：p0, p1, u(单位方向), n(单位法向), ln(长度)。"""
    cl = w.get("centerline_mm")
    if not cl or len(cl) != 2:
        return None
    (x0, y0), (x1, y1) = cl[0], cl[1]
    dx, dy = x1 - x0, y1 - y0
    ln = math.hypot(dx, dy)
    if ln < 1e-6:
        return None
    ux, uy = dx / ln, dy / ln
    # 规范化方向：首分量非负，避免同一直线反向拆入不同桶
    if ux < -1e-9 or (abs(ux) <= 1e-9 and uy < 0):
        ux, uy = -ux, -uy
    nx, ny = -uy, ux
    return {"p0": (float(x0), float(y0)), "p1": (float(x1), float(y1)),
            "u": (ux, uy), "n": (nx, ny), "ln": float(ln)}


def _proj(P, p0, u):
    return (P[0] - p0[0]) * u[0] + (P[1] - p0[1]) * u[1]


def merge_collinear_walls(
    walls: list[dict],
    angle_tol_deg: float = 1.5,
    normal_tol_mm: float = 40.0,
    gap_tol_mm: float = 150.0,
) -> list[dict]:
    """
    合并同向共线且端点相接/近接的墙段。

    把同一堵长墙在 CAD 中被分成的多条短墙段，按方向与共线性聚类，
    再按沿线坐标拼接，输出更少、更长的墙记录，便于与参考长墙一一对应。
    """
    if len(walls) <= 1:
        return walls

    axes = [_wall_axis(w) for w in walls]
    n = len(walls)
    parent = list(range(n))

    def find(a):
        while parent[a] != a:
            parent[a] = parent[parent[a]]
            a = parent[a]
        return a

    def union(a, b):
        ra, rb = find(a), find(b)
        if ra != rb:
            parent[rb] = ra

    step = math.radians(angle_tol_deg)
    buckets: dict[int, list[int]] = {}
    for i, ax in enumerate(axes):
        if ax is None:
            continue
        ux, uy = ax["u"]
        ang = math.atan2(uy, ux)
        buckets.setdefault(int(round(ang / step)), []).append(i)

    for idxs in buckets.values():
        for ii in range(len(idxs)):
            a = idxs[ii]
            ax = axes[a]
            if ax is None:
                continue
            ux, uy = ax["u"]
            nx, ny = ax["n"]
            p0a = ax["p0"]
            ln_a = ax["ln"]
            for jj in range(ii + 1, len(idxs)):
                b = idxs[jj]
                bx = axes[b]
                if bx is None:
                    continue
                # 共线判断：b 的 p0 到直线 a 的法向距离
                dn = abs((bx["p0"][0] - p0a[0]) * nx + (bx["p0"][1] - p0a[1]) * ny)
                if dn > normal_tol_mm:
                    continue
                # 端点接近判断：b 的两端投影到 a 的沿线坐标，与 a 的 [0, ln_a] 区间
                b0 = _proj(bx["p0"], p0a, (ux, uy))
                b1 = _proj(bx["p1"], p0a, (ux, uy))
                lo = max(0.0, b0, b1)
                hi = min(ln_a, b0, b1)
                # 若两区间有重叠，或间隙在容差内，则可合并
                if lo <= hi + gap_tol_mm:
                    union(a, b)

    # 按分量聚集
    comps: dict[int, list[int]] = {}
    for i in range(n):
        comps.setdefault(find(i), []).append(i)

    merged: list[dict] = []
    merged_counter = 0
    for root, members in comps.items():
        if len(members) == 1:
            merged.append(walls[members[0]])
            continue
        # 以分量首墙为代表方向
        rep = axes[members[0]]
        if rep is None:
            merged.extend(walls[i] for i in members)
            continue
        ux, uy = rep["u"]
        nx, ny = rep["n"]
        p0x, p0y = rep["p0"]
        # 收集各段沿线区间、厚度、handles
        intervals: list[tuple[float, float]] = []
        thicks: list[float] = []
        all_handles: list[str] = []
        for i in members:
            w = walls[i]
            ax = axes[i]
            if ax is None:
                continue
            pa = _proj(ax["p0"], (p0x, p0y), (ux, uy))
            pb = _proj(ax["p1"], (p0x, p0y), (ux, uy))
            intervals.append((min(pa, pb), max(pa, pb)))
            thicks.append(w.get("thickness_mm", 0.0))
            prov = w.get("provenance", {})
            all_handles.extend(prov.get("handles", []))
        intervals.sort(key=lambda iv: iv[0])
        thicks.sort()
        thickness = thicks[len(thicks) // 2]

        # 同一合并分量整体合并为一段（跨越门窗缝隙），使碎墙压回长墙，
        # 从而能与参考长墙按双向覆盖 ≥0.8 @50mm 一一对应。
        comp_min = intervals[0][0]
        comp_max = intervals[-1][1]
        base = walls[members[0]]
        view_id = base["provenance"].get("view_id", "")
        if comp_max - comp_min < 50.0:
            continue
        x0 = p0x + ux * comp_min
        y0 = p0y + uy * comp_min
        x1 = p0x + ux * comp_max
        y1 = p0y + uy * comp_max
        half = thickness / 2.0
        # 四角（CCW）：p0 偏 +n/2, p1 偏 +n/2, p1 偏 -n/2, p0 偏 -n/2
        p1 = [round(x0 + nx * half, 2), round(y0 + ny * half, 2)]
        p2 = [round(x1 + nx * half, 2), round(y1 + ny * half, 2)]
        p3 = [round(x1 - nx * half, 2), round(y1 - ny * half, 2)]
        p4 = [round(x0 - nx * half, 2), round(y0 - ny * half, 2)]
        merged_counter += 1
        merged.append({
            "element_id": f"W-{view_id}-Merged-{merged_counter:03d}",
            "category": "wall",
            "ifc_class": "IfcWall",
            "predefined_type": None,
            "storey_id": base["storey_id"],
            "storey_name": base["storey_name"],
            "geometry_type": "vertical_extrusion",
            "profile_mm": [p1, p2, p3, p4],
            "centerline_mm": [[round(x0, 2), round(y0, 2)], [round(x1, 2), round(y1, 2)]],
            "thickness_mm": round(thickness, 2),
            "length_mm": round(comp_max - comp_min, 2),
            "z_bottom_mm": base["z_bottom_mm"],
            "z_top_mm": base["z_top_mm"],
            "host_id": None,
            "parent_id": None,
            "provenance": {
                "file": base["provenance"].get("file", "architecture.dxf"),
                "view_id": view_id,
                "handles": sorted(set(all_handles)),
                "layers": base["provenance"].get("layers", []),
                "source_type": "computed_double_line_merged",
            },
            "confidence": 0.7,
            "warnings": list(base.get("warnings", [])),
        })

    return merged
