# Mixxx integration process

> AI-generated documentation starts here.

This repository is the canonical publication home of the machine-independent Mixxx integration process, superseding the retired first-generation process gist, together with optional host execution scaffolding. It began as a private review snapshot of the integration-process rework. It is not a Mixxx source mirror and does not contain feature-branch content.

The root commit snapshots the integration-process files exactly as promoted in `mxmilkiib/mixxx` at `b8e45eb0c5d0146e717c1f9cf9cb153e0b03c1fa`. Commits through `431096f6eed86dfe14fd793a3e1a2e025c1eb764` reconstruct logical development stages from timestamped working backups; in that lineage, the seven core process files end byte-identically with the current scratch rework state. Later commits add optional host scaffolding without modifying those core files.

## Included

- `INTEGRATION.md`
- `mixxx-milkii-integration-update-branches.sh`
- `mixxx-milkii-integration-pre-push.sh`
- `mixxx-milkii-integration-push-changed-throttled.sh`
- `mixxx-milkii-integration-gdb-run.sh`
- `.github/workflows/mixxx-milkii-integration-auto-promote.yml`
- `.github/workflows/mixxx-milkii-integration-manjaro-release.yml`
- `host-scaffolding/` - optional machine-independent systemd and tmux-dashboard scaffolding, explicitly outside the integration manifest and core process files

## Excluded

- The full Mixxx source tree and feature-branch content
- Machine execution profiles such as `~/.config/mixxx-integration/config.sh`
- Host-specific systemd unit instances, the current workstation's dashboard implementation, fixed-run CI watchers, migration helpers, and incident-repair tooling
- Timestamped backup artifacts and transient validation state

## Interpretation

The intermediate reconstructed commits are logical process snapshots, not independently validated release points. The core process files in the final tree are the authoritative snapshot of the integration-process rework; `host-scaffolding/` is optional operational material outside the integration manifest. This repository is the canonical publication home of the process, superseding the retired first-generation process gist at <https://gist.github.com/mxmilkiib/5fb35c401736efed47ad7d78268c80b6>, which remains frozen as a historical archive. Deploying this rework into the live `integration` branch remains a separate infrastructure cycle requiring explicit validation and authorization.

> AI-generated documentation ends here.
