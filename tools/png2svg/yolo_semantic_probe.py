# -*- coding: utf-8 -*-
"""YOLO(FloorPlanCAD 域) 语义框 -> 赛题语义类 的可行性实测探针。

用途: 只读评测, 不改生产管线。回答三个问题:
  1) 预训练 floorplan 检测器在本赛 30 类里, 有哪些类真能给出"框";
  2) 参考件里该类元素的空间中心, 有多少落在同类框内(= 可用来重标的召回);
  3) 每框会摊到多少参考元素(决定"框内重标"能救回多少元素)。
运行: python tools/png2svg/yolo_semantic_probe.py --pack sample --out artifacts/yolo_probe.json
"""
from __future__ import annotations

import argparse
import collections
import glob
import io
import json
import os
import re
import sys
import time

import cv2
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
sys.path.insert(0, HERE)

# YOLO(FloorPlanCAD) 类名 -> 赛题 data-semantic-name
# 赛题类名以 reference.svg 的 data-semantic-name 为准(下方 ref_inventory 会打印真实清单)
YOLO2SEM = {
    "single_door": ["single_leaf_door", "door"],
    "double_door": ["double_leaf_door"],
    "sliding_door": ["sliding_door", "door"],
    "window": ["window", "glass"],
    "bay_window": ["glass", "window"],
    "blind_window": ["window"],
    "opening_symbol": ["opening"],
    "sink": ["sink"],
    "bath_tub": ["bathtub"],
    "bath": ["bathtub", "bath"],
    "toilet": ["toilet"],
    "squat_toilet": ["squat_toilet"],
    "urinal": ["urinal"],
    "sofa": ["sofa"],
    "bed": ["bed"],
    "chair": ["chair"],
    "table": ["table"],
    "wardrobe": ["wardrobe", "high_cabinet"],
    "high_cabinet": ["high_cabinet"],
    "half_height_cabinet": ["cabinet"],
    "tv_cabinet": ["tv_cabinet"],
    "refrigerator": ["refrigerator"],
    "gas_stove": ["gas_stove"],
    "washing_machine": ["washing_machine"],
    "stair": ["stairs", "stair"],
    "escalator": ["stairs"],
    "elevator": ["elevator"],
    "railing": ["railing"],
    "wall": ["wall"],
    "parking": ["car"],
}

TAG_RE = re.compile(r"<(line|path|circle|text)\b([^>]*)>", re.S)
NUM_RE = re.compile(r"[-+]?\d*\.?\d+(?:[eE][-+]?\d+)?")


def _attr(blob: str, key: str):
    m = re.search(r'\b%s\s*=\s*"([^"]*)"' % re.escape(key), blob)
    return m.group(1) if m else None


def ref_elements(svg_path: str):
    """返回 [(semantic, tag, x, y)] —— 每个参考图元一个代表点(未做 transform 投影,
    仅用于快速判定"框内有没有东西"; 精细口径交给 png2svg_eval.py)。"""
    s = io.open(svg_path, encoding="utf-8").read()
    out = []
    for tag, blob in TAG_RE.findall(s):
        sem = _attr(blob, "data-semantic-name") or _attr(blob, "class") or "?"
        if tag == "line":
            x1, y1 = _attr(blob, "x1"), _attr(blob, "y1")
            x2, y2 = _attr(blob, "x2"), _attr(blob, "y2")
            if None in (x1, y1, x2, y2):
                continue
            out.append((sem, tag, (float(x1) + float(x2)) / 2.0, (float(y1) + float(y2)) / 2.0))
        elif tag == "circle":
            cx, cy = _attr(blob, "cx"), _attr(blob, "cy")
            if None in (cx, cy):
                continue
            out.append((sem, tag, float(cx), float(cy)))
        elif tag == "text":
            x, y = _attr(blob, "x"), _attr(blob, "y")
            if None in (x, y):
                continue
            out.append((sem, tag, float(x), float(y)))
        else:  # path: 用 d 里所有数字对的均值
            d = _attr(blob, "d")
            if not d:
                continue
            n = [float(v) for v in NUM_RE.findall(d)]
            xs, ys = n[0::2], n[1::2]
            if not xs or not ys:
                continue
            out.append((sem, tag, sum(xs) / len(xs), sum(ys) / len(ys)))
    return out


