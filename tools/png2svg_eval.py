"""PNG2SVG 局部评测器（本队自建，非官方口径）。

用法：
    .venv\\Scripts\\python tools\\png2svg_eval.py --ref data\\sample_png2svg --cand <目录>

度量（与官方公开口径对齐的近似）：
  · 几何：line / path(M,L,H,V,C,Q,A) / circle 描成 1px 掩膜，计算 IoU
  · 类别：同类元素按质心 <=4px 匹配，算该类 P/R/F1，宏平均
  · 文字：文本内容一致 + 位置 <= max(20, 0.5*字高)
  · 格式：画布一致、只用 4 种对象、几何元素无 transform
总分 = 0.40*几何 + 0.35*类别 + 0.15*文字 + 0.10*格式
"""

import argparse
import json
import math
import os
import re
import sys
import xml.etree.ElementTree as ET

import numpy as np

SVG = "{http://www.w3.org/2000/svg}"
TOL = 4.0
ALLOWED = {"line", "path", "circle", "text"}


def _norm_text(s):
    """官方口径的文字归一：Φ/φ/Ø/ø/⌀/%%131 互通；空白全删（6 B 25 == 6B25）。"""
    s = (s or "").replace("%%131", "Φ")
    for ch in "φØø⌀":
        s = s.replace(ch, "Φ")
    return re.sub(r"\s+", "", s)


def _num(s):
    try:
        return float(s)
    except (TypeError, ValueError):
        return 0.0


def _parse_transform(tf):
    """3x3 仿射矩阵，按 SVG 书写顺序左乘。"""
    m = np.eye(3, dtype=float)
    if not tf:
        return m
    for name, args in re.findall(r"(matrix|translate|scale|rotate)\s*\(([^)]*)\)", tf or ""):
        vals = [float(v) for v in re.split(r"[,\s]+", args.strip()) if v]
        if name == "matrix" and len(vals) == 6:
            t = np.array(
                [[vals[0], vals[2], vals[4]], [vals[1], vals[3], vals[5]], [0, 0, 1]], dtype=float
            )
        elif name == "translate" and len(vals) >= 2:
            t = np.array([[1, 0, vals[0]], [0, 1, vals[1]], [0, 0, 1]], dtype=float)
        elif name == "scale" and len(vals) == 1:
            t = np.array([[vals[0], 0, 0], [0, vals[0], 0], [0, 0, 1]], dtype=float)
        elif name == "scale" and len(vals) >= 2:
            t = np.array([[vals[0], 0, 0], [0, vals[1], 0], [0, 0, 1]], dtype=float)
        elif name == "rotate" and len(vals) >= 3:
            a = math.radians(vals[0])
            c, s = math.cos(a), math.sin(a)
            cx, cy = vals[1], vals[2]
            t = np.array(
                [[c, -s, cx - c * cx + s * cy], [s, c, cy - s * cx - c * cy], [0, 0, 1]], dtype=float
            )
        else:
            continue
        # SVG 语义：transform="A B C" => 矩阵 A·B·C，C 先作用到点。
        # 按字符串顺序左乘累积 = m @ t（曾写成 t @ m 把链序整个反掉，
        # 自对照因两边同错而不显形 —— 文本位置全错的元凶）。
        m = m @ t
    return m


def _apply(m, x, y):
    p = m @ np.array([x, y, 1.0])
    return float(p[0]), float(p[1])


