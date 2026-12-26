#!/usr/bin/env bash
set -euo pipefail

DASHBOARD_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
SCAFFOLD_ROOT="$(cd -- "$DASHBOARD_DIR/.." && pwd)"
# shellcheck disable=SC1091
source "$SCAFFOLD_ROOT/libexec/mixxx-integration-environment.sh"

LOG_DIR="$MIXXX_INTEGRATION_TEST_LOG_DIR"

while true; do
    printf '\033[H\033[J'
    printf 'current integration test log - %s\n' "$(date -u '+%Y-%m-%d %H:%M:%S UTC')"
    printf '%s\n' '=========================================================================='
    newest=$(ls -t "$LOG_DIR"/*.log 2>/dev/null | head -n 1 || true)
    if [[ -z "$newest" ]]; then
        printf 'no test logs found in %s\n' "$LOG_DIR"
    else
        printf 'log: %s\nmtime: %s\n\n' "$newest" "$(stat -c '%y' "$newest" 2>/dev/null || printf unknown)"
        tail -n 90 "$newest" 2>/dev/null | sed -e 's/\x1b\[[0-9;]*[A-Za-z]//g' || true
    fi
    sleep 3
done
