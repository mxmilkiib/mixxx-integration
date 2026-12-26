#!/usr/bin/env bash
set -u

DASHBOARD_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
SCAFFOLD_ROOT="$(cd -- "$DASHBOARD_DIR/.." && pwd)"
# shellcheck disable=SC1091
source "$SCAFFOLD_ROOT/libexec/mixxx-integration-environment.sh"

while true; do
    latest=$(ls -t "$MIXXX_INTEGRATION_STATE_DIR"/integration-ci-watch*.log 2>/dev/null | head -n 1 || true)
    clear 2>/dev/null || true
    if [[ -n "$latest" && -f "$latest" ]]; then
        printf 'CI watch log: %s\nupdated: %s\n\n' "$latest" "$(date -u '+%Y-%m-%d %H:%M:%S UTC')"
        tail -n 150 "$latest" 2>/dev/null || true
    else
        printf 'No integration CI watch log is present under %s\n' "$MIXXX_INTEGRATION_STATE_DIR"
    fi
    sleep 15
done
