#!/usr/bin/env bash
# Checkout launcher. Upload dist/deploy_v53_h100.sh to a machine without the checkout.
set -euo pipefail
here="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
python3 "$here/build_deploy_bundle.py"
if [[ "${1:-}" == "--build-only" ]]; then
    exit 0
fi
exec bash "$here/dist/deploy_v53_h100.sh" "$@"
