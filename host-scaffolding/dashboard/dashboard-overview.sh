#!/usr/bin/env bash
set -euo pipefail

DASHBOARD_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
SCAFFOLD_ROOT="$(cd -- "$DASHBOARD_DIR/.." && pwd)"
# shellcheck disable=SC1091
source "$SCAFFOLD_ROOT/libexec/mixxx-integration-environment.sh"

while true; do
    printf '\033[H\033[J'
    python3 "$DASHBOARD_DIR/dashboard-render-summary.py" 2>&1 || true
    sleep 5
done
