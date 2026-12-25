#!/usr/bin/env bash
# GPU end-to-end pipeline (CADTransformer). Run ONLY on an NVIDIA GPU + online box.
# usage: GPU=1 bash scripts/gpu_pipeline.sh [all|data|train|check]
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"; cd "$ROOT"
CT="$ROOT/research/CADTransformer"; DATA="$ROOT/data/floorplancad"
PRE="$ROOT/pretrained_models"; HRNET="$PRE/hrnetv2_w48_imagenet_pretrained.pth"
MAX_PRIM="${MAX_PRIM:-4000}"; GPUS="${GPUS:-1}"
log(){ echo "==== $* ===="; }
need_gpu(){ command -v nvidia-smi >/dev/null 2>&1 || { echo "NO nvidia-smi"; exit 2; }; nvidia-smi -L | head -n "$GPUS"; }
check_torch(){ python -c "import torch; assert torch.cuda.is_available(),'no cuda'; print(torch.__version__, torch.version.cuda, torch.cuda.device_count())" || { echo "install torch+detectron2 etc"; exit 3; }; }
ensure_repo(){ [ -d "$CT" ] || git clone https://github.com/VITA-Group/CADTransformer "$CT"; }
ensure_hrnet(){ [ -f "$HRNET" ] || { mkdir -p "$PRE"; wget -O "$HRNET" "https://huggingface.co/ManasaG/net-hrnetv2_w48_imagenet_pretrained/resolve/main/hrnetv2_w48_imagenet_pretrained.pth" || echo "WARN place $HRNET manually"; }; }
do_data(){ ensure_repo; python scripts/fpcad_prep.py download || true; python scripts/fpcad_prep.py extract; python scripts/fpcad_prep.py rasterize; python scripts/fpcad_prep.py npy; python scripts/fpcad_prep.py status; }
do_train(){ need_gpu; check_torch; ensure_hrnet; cd "$CT"; CUDA_VISIBLE_DEVICES=$(seq -s, 0 $((GPUS-1))) python -m torch.distributed.launch --nproc_per_node="$GPUS" train_cad_ddp.py --data_root "$DATA" --pretrained_model "$HRNET" --max_prim "$MAX_PRIM" --log_dir "$ROOT/artifacts/ct_train"; cd "$ROOT"; }
do_check(){ need_gpu; check_torch; python tools/verify_status.py || true; }
case "${1:-all}" in
  data) do_data;; train) do_train;; check) do_check;;
  all) do_data; do_train;;
  *) echo "usage: bash scripts/gpu_pipeline.sh [all|data|train|check]"; exit 1;;
esac
log "DONE ${1:-all}"
