# -*- coding: utf-8 -*-
entry = """

---

## R24 · 12-25 01:20 · 实时排行榜 API 定位（公开态为空）

- 浏览器实测：天池排行榜 SPA 数据端点已找到并验证可用（HTTP 200 / code=SUCCESS）：
  - `https://tianchi.aliyun.com/v3/proxy/competition/api/race/rank/list?pageNum=1&season=1&raceId=532537`（PNG2SVG）
  - 同路径 `raceId=532538`（CAD2BIM）
- **未登录返回 total=0**（公开态不展示榜单；12-20 的快照分数来自已登录账号）。
- 宝宝登录后在浏览器里直接打开上述 URL 即可拿 JSON 实时榜（或叫我抓）。
- 顺带核实：赛事页显示 **763 支队伍**、总奖金 ¥100000、报名剩 53 天。
"""
with open("决策日志.md", "a", encoding="utf-8") as f:
    f.write(entry)
print("appended R24")
