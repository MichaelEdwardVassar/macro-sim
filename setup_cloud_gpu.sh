#!/usr/bin/env bash
set -euo pipefail

PYTHON_VERSION="${PYTHON_VERSION:-3.12}"
VENV_DIR="${VENV_DIR:-.venv}"

if [[ -d "/workspace" && -w "/workspace" ]]; then
    CACHE_ROOT="/workspace/.cache_sfc"
else
    CACHE_ROOT="${HOME}/.cache_sfc"
fi
mkdir -p "${CACHE_ROOT}/huggingface" "${CACHE_ROOT}/vllm" "${CACHE_ROOT}/uv"

if ! command -v nvidia-smi >/dev/null 2>&1; then
    echo "ERROR: nvidia-smi not found. Launch on an A100/H100 GPU instance."
    exit 1
fi

GPU_INFO="$(nvidia-smi --query-gpu=name,memory.total,driver_version --format=csv,noheader | head -n1)"
DRIVER_MAJOR="$(nvidia-smi --query-gpu=driver_version --format=csv,noheader | head -n1 | cut -d'.' -f1 | tr -dc '0-9')"
echo "[GPU] Detected: ${GPU_INFO}"

if command -v apt-get >/dev/null 2>&1 && [[ "${EUID}" -eq 0 ]]; then
    apt-get update -qq
    DEBIAN_FRONTEND=noninteractive apt-get install -y -qq \
        git curl build-essential cmake ninja-build pkg-config libssl-dev rclone >/dev/null || true
fi

if ! command -v uv >/dev/null 2>&1; then
    curl -LsSf https://astral.sh/uv/install.sh | sh
    export PATH="${HOME}/.local/bin:${PATH}"
fi

export UV_CACHE_DIR="${CACHE_ROOT}/uv"
uv venv "${VENV_DIR}" --python "${PYTHON_VERSION}" --seed
# shellcheck disable=SC1091
source "${VENV_DIR}/bin/activate"

if [[ "${DRIVER_MAJOR}" -ge 580 ]]; then
    echo "[CUDA] Driver ${DRIVER_MAJOR}.x >= 580 -> installing vLLM 0.34.0 (cu130)"
    uv pip install "vllm==0.34.0" --torch-backend=cu130
else
    echo "[CUDA] Driver ${DRIVER_MAJOR}.x < 580 -> installing vLLM (cu124)"
    uv pip install "vllm>=0.23.0,<0.35.0" --torch-backend=cu124
fi

uv pip install -r requirements.txt

cat > .env_gpu <<EOF
export HF_HOME="${CACHE_ROOT}/huggingface"
export VLLM_CACHE_DIR="${CACHE_ROOT}/vllm"
export HF_HUB_ENABLE_HF_TRANSFER=1
export PYTORCH_CUDA_ALLOC_CONF="expandable_segments:True"
export VLLM_WORKER_MULTIPROC_METHOD="spawn"
export TOKENIZERS_PARALLELISM="false"
export TRL_EXPERIMENTAL_SILENCE="1"
EOF

if ! grep -q ".env_gpu" "${VENV_DIR}/bin/activate"; then
    echo "[ -f \"\$(pwd)/.env_gpu\" ] && source \"\$(pwd)/.env_gpu\"" >> "${VENV_DIR}/bin/activate"
fi
source .env_gpu

python3 - <<'PY'
import torch, vllm, trl, bitsandbytes, unsloth, mistral_common
assert torch.cuda.is_available(), "CUDA unavailable!"
vram_gb = torch.cuda.get_device_properties(0).total_memory / (1024 ** 3)
assert torch.cuda.is_bf16_supported(), "BF16 required!"
print(f"  [OK] {torch.cuda.get_device_name(0)} ({vram_gb:.1f} GB VRAM) | Torch {torch.__version__} | vLLM {vllm.__version__}")
PY