def _path_points(d, m, step=1.5):
    """path d -> 点列表（支持 M/L/H/V/C/Q/A，绝对/相对）。"""
    toks = re.findall(r"[MLHVCSQAZ]|-?(?:\d+\.?\d*|\.\d+)(?:[eE][-+]?\d+)?", d or "")
    pts = []
    cur = (0.0, 0.0)
    start = (0.0, 0.0)
    cmd = None
    i = 0
    _flag_lf = [0, 1]  # 当前 A 命令的 (large-arc, sweep)

    def seg(x1, y1, x2, y2):
        n = max(2, int(math.hypot(x2 - x1, y2 - y1) / step) + 1)
        for k in range(n):
            t = k / (n - 1)
            pts.append(_apply(m, x1 + (x2 - x1) * t, y1 + (y2 - y1) * t))

    def cubic(x1, y1, x2, y2, x3, y3):
        n = max(2, int(math.hypot(x3 - cur[0], y3 - cur[1]) / step) + 1)
        for k in range(n):
            t = k / (n - 1)
            mt = 1 - t
            px = mt**3 * cur[0] + 3 * mt * mt * t * x1 + 3 * mt * t * t * x2 + t**3 * x3
            py = mt**3 * cur[1] + 3 * mt * mt * t * y1 + 3 * mt * t * t * y2 + t**3 * y3
            pts.append(_apply(m, px, py))

    def quad(x1, y1, x2, y2):
        n = max(2, int(math.hypot(x2 - cur[0], y2 - cur[1]) / step) + 1)
        for k in range(n):
            t = k / (n - 1)
            mt = 1 - t
            px = mt * mt * cur[0] + 2 * mt * t * x1 + t * t * x2
            py = mt * mt * cur[1] + 2 * mt * t * y1 + t * t * y2
            pts.append(_apply(m, px, py))

    def arc(rx, ry, x2, y2):
        """真弧采样（endpoint→center 参数化，圆情形 rx=ry，官方规则保证）。

        旧版是纯弦插值：90° 弧的中点偏离真弧 0.29r（r=50 即 15px），
        门弧这类元素在 4px 容差口径下会被系统性误判。
        """
        r = max(rx, ry)
        x1, y1 = cur
        ex, ey = (x2 - x1) / 2.0, (y2 - y1) / 2.0
        e_len = math.hypot(ex, ey)
        if e_len < 1e-9:
            return
        if r < e_len:  # 半径小于弦半长：SVG 规范是放大到 e_len（近似直线）
            r = e_len
        h = math.sqrt(max(0.0, r * r - e_len * e_len))
        nx, ny = -ey / e_len, ex / e_len
        fA = _flag_lf[0]
        fS = _flag_lf[1]
        side = 1.0 if (fA != fS) else -1.0
        cxm, cym = (x1 + x2) / 2.0 + side * h * nx, (y1 + y2) / 2.0 + side * h * ny
        t1 = math.atan2(y1 - cym, x1 - cxm)
        t2 = math.atan2(y2 - cym, x2 - cxm)
        if fS:  # 正角方向（y 向下系里顺时针）
            dt = (t2 - t1) % (2 * math.pi)
        else:
            dt = -((t1 - t2) % (2 * math.pi))
        n = max(2, int(abs(dt) * r / step) + 1)
        for k in range(n + 1):
            t = t1 + dt * k / n
            pts.append(_apply(m, cxm + r * math.cos(t), cym + r * math.sin(t)))

    while i < len(toks):
        t = toks[i]
        if re.fullmatch(r"[MLHVCSQAZ]", t):
            cmd = t
            i += 1
            if cmd in "Zz":
                pts.append(_apply(m, *start))
                cur = start
                continue
        if cmd is None:
            break
        rel = cmd.islower()
        C = cmd.upper()
        if C in "ML":
            x, y = _num(toks[i]), _num(toks[i + 1])
            i += 2
            if rel:
                x += cur[0]
                y += cur[1]
            if C == "M":
                start = (x, y)
            if pts and pts[-1] != (x, y):
                seg(cur[0], cur[1], x, y)
            cur = (x, y)
        elif C in "HV":
            if C == "H":
                x = _num(toks[i])
                i += 1
                if rel:
                    x += cur[0]
                seg(cur[0], cur[1], x, cur[1])
            else:
                y = _num(toks[i])
                i += 1
                if rel:
                    y += cur[1]
                seg(cur[0], cur[1], cur[0], y)
            cur = (x if C == "H" else cur[0], y if C == "V" else cur[1])
        elif C in "CQ":
            if C == "Q":
                x1, y1, x2, y2 = (_num(toks[i + k]) for k in range(4))
                i += 4
                if rel:
                    x1 += cur[0]
                    y1 += cur[1]
                    x2 += cur[0]
                    y2 += cur[1]
                quad(x1, y1, x2, y2)
                cur = (x2, y2)
            else:
                x1, y1, x2, y2, x3, y3 = (_num(toks[i + k]) for k in range(6))
                i += 6
                if rel:
                    x1 += cur[0]
                    y1 += cur[1]
                    x2 += cur[0]
                    y2 += cur[1]
                    x3 += cur[0]
                    y3 += cur[1]
                cubic(x1, y1, x2, y2, x3, y3)
                cur = (x3, y3)
        elif C == "A":
            rx, ry, rot, laf, sf, x2, y2 = (_num(toks[i + k]) for k in range(7))
            i += 7
            if rel:
                x2 += cur[0]
                y2 += cur[1]
            _flag_lf[0] = int(laf)
            _flag_lf[1] = int(sf)
            arc(rx, ry, x2, y2)
            cur = (x2, y2)
    return pts


