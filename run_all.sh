#!/usr/bin/env bash
set -euo pipefail

MODE="full_gpu"
BASE_MODEL="${BASE_MODEL:-mistralai/Magistral-Small-2507}"
export SFC_FORECAST_SCHEMA="${SFC_FORECAST_SCHEMA:-v51}"
case "${SFC_FORECAST_SCHEMA}" in
    v51|housing) ;;
    *) echo "SFC_FORECAST_SCHEMA must be v51 or housing" >&2; exit 2 ;;
esac
FORMAT="${SFC_FORECAST_SCHEMA}-v2"
CKPT_PREFIX="${CKPT_PREFIX:-checkpoints/magistral_24b_sfc_${FORMAT}}"
GCS_BUCKET="${GCS_BUCKET:-}"
RCLONE_GDRIVE_DEST="${RCLONE_GDRIVE_DEST:-}"
HF_UPLOAD_REPO="${HF_UPLOAD_REPO:-}"
AUTO_POWEROFF="${AUTO_POWEROFF:-0}"
POWEROFF_ON_FAILURE="${POWEROFF_ON_FAILURE:-0}"

if [[ -x ".venv/bin/python" ]]; then
    PY_BIN=".venv/bin/python"
else
    PY_BIN="python3"
fi

if [[ "${1:-}" == "--cpu-smoke" ]]; then
    MODE="cpu_smoke"
fi

sync_artifacts_to_cloud() {
    local stage_tag="${1:-final}"
    echo "[Backup] Syncing checkpoints & results (tag=${stage_tag})..."

    if [[ -n "${GCS_BUCKET}" ]]; then
        if command -v gcloud >/dev/null 2>&1; then
            gcloud storage rsync --recursive results "${GCS_BUCKET}/results" || true
            gcloud storage rsync --recursive checkpoints "${GCS_BUCKET}/checkpoints" || true
        elif command -v gsutil >/dev/null 2>&1; then
            gsutil -m rsync -r results "${GCS_BUCKET}/results" || true
            gsutil -m rsync -r checkpoints "${GCS_BUCKET}/checkpoints" || true
        fi
    fi

    if [[ -n "${RCLONE_GDRIVE_DEST}" ]] && command -v rclone >/dev/null 2>&1; then
        rclone copy results "${RCLONE_GDRIVE_DEST}/results" --transfers 4 || true
        rclone copy "${CKPT_PREFIX}_grpo" "${RCLONE_GDRIVE_DEST}/magistral_24b_sfc_grpo" --transfers 4 || true
    fi

    if [[ -n "${HF_UPLOAD_REPO}" ]] && command -v huggingface-cli >/dev/null 2>&1; then
        if [[ -d "${CKPT_PREFIX}_grpo" ]]; then
            huggingface-cli upload "${HF_UPLOAD_REPO}" "${CKPT_PREFIX}_grpo" "adapter_grpo" --private || true
        fi
        huggingface-cli upload "${HF_UPLOAD_REPO}" results "results" --private || true
    fi
}

shutdown_instance_safely() {
    echo "[Auto-Poweroff] Flushing disks and stopping cloud GPU billing..."
    sync
    if [[ -n "${RUNPOD_POD_ID:-}" ]] && command -v runpodctl >/dev/null 2>&1; then
        runpodctl stop pod "${RUNPOD_POD_ID}" || true
    elif [[ "${EUID}" -eq 0 ]]; then
        poweroff || shutdown -h now || true
    elif command -v sudo >/dev/null 2>&1; then
        sudo -n poweroff || sudo -n shutdown -h now || true
    fi
}

on_exit_trap() {
    local exit_code=$?
    if [[ "${MODE}" == "full_gpu" ]]; then
        sync_artifacts_to_cloud "exit_${exit_code}"
        if [[ "${exit_code}" -eq 0 && "${AUTO_POWEROFF}" == "1" ]]; then
            shutdown_instance_safely
        elif [[ "${exit_code}" -ne 0 && "${POWEROFF_ON_FAILURE}" == "1" ]]; then
            shutdown_instance_safely
        fi
    fi
    exit "${exit_code}"
}
trap on_exit_trap EXIT

