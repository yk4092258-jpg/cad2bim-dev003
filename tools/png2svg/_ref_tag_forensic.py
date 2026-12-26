# -*- coding: utf-8 -*-
"""取证：reference.svg 每个语义类别用什么图元标签与尺寸特征。"""
import io, math, os, re
from collections import Counter, defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
D_TAG = re.compile(r"<([a-zA-Z]+)([^>]*)>")
D_ATTR = re.compile(r'([a-zA-Z-]+)\s*=\s*"([^"]*)"')
PATH_CMD = re.compile(r"([MmLlHhVvCcSsQqTtAaZz])")

stats = defaultdict(lambda: {"tags": Counter(), "n": 0, "dims": [], "cmds": Counter(), "ln": []})
for q in sorted(os.listdir(os.path.join(ROOT, "data"))):
    if not q.startswith("sample"):
        continue
    qdir = os.path.join(ROOT, "data", q)
    if not os.path.isdir(qdir):
        continue
    for sub in sorted(os.listdir(qdir)):
        p = os.path.join(qdir, sub, "reference.svg")
        if not os.path.isfile(p):
            continue
        s = io.open(p, encoding="utf-8", errors="ignore").read()
        for m in D_TAG.finditer(s):
            tag, attrs_txt = m.group(1), m.group(2)
            if tag.lower() in ("svg", "g", "defs", "style"):
                continue
            at = dict(D_ATTR.findall(attrs_txt))
            cls = at.get("data-semantic-name") or at.get("class") or ""
            if not cls:
                continue
            st = stats[cls]
            st["n"] += 1
            st["tags"][tag] += 1
            try:
                if tag == "rect":
                    st["dims"].append((float(at.get("width", 0)), float(at.get("height", 0))))
                elif tag == "circle":
                    r = float(at.get("r", 0))
                    st["dims"].append((2 * r, 2 * r))
                elif tag == "line":
                    L = math.hypot(float(at["x2"]) - float(at["x1"]), float(at["y2"]) - float(at["y1"]))
                    st["ln"].append(L)
            except (ValueError, KeyError):
                pass
            d = at.get("d", "")
            if d:
                for c in set("".join(PATH_CMD.findall(d)).upper()):
                    st["cmds"][c] += 1

print("类别                     件数  tags                          线长p50 rect尺寸p50  cmds")
for cls, st in sorted(stats.items(), key=lambda x: -x[1]["n"]):
    tags = str(st["tags"].most_common(3))[:40]
    ln = f"{sorted(st['ln'])[len(st['ln'])//2]:.0f}" if st["ln"] else "-"
    dm = ""
    if st["dims"]:
        ws = sorted(d[0] for d in st["dims"])
        hs = sorted(d[1] for d in st["dims"])
        dm = f"{ws[len(ws)//2]:.0f}x{hs[len(hs)//2]:.0f}"
    cmds = "".join(sorted(st["cmds"])) or "-"
    print(f"{cls[:24]:24s} {st['n']:5d}  {tags:40s} {ln:7s} {dm:12s} {cmds}")
