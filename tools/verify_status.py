# -*- coding: utf-8 -*-
"""一键复现自检：pytest 全量 + CAD/PNG 评分器自对照 + 当前分数汇总。
用途：不依赖 AI 叙述，单条命令自证仓库真实状态（防幻觉）。
跑法： .\\.venv\\Scripts\\python.exe tools\\verify_status.py
"""
import subprocess
import sys
import os
import json
import importlib.util

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.chdir(ROOT)
PY = sys.executable


def run(cmd):
    print(f"\n$ {' '.join(cmd)}", flush=True)
    r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="ignore")
    return r


# 1) pytest 全量
print("===== [1/3] pytest 全量 =====")
rp = run([PY, "-m", "pytest", "-q"])
tail = (rp.stdout or "").strip().splitlines()
print("pytest:", tail[-1] if tail else "(无输出)", "exit=", rp.returncode)

# 2) CAD2BIM 自对照（参考 vs 参考 → 应全 100）
print("\n===== [2/3] CAD2BIM 自对照（应 100）=====")
sr = os.path.join("artifacts", "sample_selfref")
os.makedirs(sr, exist_ok=True)
for q in ("001", "002", "003", "004", "005"):
    d = os.path.join(sr, q)
    os.makedirs(d, exist_ok=True)
    src = os.path.join("data", "sample", q, "reference.ifc")
    if os.path.exists(src):
        import shutil
        shutil.copy(src, os.path.join(d, f"{q}.ifc"))
rc = run([PY, "tools/cad2bim_eval.py", "--ref", "data/sample", "--cand", sr, "--out", "artifacts/_verify_cad_self.json"])
cl = [l for l in (rc.stdout or "").splitlines() if "MEAN" in l or "score=" in l]
print("\n".join(cl[-6:]))

# 3) PNG2SVG 自对照 + 当前真实分数
print("\n===== [3/3] PNG2SVG 自对照(应1.0) + 当前分数 =====")
psr = os.path.join("artifacts", "png2svg_selfref")
os.makedirs(psr, exist_ok=True)
for q in ("001", "002", "003", "004", "005", "006", "007", "008", "009", "010"):
    src = os.path.join("data", "sample_png2svg", q, "reference.svg")
    if os.path.exists(src):
        import shutil
        shutil.copy(src, os.path.join(psr, f"{q}.svg"))
rp2 = run([PY, "tools/png2svg_eval.py", "--ref", "data/sample_png2svg", "--cand", psr, "--out", "artifacts/_verify_png_self.json"])
pl = [l for l in (rp2.stdout or "").splitlines() if "mean" in l]
print("PNG自对照:", " ".join(pl) if pl else "(见 _verify_png_self.json)")

def read_mean(path):
    try:
        d = json.load(open(path, encoding="utf-8"))
        return d.get("MEAN") or d.get("mean_total") or d.get("mean_score")
    except Exception:
        return "N/A"

print("\n===== 汇总 =====")
print("CAD 自对照 mean :", read_mean("artifacts/_verify_cad_self.json"), "(期望 100)")
print("PNG 自对照 mean :", read_mean("artifacts/_verify_png_self.json"), "(期望 1.0)")
print("CAD 当前分数    :", read_mean("artifacts/eval_after_revert.json"), "(eval_after_revert.json)")
print("PNG 当前分数    :", read_mean("artifacts/eval_png2svg_sample_ocr.json"), "(带OCR)")
