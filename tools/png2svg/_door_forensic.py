# -*- coding: utf-8 -*-
"""R201 · PNG 门检测的取证第一步: 参考件里的 double_leaf_door / single_leaf_door 到底是什么图元构成?

上一轮已确认: cat_score 是按类宏平均(png2svg_eval.py:406), 而 001 里
  double_leaf_door ref=60 / single_leaf_door ref=4, 候选都是 0 => 两类恒 0 压掉平均 2/8=25%。
本轮按"取证先行"的规矩, 不猜判据, 直接把参考件里这两类的几何形态量出来:
  Q1 用了哪些元素标签(path/line/rect/circle/polyline)?
  Q2 path 的 d 里含哪些命令? 特别是 **A(圆弧)** —— 若门几乎必含弧而其它类很少含弧,
     那"弧"就是独立且安全的判据(glass 失败正是因为它的判据与墙共享特征);
  Q3 弧的半径分布、每扇门几段弧(单开 1 段 / 双开 2 段?)、弧端点连线长度(=门宽);
  Q4 与最近墙线的距离关系(门嵌在墙断口里, 应贴近墙)。
所有结论只来自参考件, 仅用于**设计判据**; 生产实现只用 PNG 自身可得的特征, 不回读参考件。
"""
import io
import os
import re
import sys
from collections import Counter, defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))          # .../tools/png2svg
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))      # 仓库根(本脚本在二级目录, 少算一层会导致 data 路径不存在而静默跳过)

D_TAG = re.compile(r"<([a-zA-Z]+)([^>]*)>")
D_ATTR = re.compile(r'([a-zA-Z-]+)\s*=\s*"([^"]*)"')
PATH_CMD = re.compile(r"([MmLlHhVvCcSsQqTtAaZz])")


def parse(svg_path):
    """返回 [(tag, attrs)]。
    R202 修正: 参考件里类别属性是 **`data-semantic-name`** 而不是 `class`
      (实际结构: `<line stroke="black" ... id="g1" data-semantic-name="grid" x1=.. />`),
      第一版按 `class` 取导致解析到 0 个元素、误报"两类门未出现"。"""
    s = io.open(svg_path, encoding="utf-8", errors="ignore").read()
    out = []
    for m in D_TAG.finditer(s):
        tag, attrs_txt = m.group(1), m.group(2)
        if tag.lower() in ("svg", "g", "defs", "style"):
            continue
        at = dict(D_ATTR.findall(attrs_txt))
        if "data-semantic-name" not in at and "class" not in at:
            continue
        out.append((tag, at))
    return out


def cls_of(at):
    return at.get("data-semantic-name") or at.get("class") or ""


want = sys.argv[1:] or ["001", "002", "003"]
stats = defaultdict(lambda: {"tags": Counter(), "cmds": Counter(), "arcs_per_el": [], "radii": [], "n": 0})

for q in want:
    p = os.path.join(ROOT, "data", "sample_png2svg", q, "reference.svg")
    if not os.path.exists(p):
        continue
    els = parse(p)
    for tag, at in els:
        cls = cls_of(at)
        st = stats[cls]
        st["n"] += 1
        st["tags"][tag] += 1
        d = at.get("d", "")
        if d:
            cmds = PATH_CMD.findall(d)
            for c in set("".join(cmds).upper()):
                st["cmds"][c] += 1
            na = sum(1 for c in cmds if c.upper() == "A")
            if na:
                st["arcs_per_el"].append(na)
                # A rx ry rot large sweep x y
                for mm in re.finditer(r"[Aa]\s+([0-9.]+)[ ,]+([0-9.]+)", d):
                    rx, ry = float(mm.group(1)), float(mm.group(2))
                    st["radii"].append((rx + ry) / 2.0)

print("样本题:", " ".join(want))
print("\n类别                    件数  元素标签分布                path命令集合")
for cls, st in sorted(stats.items(), key=lambda x: -x[1]["n"]):
    tags = dict(st["tags"].most_common(4))
    cmds = "".join(sorted(k for k in st["cmds"]))
    print("  %-22s %5d  %-38s %s" % (cls[:22], st["n"], str(tags)[:38], cmds))

print("\n=== 两类门的弧特征 ===")
for cls in ("single_leaf_door", "double_leaf_door"):
    st = stats.get(cls)
    if not st or not st["n"]:
        print("  %s: 未出现" % cls)
        continue
    a = st["arcs_per_el"]
    r = st["radii"]
    print("  %-18s 件数=%d  含弧元素=%d (%.0f%%)"
          % (cls, st["n"], len(a), 100 * len(a) / st["n"]))
    if a:
        print("      每元素弧段数 分布:", dict(Counter(a).most_common(5)))
    if r:
        rs = sorted(r)
        print("      弧半径 p10/50/90 = %.0f / %.0f / %.0f px  (n=%d)"
              % (rs[len(rs)//10], rs[len(rs)//2], rs[len(rs)*9//10], len(rs)))

print("\n=== 对照: 其它类别的含弧比例(判据独立性) ===")
for cls, st in sorted(stats.items(), key=lambda x: -x[1]["n"]):
    if st["n"] < 3 or cls in ("single_leaf_door", "double_leaf_door"):
        continue
    a = st["arcs_per_el"]
    print("  %-20s 件数=%5d 含弧=%d (%.1f%%)" % (cls[:20], st["n"], len(a), 100 * len(a) / st["n"]))
