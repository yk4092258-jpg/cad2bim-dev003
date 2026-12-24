# -*- coding: utf-8 -*-
entry = """

---

## R18 · 12-24 23:55 · 交付包自检（本地，不上传）

- `_check_pkg.py` 参数化（可指任意批次目录）。对 `artifacts/prelim_v1` 跑通：
  - zip 根目录扁平 `001.ifc..010.ifc` ✓ 无嵌套 ✓ 包 4.77MB
  - 全部 IFC4 schema ✓
  - 3D 几何数与有效构件吻合：001=1505 / 002=2069 / 003=2600 / 004=2470 / 006=5799 / 007=1477 / 008=1785 / 009=2068 / 010=672
  - 005 = 空壳（products=10, 3Dgeom=0）——与 held 结论一致，若团队决定交 005 需先解决 D 轴判读
- **再次声明**：zip 仅生成在 `artifacts/`（gitignore 内），未向任何平台提交。
- 复赛时团队可直接 `python _check_pkg.py artifacts/<批次> out.zip` 复验。
"""
with open("决策日志.md", "a", encoding="utf-8") as f:
    f.write(entry)
print("appended R18")
