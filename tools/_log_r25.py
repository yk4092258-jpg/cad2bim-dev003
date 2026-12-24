# -*- coding: utf-8 -*-
entry = """

---

## R25 · 12-25 01:30 · 路线 A 数据管道冒烟（发现上游必崩 bug）

- 生成 FloorPlanCAD 结构冒烟夹具 `tools/make_fpcad_smoke_svg.py`（字段全部来自
  preprocess_svg.py 实际解析代码：viewBox 整数、g 内 path/circle/ellipse、
  semanticId/instanceId、弧 d 两半径相等）。
- 用上游同款解析栈（svgpathtools.parse_path + ET）本机冒烟：**5 元素全解析（含弧 path）**。
- **上游 bug 实锤**：CADTransformer 的 svg2png.py / preprocess_svg.py 都 import
  `_utils_dataset`，仓库文件名却是 `utils_dataset.py` → 原样执行必 ImportError。
  已在 `scripts/fpcad_prep.py` 加 `_fix_upstream_import()` 自动补别名文件（rasterize/npy 前触发），
  并写入模型路线文档"冒烟验证与上游坑"节。
- 预处理依赖面核实：svgpathtools / bs4 / pandas / numpy（torch 仅 preprocess_svg 的最近邻需要）。
- 意义：早上若批 GPU，数据管道是**验证过**的状态，不是"理论上能跑"。
"""
with open("决策日志.md", "a", encoding="utf-8") as f:
    f.write(entry)
print("appended R25")
