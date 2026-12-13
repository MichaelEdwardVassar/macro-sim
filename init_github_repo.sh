#!/usr/bin/env bash
# ==============================================================================
# init_github_repo.sh
# Initializes a clean Git repository for AB-SFC v5.3 + Magistral-24B RLVR
# and optionally creates & pushes to a private GitHub repository.
#
# Prerequisites on macOS:
#   xcode-select --install   (needed if /usr/bin/git prompts for CLT)
#   brew install gh && gh auth login   (optional, for 1-command GitHub push)
# ==============================================================================
set -euo pipefail

REPO_NAME="${1:-ab-sfc-v53-rlvr}"

if [[ -d ".tools/git-env/bin" ]]; then
    export PATH="$(pwd)/.tools/git-env/bin:${PATH}"
fi

if ! git --version >/dev/null 2>&1; then
    echo "[Error] macOS Command Line Tools (git) are not installed yet."
    echo "Run:  xcode-select --install"
    exit 1
fi

if [[ ! -d ".git" ]]; then
    git init -b main
fi

git add \
    .gitignore \
    README.md \
    DECISION_RULES.md \
    requirements.txt \
    clean_sfc_v5_0.py \
    clean_sfc_v5_2_patch.py \
    clean_sfc_v5_3.py \
    manual_policy_sim_v53.py \
    tx_inspector_v53.py \
    stress_test_v5_0.py \
    build_dataset_v51.py \
    train_24b_grpo.py \
    eval_v51_benchmarks.py \
    eval_v51_rollout_80q.py \
    setup_cloud_gpu.sh \
    run_all.sh \
    build_deploy_bundle.py \
    deploy_v53_h100.sh \
    init_github_repo.sh

if ! git diff --cached --quiet; then
    git commit -m "Initial commit: AB-SFC v5.3 closed-economy simulator + Magistral-24B RLVR pipeline"
    echo "[Git] Committed verified AB-SFC v5.3 codebase on branch 'main'."
else
    echo "[Git] Working tree already committed."
fi

if command -v gh >/dev/null 2>&1 && gh auth status >/dev/null 2>&1; then
    echo "[GitHub] Creating private repository '${REPO_NAME}' and pushing..."
    gh repo create "${REPO_NAME}" --private --source=. --remote=origin --push
else
    echo ""
    echo "Local Git commit is ready. To push to GitHub:"
    echo "  Option A (GitHub CLI):  gh auth login && gh repo create ${REPO_NAME} --private --source=. --remote=origin --push"
    echo "  Option B (Remote URL):  git remote add origin https://github.com/<YOUR_USER>/${REPO_NAME}.git && git push -u origin main"
fi
