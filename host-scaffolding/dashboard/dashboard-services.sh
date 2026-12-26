#!/usr/bin/env bash
set -euo pipefail

DASHBOARD_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
SCAFFOLD_ROOT="$(cd -- "$DASHBOARD_DIR/.." && pwd)"
# shellcheck disable=SC1091
source "$SCAFFOLD_ROOT/libexec/mixxx-integration-environment.sh"

while true; do
    printf '\033[H\033[J'
    printf 'integration services and events - %s\n' "$(date -u '+%Y-%m-%d %H:%M:%S UTC')"
    printf '%s\n' '=========================================================================='

    printf '\nservice states:\n'
    mapfile -t units < <(systemctl --user list-unit-files --no-legend 'mixxx-integration*' 2>/dev/null | awk '{print $1}' | sort -u)
    if [[ ${#units[@]} -eq 0 ]]; then
        printf '  no mixxx-integration user units found\n'
    else
        for unit in "${units[@]}"; do
            active=$(systemctl --user is-active "$unit" 2>/dev/null || true)
            enabled=$(systemctl --user is-enabled "$unit" 2>/dev/null || true)
            printf '  %-58s %-10s %s\n' "$unit" "${active:-unknown}" "${enabled:-unknown}"
        done
    fi

    printf '\nsleep inhibitors:\n'
    systemd-inhibit --list --no-pager 2>/dev/null | grep -E 'Mixxx-integration|mixxx-integration' || printf '  none\n'

    latest_repair_log=$(ls -t "$MIXXX_INTEGRATION_STATE_DIR"/*repair*/supervisor.log 2>/dev/null | head -n 1 || true)
    latest_repair_dir=""
    if [[ -n "$latest_repair_log" ]]; then
        latest_repair_dir=$(dirname "$latest_repair_log")
    fi

    if [[ -n "$latest_repair_dir" ]]; then
        printf '\nrepair markers (%s):\n' "$(basename "$latest_repair_dir")"
        for marker in branch-validation.done remerge.done integration-validation.done success failed; do
            path="$latest_repair_dir/$marker"
            if [[ -f "$path" ]]; then
                printf '  %-28s %s\n' "$marker" "$(head -n 1 "$path" 2>/dev/null)"
            else
                printf '  %-28s -\n' "$marker"
            fi
        done
    else
        printf '\nrepair markers:\n  no repair state found under %s\n' "$MIXXX_INTEGRATION_STATE_DIR"
    fi

    printf '\nrecent push events:\n'
    if [[ -f "$MIXXX_INTEGRATION_CACHE_DIR/push-changed/push-events.tsv" ]]; then
        tail -n 5 "$MIXXX_INTEGRATION_CACHE_DIR/push-changed/push-events.tsv" 2>/dev/null | sed 's/^/  /'
    else
        printf '  none\n'
    fi

    if [[ -n "$latest_repair_dir" ]]; then
        printf '\nrecent repair supervisor entries (%s):\n' "$(basename "$latest_repair_dir")"
        tail -n 10 "$latest_repair_dir/supervisor.log" 2>/dev/null | sed -e 's/\x1b\[[0-9;]*[A-Za-z]//g' -e 's/^/  /' || true
    fi

    sleep 8
done