def _elements(svg_path):
    """返回 (W, H, 元素列表)。元素 = kind/cls/geom/raw。"""
    root = ET.parse(svg_path).getroot()
    W = _num(root.get("width"))
    H = _num(root.get("height"))
    vb = root.get("viewBox")
    if vb:
        parts = [float(v) for v in re.split(r"[,\s]+", vb.strip()) if v]
        if len(parts) == 4:
            W, H = parts[2], parts[3]
    elems = []
    for el in root.iter():
        tag = el.tag.replace(SVG, "") if isinstance(el.tag, str) else ""
        if tag not in ALLOWED:
            continue
        cls = el.get("data-semantic-name") or ""
        if tag == "text":
            m = _parse_transform(el.get("transform"))
            x, y = _apply(m, _num(el.get("x")), _num(el.get("y")))
            fs = _num(el.get("font-size"))
            fs_r = fs * max(abs(m[0][0]), abs(m[1][0]))  # 渲染字高（矩阵线性部分近似）
            txt = "".join(el.itertext()).strip()
            anchor = el.get("text-anchor", "start")
            # 视觉中心（官方口径按"文字中心"判位置）：008 取证参考件全用
            # text-anchor=middle；start 时按 0.7 字宽（参考链自带 scale(0.7,1)）估半宽
            n = len(re.sub(r"\s+", "", txt))
            if anchor == "middle":
                cx = x
            elif anchor == "end":
                cx = x - 0.35 * n * fs_r
            else:
                cx = x + 0.35 * n * fs_r
            cy = y - 0.35 * fs_r
            elems.append(
                {
                    "kind": "text",
                    "cls": cls,
                    "geom": ("text", cx, cy, txt, fs_r),
                    "raw": el.attrib,
                }
            )
            continue
        m = _parse_transform(el.get("transform"))
        if tag == "line":
            geom = (
                _apply(m, _num(el.get("x1")), _num(el.get("y1"))),
                _apply(m, _num(el.get("x2")), _num(el.get("y2"))),
            )
        elif tag == "circle":
            cx, cy = _apply(m, _num(el.get("cx")), _num(el.get("cy")))
            geom = ("circle", cx, cy, abs(_num(el.get("r"))))
        else:
            geom = tuple(_path_points(el.get("d"), m))
            if len(geom) < 2:
                continue
        elems.append({"kind": tag, "cls": cls, "geom": geom, "raw": el.attrib})
    return W, H, elems


def _paint(img, geom, W, H, sw=2):
    """把一个几何画进已有的 bool 画布（只建一次画布，避免逐元素整图分配）。"""
    if geom is None:
        return
    if isinstance(geom, tuple) and len(geom) == 4 and isinstance(geom[0], str):
        _, cx, cy, r = geom
        y0, y1 = max(0, int(cy - r - sw)), min(int(H) + 1, int(cy + r + sw) + 1)
        x0, x1 = max(0, int(cx - r - sw)), min(int(W) + 1, int(cx + r + sw) + 1)
        if y1 <= y0 or x1 <= x0:
            return
        yy, xx = np.ogrid[y0:y1, x0:x1]
        img[y0:y1, x0:x1] |= (xx - cx) ** 2 + (yy - cy) ** 2 <= (r + sw / 2) ** 2
        return
    pts = np.asarray(geom, dtype=float)
    if len(pts) < 2:
        return
    r1 = max(1, int(sw / 2))
    for a, b in zip(pts[:-1], pts[1:]):
        n = max(2, int(math.hypot(b[0] - a[0], b[1] - a[1])) + 1)
        for t in np.linspace(0, 1, n):
            x = int(round(a[0] + (b[0] - a[0]) * t))
            y = int(round(a[1] + (b[1] - a[1]) * t))
            ya, yb = max(0, y - r1), min(int(H) + 1, y + r1 + 1)
            xa, xb = max(0, x - r1), min(int(W) + 1, x + r1 + 1)
            img[ya:yb, xa:xb] = True


