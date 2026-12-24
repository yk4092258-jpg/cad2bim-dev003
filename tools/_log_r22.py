# -*- coding: utf-8 -*-
# 1) 日志 R22
entry = """

---

## R22 · 12-25 00:59–01:10 · 测试卫生：新鲜克隆全绿

- `tests/conftest.py` 新增（清单项"18 条环境性失败"落地）：
  - pytest 9 新式 `hookimpl(wrapper=True)` 钩子，把"缺历史验收批次产物"的 FileNotFoundError 精准转 skip；
  - 谓词做了分隔符折叠（异常文本里混着双反斜杠，`replace` 版匹配不上——两轮调试定位）；
  - 只认 8 个批次前缀（codex_acceptance/p11/p12/p13/p19/p23/p27/antigravity_handoff），其它 FileNotFoundError 照常 fail，不吞真 bug；
  - 产物补齐后自动恢复真实执行。
- **效果**：新鲜工作区 `pytest -q` = 532 passed / 50 skipped / **0 failed**（exit 0）。
- 一页纸同步更新。至此"可不拍板直接做"清单只剩 005 楼梯（归入方向自适应工单）。
"""
with open("决策日志.md", "a", encoding="utf-8") as f:
    f.write(entry)

# 2) 一页纸更新
p = "cad2bim/docs/晨间一页纸_20261225.md"
s = open(p, encoding="utf-8").read()
s = s.replace(
    "- 18 条 pytest 失败 = 缺历史验收产物目录，改 skip-if-missing 或重跑验收批次",
    "- ~~18 条 pytest 失败~~ **已修**：conftest 精准 skip-if-missing，新鲜克隆 532 passed / 0 failed"
)
open(p, "w", encoding="utf-8").write(s)
print("R22 + one-pager updated")
