# -*- coding: utf-8 -*-
entry = """

---

## R20 · 12-25 00:06–00:25 · 004 补梁根因反转（重要修正）

- 深夜把 004 从"标注解析"一路挖到底，**推翻了自己上一轮的假设**：
  - ~~"1KL 前缀正则不匹配"~~ → 管线正则本可 search 命中；
  - ~~"MIF 编码导致标题盲"~~ → `decode_dxf_escapes` 正常，601 条中文关键词解码成功；
  - ~~"分类词缺梁配筋"~~ → `struct_splitter` 分类词已含"梁配筋图"。
- **真实链条**（`tools/_004_split.py` 离线重放 + 真实 held.json 对照）：
  1. 004 结构图分幅/标题全部正确识别（15 张 ST 视图，含"二层梁配筋图"等）；
  2. 但结构图**气泡圆不在气泡层**（641 个 CIRCLE 在 DIMEN，气泡层仅 4 个）→ 通道 B 失效；
  3. 且 **arch F1 自己就没建起参考框架**（真实运行 held：竖轴误识别成 C/D/12）→ struct 连同名轴 fallback 都没有；
  4. → 15 张全 alignment_gate_failed → beam_plans=0。
- **结论**：004 补梁的前置是"轴网提取加固"（普查 004 轴号载体 → 白名单式扩展气泡层/属性块 → 修好 arch F1 后 struct 自动获得参考链）。工单已写 `docs/004补梁_根因修正与工单.md`，含每步验收门与红线（不放宽 150mm 绑定容差、不反推造梁）。
- **深夜纪律**：地基级改动不在无人复核的凌晨合入，工单等早上拍板。
- 探针 6 个（_004_labels/_004_st_probe/_004_enc/_004_cluster/_004_t2/_004_split/_004_gridlayers）随提交归档。
"""
with open("决策日志.md", "a", encoding="utf-8") as f:
    f.write(entry)
print("appended R20")