def _rep(geom):
    if isinstance(geom, tuple) and len(geom) == 4 and isinstance(geom[0], str):
        return np.array([geom[1], geom[2]], dtype=float)
    if geom[0] == "text":
        return np.array([geom[1], geom[2]], dtype=float)
    return np.asarray(geom, dtype=float).mean(axis=0)


def _samples(geom, step=2.0, nmax=400):
    """几何 -> 按固定空间步长(2px)的采样点集。

    关键：必须按**空间密度**采样，不能按固定点数。否则长线（grid/wall 上千 px）
    若只用 24 点，相邻样本间距 ~70px，即便两根线完全重合，样本点也相距 >4px，
    会把命中误判为 0（本 bug 曾把 grid/wall 的 F1 系统性压成 0）。
    """
    if isinstance(geom, tuple) and len(geom) == 4 and isinstance(geom[0], str):
        _, cx, cy, r = geom
        n = int(min(nmax, max(16, round(2 * math.pi * r / step))))
        t = np.linspace(0, 2 * math.pi, n, endpoint=False)
        return np.stack([cx + r * np.cos(t), cy + r * np.sin(t)], axis=1)
    pts = np.asarray(geom, dtype=float)
    if len(pts) < 2:
        return pts[:1] if len(pts) else np.zeros((1, 2))
    seg = np.linalg.norm(np.diff(pts, axis=0), axis=1)
    s = np.concatenate([[0.0], np.cumsum(seg)])
    total = s[-1]
    n = int(min(nmax, max(2, round(total / step) + 1)))
    ts = np.linspace(0, total, n)
    return np.stack([np.interp(ts, s, pts[:, 0]), np.interp(ts, s, pts[:, 1])], axis=1)


def _f1(refs, cands, tol=TOL, cover=0.85):
    """类别级空间一致 P/R：元素 >=cover 比例的采样点能对上同类点云即算命中。

    比对官方"几何位置容差 4px"的同构近似；对合并/拆分歧义比质心匹配稳健。
    """
    if not refs and not cands:
        return 1.0
    if not refs or not cands:
        return 0.0
    from scipy.spatial import cKDTree  # noqa: PLC0415

    rp = np.vstack([_samples(r["geom"]) for r in refs])
    cp = np.vstack([_samples(c["geom"]) for c in cands])
    rt, ct = cKDTree(rp), cKDTree(cp)

    def _cov(items, tree):
        hits = 0
        for it in items:
            sm = _samples(it["geom"])
            d, _ = tree.query(sm, k=1, distance_upper_bound=tol)
            if float(np.mean(np.isfinite(d))) >= cover:
                hits += 1
        return hits

    prec = _cov(cands, rt) / len(cands)
    rec = _cov(refs, ct) / len(refs)
    return 2 * prec * rec / (prec + rec) if (prec + rec) else 0.0


