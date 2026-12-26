#!/usr/bin/env bash
set -euo pipefail

DASHBOARD_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
SCAFFOLD_ROOT="$(cd -- "$DASHBOARD_DIR/.." && pwd)"
# shellcheck disable=SC1091
source "$SCAFFOLD_ROOT/libexec/mixxx-integration-environment.sh"

SESSION="$MIXXX_INTEGRATION_TMUX_SESSION"
INTEGRATION_DIR="$MIXXX_INTEGRATION_INTEGRATION_DIR"

session_exists() {
    tmux has-session -t "$SESSION" 2>/dev/null
}

ensure_session() {
    if session_exists; then
        return 0
    fi

    local overview_cmd current_cmd services_cmd repair_cmd ci_cmd status_cmd
    overview_cmd=$(printf '%q' "$DASHBOARD_DIR/dashboard-overview.sh")
    current_cmd=$(printf '%q' "$DASHBOARD_DIR/dashboard-current-test.sh")
    services_cmd=$(printf '%q' "$DASHBOARD_DIR/dashboard-services.sh")
    repair_cmd=$(printf '%q' "$DASHBOARD_DIR/dashboard-repair-log.sh")
    ci_cmd=$(printf '%q' "$DASHBOARD_DIR/dashboard-ci-watch.sh")
    status_cmd=$(printf 'tail -n 100 -F %q 2>/dev/null' "$MIXXX_INTEGRATION_STATUS_FILE")

    tmux new-session -d -s "$SESSION" -n overview -c "$INTEGRATION_DIR" "$overview_cmd"

    tmux split-window -v -p 42 -t "$SESSION:overview.0" "$status_cmd"
    tmux split-window -h -p 66 -t "$SESSION:overview.1" "$current_cmd"
    tmux split-window -h -p 50 -t "$SESSION:overview.2" "$services_cmd"
    tmux select-pane -t "$SESSION:overview.0"

    tmux new-window -t "$SESSION" -n repair-log -c "$INTEGRATION_DIR" "$repair_cmd"
    tmux new-window -t "$SESSION" -n ci-watch -c "$INTEGRATION_DIR" "$ci_cmd"
    tmux new-window -t "$SESSION" -n shell -c "$INTEGRATION_DIR"

    tmux select-window -t "$SESSION:overview"
    tmux set-option -t "$SESSION" mouse on >/dev/null
    tmux set-option -t "$SESSION" pane-border-status top >/dev/null
    tmux set-option -t "$SESSION" pane-border-format ' #{pane_index}: #{pane_current_command} ' >/dev/null
    tmux set-option -t "$SESSION" status-right ' mixxx integration | %Y-%m-%d %H:%M ' >/dev/null
}

case "${1:---attach}" in
    --ensure)
        ensure_session
        ;;
    --attach)
        ensure_session
        exec tmux attach-session -t "$SESSION"
        ;;
    --supervise)
        while true; do
            ensure_session
            sleep 20
        done
        ;;
    --stop)
        tmux kill-session -t "$SESSION" 2>/dev/null || true
        ;;
    *)
        printf 'usage: %s [--attach|--ensure|--supervise|--stop]\n' "$0" >&2
        exit 2
        ;;
esac
