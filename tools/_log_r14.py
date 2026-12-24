# -*- coding: utf-8 -*-
entry = """

---

## R14 · 12-24 23:05–23:30 · GitHub 挖掘（用户交代项，补上）

- **本赛题公开方案：无**。赛事 2026-11 上线（华建集团+同济，双题独立排名：PNG2SVG=532537 / CAD2BIM=532538），2027-02-15 截止。主办方自述在做"工程矢量多模态基座模型"——赛题就是按模型路线设计的。
- **CADTransformer (CVPR22 Oral, MIT) 已克隆** `research/CADTransformer/`（gitignore 已加 research/）：任务完全对口（raster→矢量图元+语义标注），**无任务权重**，需 FloorPlanCAD 自训（论文 24GB 显存@12000 图元）。
- **FloorPlanCAD 数据集核实**：官方页 200 可达，15,663 张（SVG+PNG 成对），CC BY-NC，Train1/Train2/Test 三个 Google Drive 分卷。注意项目 2022 年停运，实际拉取需验证。
- StarVector 判不匹配（icon 域）。web_fetch 对 api.github/raw 被本机 DNS 拦（解析到 127.0.0.1），git clone 通道正常——记录环境特性。
- **产出**：`docs/PNG2SVG_模型路线_20261224.md` 已提交推送。核心决策点：**有没有 GPU** → 有则路线 A（CADTransformer 微调，3-7 天，我可以先写数据/预处理脚本）；无则路线 B（Hough+最小二乘精化门弧，1-2 天，上限 cat+0.04）。
"""
with open("决策日志.md", "a", encoding="utf-8") as f:
    f.write(entry)
print("appended R14")