def evaluate_one(ref_path, cand_path):
    W1, H1, ref = _elements(ref_path)
    W2, H2, cand = _elements(cand_path)
    fmt_ok = abs(W1 - W2) < 1 and abs(H1 - H2) < 1
    bad_tags = {e["kind"] for e in cand} - ALLOWED
    has_geom_tf = any("transform" in e["raw"] and e["kind"] != "text" for e in cand)
    format_score = 1.0 if (fmt_ok and not has_geom_tf and not bad_tags) else 0.0

    ref_geom = [e for e in ref if e["kind"] != "text"]
    cand_geom = [e for e in cand if e["kind"] != "text"]
    ref_text = [e for e in ref if e["kind"] == "text"]
    cand_text = [e for e in cand if e["kind"] == "text"]

    if ref_geom and cand_geom:
        ref_img = np.zeros((int(H1) + 2, int(W1) + 2), dtype=bool)
        cand_img = np.zeros((int(H2) + 2, int(W2) + 2), dtype=bool)
        for e in ref_geom:
            _paint(ref_img, e["geom"], W1, H1)
        for e in cand_geom:
            _paint(cand_img, e["geom"], W2, H2)
        h = min(ref_img.shape[0], cand_img.shape[0])
        w = min(ref_img.shape[1], cand_img.shape[1])
        ref_img, cand_img = ref_img[:h, :w], cand_img[:h, :w]
        inter = int(np.logical_and(ref_img, cand_img).sum())
        union = int(np.logical_or(ref_img, cand_img).sum())
        geom_score = inter / union if union else 0.0
    else:
        geom_score = 0.0

    classes = sorted({e["cls"] for e in ref_geom if e["cls"]} | {e["cls"] for e in cand_geom if e["cls"]})
    per_class = {}
    for c in classes:
        r = [e for e in ref_geom if e["cls"] == c]
        a = [e for e in cand_geom if e["cls"] == c]
        per_class[c] = {
            "f1": round(_f1(r, a), 4),
            "ref": len(r),
            "cand": len(a),
        }
    cat_score = float(np.mean([v["f1"] for v in per_class.values()])) if per_class else 0.0

    tp = 0
    used = set()
    for r in ref_text:
        _, rx, ry, rtxt, rfs = r["geom"]
        rkey = _norm_text(rtxt)
        best, bd = None, 1e9
        for j, c in enumerate(cand_text):
            if j in used:
                continue
            _, cx, cy, ctxt, _ = c["geom"]
            if _norm_text(ctxt) != rkey:
                continue
            d = math.hypot(rx - cx, ry - cy)
            if d < bd:
                best, bd = j, d
        if best is not None and bd <= max(20.0, (rfs or 24) * 0.5):
            used.add(best)
            tp += 1
    prec = tp / len(cand_text) if cand_text else 0.0
    rec = tp / len(ref_text) if ref_text else 0.0
    text_score = 2 * prec * rec / (prec + rec) if (prec + rec) else 0.0

    return {
        "file": os.path.basename(cand_path),
        "size": [W1, H1],
        "geom_iou": round(geom_score, 4),
        "category_f1_macro": round(cat_score, 4),
        "text_f1": round(text_score, 4),
        "format": format_score,
        "total": round(0.40 * geom_score + 0.35 * cat_score + 0.15 * text_score + 0.10 * format_score, 4),
        "classes": per_class,
        "counts": {
            "ref_geom": len(ref_geom),
            "cand_geom": len(cand_geom),
            "ref_text": len(ref_text),
            "cand_text": len(cand_text),
        },
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--ref", required=True)
    ap.add_argument("--cand", required=True)
    ap.add_argument("--out", default=None)
    args = ap.parse_args()

    rows = []
    for q in sorted(os.listdir(args.ref)):
        rdir = os.path.join(args.ref, q)
        rsvg = os.path.join(rdir, "reference.svg")
        if not os.path.isfile(rsvg):
            continue
        cand = os.path.join(args.cand, f"{q}.svg")
        if not os.path.isfile(cand):
            rows.append({"file": f"{q}.svg", "error": "missing candidate"})
            continue
        try:
            rows.append(evaluate_one(rsvg, cand))
        except Exception as e:  # noqa: BLE001
            rows.append({"file": f"{q}.svg", "error": repr(e)})

    ok = [r for r in rows if "error" not in r]
    summary = {
        "questions": len(rows),
        "evaluated": len(ok),
        "mean_total": round(float(np.mean([r["total"] for r in ok])), 4) if ok else 0,
        "mean_geom_iou": round(float(np.mean([r["geom_iou"] for r in ok])), 4) if ok else 0,
        "mean_cat_f1": round(float(np.mean([r["category_f1_macro"] for r in ok])), 4) if ok else 0,
        "mean_text_f1": round(float(np.mean([r["text_f1"] for r in ok])), 4) if ok else 0,
        "rows": rows,
    }
    print(json.dumps({k: v for k, v in summary.items() if k != "rows"}, ensure_ascii=False, indent=2))
    if args.out:
        os.makedirs(os.path.dirname(args.out) or ".", exist_ok=True)
        with open(args.out, "w", encoding="utf-8") as f:
            json.dump(summary, f, ensure_ascii=False, indent=2)
    return 0


if __name__ == "__main__":
    sys.exit(main())