echo "======================================================================"
echo " [Step 0/6] Static Syntax & 10-Module Cross-File Import Verification"
echo "======================================================================"
"${PY_BIN}" -m py_compile \
    clean_sfc_v5_0.py \
    clean_sfc_v5_2_patch.py \
    clean_sfc_v5_3.py \
    manual_policy_sim_v53.py \
    tx_inspector_v53.py \
    stress_test_v5_0.py \
    build_dataset_v51.py \
    train_24b_grpo.py \
    eval_v51_benchmarks.py \
    eval_v51_rollout_80q.py

"${PY_BIN}" -c "
import clean_sfc_v5_0, clean_sfc_v5_2_patch, clean_sfc_v5_3
import manual_policy_sim_v53, tx_inspector_v53
import stress_test_v5_0, build_dataset_v51, train_24b_grpo, eval_v51_benchmarks, eval_v51_rollout_80q
assert stress_test_v5_0.HardenedMacroEconomyV51 is clean_sfc_v5_3.MacroEconomyV53
assert set(build_dataset_v51.PERTURB_STD) == set(eval_v51_rollout_80q.LEVEL_SCALES_V51)
print('Verified format', build_dataset_v51.FORMAT, 'with', len(build_dataset_v51.TARGET_KEYS_V51), 'targets')
"

echo "======================================================================"
echo " [Step 1/6] 50-Seed Adversarial ZLB (0.5%) / Volcker (16%) Stress Gate"
echo "======================================================================"
"${PY_BIN}" stress_test_v5_0.py

echo "======================================================================"
echo " [Step 2/6] Building v5.3 Perturbed 1-Step & 4Q Chained Datasets"
echo "======================================================================"
mkdir -p data checkpoints results
if [[ ! -s "data/${FORMAT}/train_sfc_v51.jsonl" || ! -s "data/${FORMAT}/train_episodes_4q_v51.jsonl" || ! -s "data/${FORMAT}/eval_sfc_v51.jsonl" ]]; then
    "${PY_BIN}" build_dataset_v51.py
else
    echo "[Skip] Existing dataset files found in data/${FORMAT}/."
fi

if [[ "${MODE}" == "cpu_smoke" ]]; then
    echo "======================================================================"
    echo " [CPU Smoke Mode] Running 1-Step & 80-Quarter Tabular Baselines"
    echo "======================================================================"
    "${PY_BIN}" eval_v51_benchmarks.py --backend baselines_only --include-adversarial
    "${PY_BIN}" eval_v51_rollout_80q.py --backend baselines_only --horizon 80
    echo "[PASS] CPU smoke verification finished cleanly."
    exit 0
fi

echo "======================================================================"
echo " [Step 3/6] Stage 1: 24B QLoRA SFT Warmup"
echo "======================================================================"
"${PY_BIN}" train_24b_grpo.py --stage sft --model "${BASE_MODEL}" --out "${CKPT_PREFIX}"
sync_artifacts_to_cloud "after_sft"

echo "======================================================================"
echo " [Step 4/6] Stage 2: 24B 1-Step Perturbed-State GRPO (400 Steps)"
echo "======================================================================"
"${PY_BIN}" train_24b_grpo.py --stage grpo_1q --model "${BASE_MODEL}" --out "${CKPT_PREFIX}"
sync_artifacts_to_cloud "after_grpo_1q"

echo "======================================================================"
echo " [Step 5/6] Stage 3: 24B 4-Quarter Chained Closed-Loop GRPO (250 Steps)"
echo "======================================================================"
"${PY_BIN}" train_24b_grpo.py --stage grpo_4q --model "${BASE_MODEL}" --out "${CKPT_PREFIX}"
sync_artifacts_to_cloud "after_grpo_4q"

echo "======================================================================"
echo " [Step 6/6] Final Evaluation: 1-Step Shocks + 80-Quarter (20-Yr) Rollout"
echo "======================================================================"
"${PY_BIN}" eval_v51_benchmarks.py \
    --backend vllm \
    --base-model "${BASE_MODEL}" \
    --grpo-lora "${CKPT_PREFIX}_grpo" \
    --include-adversarial

"${PY_BIN}" eval_v51_rollout_80q.py \
    --backend vllm \
    --base-model "${BASE_MODEL}" \
    --grpo-lora "${CKPT_PREFIX}_grpo" \
    --horizon 80

echo "All v5.3 training & 80Q evaluation stages complete!"
