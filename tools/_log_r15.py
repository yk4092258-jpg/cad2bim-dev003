# -*- coding: utf-8 -*-
entry = """

---

## R15 · 12-24 23:10–23:25 · GPU 自查 + 路线 A 数据侧工程化

- **本机硬件核实**：无 NVIDIA 卡（Intel Iris Xe 核显 + 远程虚拟显卡），空闲内存仅 4GB，D 盘 127GB。→ CADTransformer 微调**不可能在本机跑**；租卡涉及账号/付费，等你决定。
- **路线 A 前置工程已完成**（这样你一旦点头 GPU，当天就能开训）：
  - `scripts/fpcad_prep.py` 已提交：download（官方页核实的三个 Drive ID，非仓库内置旧 ID）→ extract → rasterize → npy → status 五段式，幂等可续跑。
  - **读码纠偏**：CADTransformer 的 README 参数是过时的（写 `--train_00/--svg_dir`），实际 `svg2png.py` 只吃 `--data_save_dir` 且期望 `train/train/svg_gt` 嵌套结构；官方页现在也没有独立 val 卷（脚本已注明用 val_ratio 现场切）。全部以代码为准写进注释，避免团队踩坑。
- 本轮无模型分数变化（数据侧工程）。PNG2SVG 分数定格：mean_total **0.489**（cat 0.0997 / text 0.508 / IoU 0.695）。
"""
with open("决策日志.md", "a", encoding="utf-8") as f:
    f.write(entry)
print("appended R15")
