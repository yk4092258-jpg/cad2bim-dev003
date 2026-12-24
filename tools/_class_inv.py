import sys
from collections import Counter, defaultdict

sys.path.insert(0, "tools")
import png2svg_eval as ev

present = Counter()
counts = defaultdict(int)
for q in ["001","002","003","004","005","006","007","008","009","010"]:
    W, H, E = ev._elements(f"data/sample_png2svg/{q}/reference.svg")
    seen = set()
    for e in E:
        if e["kind"] == "text" or not e["cls"]:
            continue
        counts[e["cls"]] += 1
        seen.add(e["cls"])
    for c in seen:
        present[c] += 1

print("类别 -> 出现在几道题 / 总元素数（按 出现题数*元素数 排序）")
for c, nq in sorted(present.items(), key=lambda kv: (-kv[1], -counts[kv[0]])):
    print(f"  {c:24s} 题数={nq:2d} 元素={counts[c]:5d}")