def _iou(a, b):
    ax1, ay1, ax2, ay2 = a
    bx1, by1, bx2, by2 = b
    ix = max(0.0, min(ax2, bx2) - max(ax1, bx1))
    iy = max(0.0, min(ay2, by2) - max(ay1, by1))
    inter = ix * iy
    ua = max(0.0, ax2 - ax1) * max(0.0, ay2 - ay1) + max(0.0, bx2 - bx1) * max(0.0, by2 - by1) - inter
    return inter / ua if ua > 0 else 0.0


def predict_boxes(m, img_path, conf, imgsz, tile=0, stride=0):
    """返回 [(cls_name, x1, y1, x2, y2, score)]。tile>0 时分块推理并把框映射回全图,
    使块内目标尺度接近模型训练尺度(FloorPlanCAD 原图 ~1000px, 本赛画布 4120px)。"""
    img = cv2.imread(img_path, cv2.IMREAD_COLOR)
    if img is None:
        return []
    H, W = img.shape[:2]
    raw = []
    if tile and tile > 0:
        st = stride or int(tile * 0.75)
        ys = list(range(0, max(1, H - tile + 1), st))
        xs = list(range(0, max(1, W - tile + 1), st))
        if ys[-1] + tile < H:
            ys.append(H - tile)
        if xs[-1] + tile < W:
            xs.append(W - tile)
        for y0 in ys:
            for x0 in xs:
                sub = img[y0:y0 + tile, x0:x0 + tile]
                if sub.size == 0:
                    continue
                r = m.predict(sub, conf=conf, imgsz=imgsz, verbose=False, device="cpu")[0]
                for b in r.boxes:
                    x1, y1, x2, y2 = [float(v) for v in b.xyxy[0].tolist()]
                    raw.append((str(r.names[int(b.cls)]), x0 + x1, y0 + y1, x0 + x2, y0 + y2,
                                float(b.conf)))
    else:
        r = m.predict(img_path, conf=conf, imgsz=imgsz, verbose=False, device="cpu")[0]
        for b in r.boxes:
            x1, y1, x2, y2 = [float(v) for v in b.xyxy[0].tolist()]
            raw.append((str(r.names[int(b.cls)]), x1, y1, x2, y2, float(b.conf)))

    # 每类独立 NMS(跨块重复框)
    kept = []
    by_cls = collections.defaultdict(list)
    for it in raw:
        by_cls[it[0]].append(it)
    for _cn, items in by_cls.items():
        items.sort(key=lambda t: -t[5])
        for it in items:
            if all(_iou(it[1:5], k[1:5]) < 0.5 for k in kept if k[0] == it[0]):
                kept.append(it)
    return kept


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--pack", default="sample", help="sample | preliminary")
    ap.add_argument("--cases", default="", help="逗号分隔题号, 空=全部")
    ap.add_argument("--conf", type=float, default=0.25)
    ap.add_argument("--imgsz", type=int, default=1280)
    ap.add_argument("--tile", type=int, default=0, help="分块边长(px), 0=整图直接推理")
    ap.add_argument("--stride", type=int, default=0, help="分块步长, 0=tile*0.75")
    ap.add_argument("--model", default="mudasir13cs/floorcad-yolov8n-detect")
    ap.add_argument("--out", default=os.path.join(ROOT, "artifacts", "yolo_probe.json"))
    a = ap.parse_args()

    from huggingface_hub import snapshot_download
    from ultralytics import YOLO

    d = snapshot_download(a.model)
    cands = sorted(glob.glob(os.path.join(d, "*.pt")), key=os.path.getsize, reverse=True)
    if not cands:
        print(json.dumps({"error": "no .pt in snapshot"}))
        return 1
    m = YOLO(cands[0])
    names = m.names

    pack_dir = os.path.join(ROOT, "data", f"{a.pack}_png2svg")
    cases = [c for c in sorted(os.listdir(pack_dir)) if os.path.isdir(os.path.join(pack_dir, c))]
    if a.cases:
        want = set(x.strip() for x in a.cases.split(",") if x.strip())
        cases = [c for c in cases if c in want]

    report = {"model": a.model, "conf": a.conf, "imgsz": a.imgsz, "cases": {}}
    agg_ref = collections.Counter()
    agg_cov = collections.Counter()   # sem -> 被框覆盖的元素数
    agg_boxes = collections.Counter()  # sem -> 同类框总数
    per_sem_elems = collections.defaultdict(list)

    for c in cases:
        inp = os.path.join(pack_dir, c, "input", f"{c}.png")
        if not os.path.exists(inp):
            g = glob.glob(os.path.join(pack_dir, c, "input", "*.png"))
            if not g:
                report["cases"][c] = {"error": "no input png"}
                continue
            inp = g[0]
        ref = os.path.join(pack_dir, c, "reference.svg")
        if not os.path.exists(ref):
            report["cases"][c] = {"error": "no reference.svg (prelim 无 GT)"}
            continue

        els = ref_elements(ref)
        rc = collections.defaultdict(list)
        for sem, tag, x, y in els:
            rc[sem].append((x, y, tag))
            agg_ref[sem] += 1

        t0 = time.time()
        boxes = predict_boxes(m, inp, a.conf, a.imgsz, a.tile, a.stride)
        dt = time.time() - t0

        # 每个赛题语义类, 收集 YOLO 同类框
        sem_boxes = collections.defaultdict(list)
        raw = collections.Counter()
        for cn, x1, y1, x2, y2, _sc in boxes:
            raw[cn] += 1
            for sem in YOLO2SEM.get(cn, []):
                sem_boxes[sem].append((x1, y1, x2, y2))

        cov = {}
        for sem, pts in rc.items():
            boxes = sem_boxes.get(sem)
            if not boxes:
                cov[sem] = {"ref": len(pts), "boxes": 0, "hit": 0, "hit_ratio": 0.0}
                continue
            arr = np.asarray(boxes, dtype=float)
            hit = 0
            for x, y, _tag in pts:
                if np.any((arr[:, 0] <= x) & (x <= arr[:, 2]) & (arr[:, 1] <= y) & (y <= arr[:, 3])):
                    hit += 1
            cov[sem] = {"ref": len(pts), "boxes": len(boxes), "hit": hit,
                        "hit_ratio": round(hit / len(pts), 4),
                        "elems_per_box": round(len(pts) / len(boxes), 2)}
            agg_cov[sem] += hit
            agg_boxes[sem] += len(boxes)
            per_sem_elems[sem].append(len(pts))

        report["cases"][c] = {
            "yolo_seconds": round(dt, 2),
            "yolo_raw_boxes": dict(raw),
            "ref_total_elems": len(els),
            "coverage": dict(sorted(cov.items(), key=lambda kv: -kv[1]["ref"])),
        }
        print(f"[{c}] {dt:.1f}s ref_elems={len(els)} raw={sum(raw.values())}", flush=True)

    # 汇总: 赛题真实类 -> 平均命中占比 / 平均元素数
    sems = sorted(set(list(agg_ref.keys()) + list(agg_cov.keys())), key=lambda s: -agg_ref[s])
    summary = []
    for s in sems:
        n = agg_ref[s]
        h = agg_cov[s]
        summary.append({"sem": s, "ref_elems_total": n,
                        "covered_by_yolo": h,
                        "cover_ratio": round(h / n, 4) if n else None,
                        "yolo_boxes_total": agg_boxes[s]})
    report["summary"] = summary
    report["ref_inventory_all"] = dict(agg_ref)

    os.makedirs(os.path.dirname(a.out), exist_ok=True)
    with io.open(a.out, "w", encoding="utf-8") as f:
        json.dump(report, f, ensure_ascii=False, indent=1)
    print("\n=== SUMMARY (sem | ref_elems | covered | ratio) ===")
    for row in summary:
        print(f"{row['sem']:<20}\t{row['ref_elems_total']:>6}\t{row['covered_by_yolo']:>6}\t{row['cover_ratio']}")
    print("\nWROTE", a.out)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
