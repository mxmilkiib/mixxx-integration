# Mixxx integration rework snapshot

> AI-generated snapshot documentation starts here.

This private repository preserves the machine-independent Mixxx integration-process rework as a small reviewable snapshot. It is not a Mixxx source mirror and does not contain feature-branch content.

The root commit snapshots the integration-process files exactly as promoted in `mxmilkiib/mixxx` at `b8e45eb0c5d0146e717c1f9cf9cb153e0b03c1fa`. Subsequent commits reconstruct logical development stages from timestamped working backups, ending byte-identically with the current scratch rework state.

## Included

- `INTEGRATION.md`
- `mixxx-milkii-integration-update-branches.sh`
- `mixxx-milkii-integration-pre-push.sh`
- `mixxx-milkii-integration-push-changed-throttled.sh`
- `mixxx-milkii-integration-gdb-run.sh`
- `.github/workflows/mixxx-milkii-integration-auto-promote.yml`
- `.github/workflows/mixxx-milkii-integration-manjaro-release.yml`

## Excluded

- The full Mixxx source tree and feature-branch content
- Machine execution profiles such as `~/.config/mixxx-integration/config.sh`
- systemd units, tmux dashboards, CI watchers, migration helpers, and incident-repair tooling
- Timestamped backup artifacts and transient validation state

## Interpretation

The intermediate commits are reconstructed logical process snapshots, not independently validated release points. The final tree is the authoritative snapshot content. Deploying this rework into the live `integration` branch or process gist remains a separate infrastructure cycle requiring explicit validation and authorization.

> AI-generated snapshot documentation ends here.
