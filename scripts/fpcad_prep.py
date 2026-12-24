"""FloorPlanCAD 下载 + 预处理一键脚本（CADTransformer 微调路线的数据侧）。

背景见 docs/PNG2SVG_模型路线_20261224.md。本脚本只做数据侧，训练需 CUDA GPU
（本机无 N 卡，勿在本地跑完整流程；租卡实例上跑本脚本 + train.sh）。

用法（在有 GPU 的机器上）：
    python scripts/fpcad_prep.py download          # gdown 拉三卷（约几十 GB，D 盘）
    python scripts/fpcad_prep.py extract           # 解到 data/floorplancad/svg_raw
    python scripts/fpcad_prep.py rasterize         # 调 CADTransformer svg2png.py (scale 7)
    python scripts/fpcad_prep.py npy               # 调 preprocess_svg.py 出训练 npy
    python scripts/fpcad_prep.py status            # 各阶段产物核对

依赖：gdown（脚本会提示安装）。CADTransformer 仓库需先克隆到 research/CADTransformer/
（本仓库 .gitignore 已忽略 research/，克隆命令见 docs/PNG2SVG_模型路线_20261224.md）。

Drive ID 来源：floorplancad.github.io 页面（2026-12-24 核读，Train1/Train2/Test 三卷；
官方仓库 download_data.py 里的默认 ID 是旧版，不用）。
"""

import argparse
import os
import subprocess
import sys

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW_ZIP = os.path.join(BASE, "data", "floorplancad", "zips")
SVG_RAW = os.path.join(BASE, "data", "floorplancad", "svg_raw")
PROCESSED = os.path.join(BASE, "data", "floorplancad", "svg_processed")
CT_DIR = os.path.join(BASE, "research", "CADTransformer")

FILES = {
    "train-00": "1HcyKt6qWeXog-tRfvEjdO3O3TN91PXGL",
    "train-01": "1kSS7OB_EEu7VJzb0W8DK9_nu1EvshioV",
    "test-00": "1jxpYgxnLUbXEzMOsjaMPQFSuvmvHimiZ",
}


def _fix_upstream_import():
    """上游 bug：preprocess 脚本 import _utils_dataset，仓库文件名却是 utils_dataset.py。
    自动补一份别名文件（不覆盖已有），否则 preprocess_svg/svg2png 必 ImportError。"""
    src = os.path.join(CT_DIR, "preprocess", "utils_dataset.py")
    dst = os.path.join(CT_DIR, "preprocess", "_utils_dataset.py")
    if os.path.isfile(src) and not os.path.isfile(dst):
        import shutil
        shutil.copyfile(src, dst)
        print("已补 preprocess/_utils_dataset.py（上游 import 名不匹配 bug 的别名补丁）")


def run(cmd):
    print("+", " ".join(cmd), flush=True)
    return subprocess.call(cmd) == 0


def do_download():
    os.makedirs(RAW_ZIP, exist_ok=True)
    for name, fid in FILES.items():
        out = os.path.join(RAW_ZIP, name + ".zip")
        if os.path.isfile(out) and os.path.getsize(out) > 100_000_000:
            print("skip", name, "(exists)")
            continue
        ok = run([sys.executable, "-m", "gdown", "--id", fid, "-O", out])
        if not ok:
            print("FAIL", name, "—— Google Drive 大文件可能需确认页，试加 --fuzzy 或手动下载")
            return False
    return True


def do_extract():
    import zipfile

    os.makedirs(SVG_RAW, exist_ok=True)
    for name in FILES:
        zp = os.path.join(RAW_ZIP, name + ".zip")
        target = os.path.join(SVG_RAW, name)
        if os.path.isdir(target) and os.listdir(target):
            print("skip", name, "(extracted)")
            continue
        if not os.path.isfile(zp):
            print("missing zip:", zp)
            return False
        print("extracting", name, "...")
        with zipfile.ZipFile(zp) as z:
            z.extractall(target)
    print("""
[结构核对] 上游 preprocess/svg2png.py 期望（已读码核实）：
  {svg_raw}/train/train/svg_gt/*.svg   <- train-00/train-01 合并到 train/
  {svg_raw}/val/val/svg_gt/*.svg       <- 官方页当前无独立 val 卷；svg2png 支持 val_ratio 现场切
  {svg_raw}/test/test/svg_gt/*.svg
解压后请按实际目录名做一层 move/link（各卷内部结构只有下载后才能核实，不猜）。
""".format(svg_raw=SVG_RAW))
    return True


def do_rasterize():
    _fix_upstream_import()
    # 核对记录（2026-12-24）：仓库 README 示例写 --train_00/--svg_dir 等，但仓库内
    # preprocess/svg2png.py 实际参数是 --data_save_dir（脚本以代码为准，README 过时）。
    # 输出直接落在 data_save_dir 下的 svg/{train,val,test} 与 png/{...}。
    args = [sys.executable, os.path.join(CT_DIR, "preprocess", "svg2png.py"),
            "--data_save_dir", SVG_RAW,
            "--scale", "7", "--cvt_color", "--thread_num", "8"]
    return run(args)


def do_npy():
    _fix_upstream_import()
    for split in ("train", "test", "val"):
        src = os.path.join(SVG_RAW, "svg", split)
        out = os.path.join(SVG_RAW, "npy", split)
        if not os.path.isdir(src):
            print("skip", split, "(no svg)")
            continue
        os.makedirs(out, exist_ok=True)
        if not run([sys.executable, os.path.join(CT_DIR, "preprocess", "preprocess_svg.py"),
                    "-i", src, "-o", out, "--thread_num", "8"]):
            return False
    print("训练时 --data_root 指向", SVG_RAW)
    return True


def do_status():
    def size(p):
        if not os.path.exists(p):
            return "-"
        if os.path.isfile(p):
            return "%.1fGB" % (os.path.getsize(p) / 1e9)
        n = sum(len(f) for _, _, f in os.walk(p))
        return "%d files" % n

    for label, path in [("zips", RAW_ZIP), ("svg_raw", SVG_RAW), ("processed", PROCESSED),
                        ("CADTransformer", CT_DIR)]:
        print(f"  {label:15s} {size(path)}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("stage", choices=["download", "extract", "rasterize", "npy", "status"])
    args = ap.parse_args()
    if args.stage == "download":
        sys.exit(0 if do_download() else 1)
    if args.stage == "extract":
        sys.exit(0 if do_extract() else 1)
    if args.stage == "rasterize":
        sys.exit(0 if do_rasterize() else 1)
    if args.stage == "npy":
        sys.exit(0 if do_npy() else 1)
    do_status()


if __name__ == "__main__":
    main()
