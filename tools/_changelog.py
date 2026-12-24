import subprocess

log = subprocess.run(
    ["git", "log", "--pretty=format:%h|%ad|%s", "--date=format:%m-%d %H:%M",
     "--since=2026-12-24 03:30"],
    capture_output=True, text=True, encoding="utf-8", errors="replace",
).stdout
lines = [l for l in log.splitlines() if l.strip()]
groups = {
    "PNG2SVG 提取/评测": [], "CAD2BIM 诊断/文档": [], "路线A 准备": [],
    "工程卫生": [], "其他": [],
}
for l in lines:
    h, d, s = l.split("|", 2)
    t = f"`{h}` {d} — {s[:100]}"
    if any(k in s for k in ("png2svg", "PNG2SVG", "stairs", "grid", "arc", "ocr", "OCR", "text", "morph", "eval", "dash", "glass", "elevator", "column", "rotat")):
        groups["PNG2SVG 提取/评测"].append(t)
    elif any(k in s for k in ("004", "005", "010", "route-A", "route A", "fpcad", "CADTransformer", "002")):
        groups["CAD2BIM 诊断/文档"].append(t)
    elif any(k in s for k in ("fpcad", "smoke", "route")):
        groups["路线A 准备"].append(t)
    elif any(k in s for k in ("test", "deps", "conftest", "chore", "docs", "README", "check_pkg")):
        groups["工程卫生"].append(t)
    else:
        groups["其他"].append(t)

out = ["# 今晚提交清单（12-24 03:30 起，%d 条，按类归组）" % len(lines), ""]
for g, items in groups.items():
    if not items:
        continue
    out.append(f"## {g}（{len(items)}）")
    out += ["- " + i for i in items]
    out.append("")
open("docs/今晚提交清单_20261224.md", "w", encoding="utf-8").write("\n".join(out))
print("wrote docs/今晚提交清单_20261224.md with", len(lines), "commits")
