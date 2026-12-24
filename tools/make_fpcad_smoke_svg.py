"""生成 FloorPlanCAD 结构的最小测试 SVG（preprocess_svg.py 冒烟夹具）。

字段来源：research/CADTransformer/preprocess/preprocess_svg.py 实际解析代码
（viewBox 整数、g 内 path/circle/ellipse、semanticId/instanceId 属性、
circle 用 cx/cy/r、ellipse 用 cx/cy/rx/ry、path 用 svgpathtools 可解析的 d）。
用途：在 GPU 机器上装好 torch/svgpathtools/bs4 后，验证
  preprocess_svg.py（svg->npy）与 svg2png.py 的管道能走通，再上真数据。
"""
import os

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "data", "fpcad_smoke")

# 语义 id 任意（真实语义表在数据集 json 里），这里只要 int 可解析
PATHS = [
    ("M 100 200 L 900 200", 1, 101),   # 墙线
    ("M 900 200 L 900 700", 1, 102),   # 墙线
    ("M 100 200 A 80 80 0 0 1 180 280", 2, 103),  # 门弧（单弧，两半径相等）
]
CIRCLES = [(500, 450, 30, 3, 201)]      # 圆构件
ELLIPSES = [(300, 600, 40, 25, 4, 202)]  # 椭圆洁具


def build_svg(path):
    body = "\n    ".join(
        f'<path d="{d}" semanticId="{sid}" instanceId="{iid}"/>' for d, sid, iid in PATHS
    )
    circ = "\n    ".join(
        f'<circle cx="{cx}" cy="{cy}" r="{r}" semanticId="{sid}" instanceId="{iid}"/>'
        for cx, cy, r, sid, iid in CIRCLES
    )
    ell = "\n    ".join(
        f'<ellipse cx="{cx}" cy="{cy}" rx="{rx}" ry="{ry}" semanticId="{sid}" instanceId="{iid}"/>'
        for cx, cy, rx, ry, sid, iid in ELLIPSES
    )
    svg = f"""<?xml version="1.0" encoding="UTF-8"?>
<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1000 900" width="1000" height="900">
  <g id="layer1">
    {body}
    {circ}
    {ell}
  </g>
</svg>
"""
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write(svg)
    print("wrote", path)


if __name__ == "__main__":
    build_svg(os.path.join(OUT, "train", "smoke_001.svg"))
    build_svg(os.path.join(OUT, "test", "smoke_002.svg"))
    print("下一步（GPU/装有 torch+svgpathtools+bs4 的机器）：")
    print("  python research/CADTransformer/preprocess/preprocess_svg.py -i data/fpcad_smoke/train -o data/fpcad_smoke/npy --thread_num 2")
