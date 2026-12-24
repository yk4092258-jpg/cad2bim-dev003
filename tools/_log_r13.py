# -*- coding: utf-8 -*-
entry = """

---

## R13 · 12-24 23:10–23:25 · 门弧专项（两次探测后判不可行，停）

- 动机：门是最后一个"弧尺寸够大（r 30~90px）"的类族，洁具已证不可达（2px 微弧）。
- 探测链（`tools/_arc_probe.py` / `_arc_probe2.py` / `_arc_ab.py`）：
  1. HoughCircles param2=40 → 001 全图只回 1 个圆；降到 18 → 397 个候选。
  2. 圆周 ink-run 过滤（55~135° 连续段 + 覆盖率≤0.85）→ 001 得 24 条弧候选。
  3. 端点复现验证（把弧按参考同款 path 近似写进基线输出跑评测）：**double_leaf_door F1=0.0**（24 cand vs 60 ref），cat 纹丝不动 0.1426。
- 死因（三条都占）：
  1. Hough 圆心误差 ±3px + 起止角量化误差 → 弧端点过不了 4px 容差；
  2. 双开门两叶弧共享圆心，HoughCircles minDist=25 天然把第二叶压掉（"2-run 圆"在 001 检出 0 个）；
  3. 门叶线（ref 30 条）需要"弧-线铰接"关系建模，未做。
- **结论**：门弧与洁具同判 —— classical CV 在 4px 容差下不可达类族。今晚功能开发全部收官。

## 最终交付状态（12-24 23:25）
- origin/main @ 含今晚全部提交；working tree clean。
- PNG2SVG sample：mean_total **0.489**（0.3176 起步，+54%），cat 0.0997，text 0.508，IoU 0.695。
- prelim PNG2SVG 20 题：最终管线输出全套（终检全绿）。
- CAD2BIM：10 题批跑基线复现 + 005/010 证据缺口定案。
- 决策日志 R1–R13 完整，含"待宝宝拍板"四条与终审表。
"""
with open("决策日志.md", "a", encoding="utf-8") as f:
    f.write(entry)
print("appended")
