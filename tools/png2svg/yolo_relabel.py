# -*- coding: utf-8 -*-
"""YOLO 区域→类别重标（R257 实验）：
几何仍来自规则提取的真实线段；类别用预训练 FloorPlanCAD YOLO 框判定。
把中心落在某家具/窗/洞口框内、且当前是 wall/annotation 的 <line> 改标为该语义。
不读 reference.svg（仅用 input PNG + YOLO 权重），合法。

用法: python tools/png2svg/yolo_relabel.py --cand artifacts/cand_ocr4 \
        --out artifacts/cand_yolo --data data/sample_png2svg --cases 001,003
"""
import os, re, sys, glob, argparse
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
sys.path.insert(0, HERE)

LINE_RE = re.compile(r'<line\b([^>]*)/>')
ATTR = lambda b, k: (re.search(r'\b%s="(-?[\d.]+)"' % k, b) or [None, None])[1]

# YOLO 原始类名 -> 赛题语义（只取当前恒 0 且 YOLO 可提供的类）
Y2S = {
    "sink": "sink", "bath_tub": "bathtub", "bath": "bathtub",
    "toilet": "toilet", "squat_toilet": "squat_toilet", "urinal": "urinal",
    "sofa": "sofa", "bed": "bed", "chair": "chair", "table": "table",
    "window": "glass", "bay_window": "glass", "blind_window": "glass",
    "opening_symbol": "opening", "washing_machine": "other_plumbing_fixture",
    "elevator": "elevator",
}
RELABEL_SRC = {"wall", "annotation"}  # 只从这两类偷，不动 grid/stairs/door/column
RELABEL_DST = set(Y2S.values())


def predict_boxes(model, png, conf, imgsz):
    r = model.predict(png, conf=conf, imgsz=imgsz, verbose=False, device="cpu")[0]
    out = []
    for b in r.boxes:
        cn = model.names[int(b.cls.item())]
        sem = Y2S.get(cn)
        if not sem:
            continue
        x1, y1, x2, y2 = [float(v) for v in b.xyxy[0].tolist()]
        out.append((sem, x1, y1, x2, y2))
    return out


def relabel_svg(text, boxes, max_side_frac):
    # 面积上限：框任一边 > 图尺寸*frac 视为误检大框，丢弃（保护 wall 不被整图吞掉）
    def ok(x1, y1, x2, y2, W, H):
        return (x2 - x1) <= W * max_side_frac and (y2 - y1) <= H * max_side_frac
    m = re.search(r'viewBox="0 0 ([\d.]+) ([\d.]+)"', text)
    W, H = (float(m.group(1)), float(m.group(2))) if m else (1e9, 1e9)
    boxes = [bx for bx in boxes if ok(bx[1], bx[2], bx[3], bx[4], W, H)]
    arr = np.array([[b[1], b[2], b[3], b[4]] for b in boxes], dtype=float) if boxes else np.zeros((0, 4))
    sems = [b[0] for b in boxes]
    changed = {}

    def _inside(x, y):
        if not len(arr):
            return None
        ins = np.where((arr[:, 0] <= x) & (x <= arr[:, 2]) &
                       (arr[:, 1] <= y) & (y <= arr[:, 3]))[0]
        if not len(ins):
            return None
        best = min(ins, key=lambda i: (arr[i][2]-arr[i][0])*(arr[i][3]-arr[i][1]))
        return sems[best]

    def repl(mo):
        blob = mo.group(1)
        sm = re.search(r'data-semantic-name="([^"]+)"', blob)
        if not sm or sm.group(1) not in RELABEL_SRC:
            return mo.group(0)
        try:
            x1, y1 = float(ATTR(blob, "x1")), float(ATTR(blob, "y1"))
            x2, y2 = float(ATTR(blob, "x2")), float(ATTR(blob, "y2"))
        except (TypeError, ValueError):
            return mo.group(0)
        # 完整包含判据：两端点都在框内才重标（中心判据会把穿框而过的墙线也偷走）
        new = _inside(x1, y1)
        if new is not None and new == _inside(x2, y2):
            if new in RELABEL_DST and new != sm.group(1):
                changed[new] = changed.get(new, 0) + 1
                nb = blob[:sm.start()] + 'data-semantic-name="%s"' % new + blob[sm.end():]
                return '<line%s/>' % nb
        return mo.group(0)

    new_text = LINE_RE.sub(repl, text)
    return new_text, changed


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--cand", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--data", default=os.path.join(ROOT, "data", "sample_png2svg"))
    ap.add_argument("--cases", default="")
    ap.add_argument("--conf", type=float, default=0.02)
    ap.add_argument("--imgsz", type=int, default=1280)
    ap.add_argument("--max-side-frac", type=float, default=0.12)
    a = ap.parse_args()
    from ultralytics import YOLO
    from huggingface_hub import snapshot_download
    d = snapshot_download("mudasir13cs/floorcad-yolov8n-detect")
    pts = sorted(glob.glob(os.path.join(d, "*.pt")), key=os.path.getsize, reverse=True)
    model = YOLO(pts[0])
    os.makedirs(a.out, exist_ok=True)
    cases = [c for c in sorted(os.listdir(a.cand)) if c.endswith(".svg")]
    if a.cases:
        want = set(x.strip() for x in a.cases.split(","))
        cases = [c for c in cases if c[:-4] in want]
    for cf in cases:
        cid = cf[:-4]
        g = glob.glob(os.path.join(a.data, cid, "input", "*.png"))
        svg_path = os.path.join(a.cand, cf)
        if not g or not os.path.isfile(svg_path):
            print("skip", cid); continue
        boxes = predict_boxes(model, g[0], a.conf, a.imgsz)
        text = open(svg_path, encoding="utf-8").read()
        new_text, changed = relabel_svg(text, boxes, a.max_side_frac)
        open(os.path.join(a.out, cf), "w", encoding="utf-8").write(new_text)
        print("[%s] yolo_semb=%d relabeled=%s" % (cid, len(boxes), changed), flush=True)


if __name__ == "__main__":
    main()
