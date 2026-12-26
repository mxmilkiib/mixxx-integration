# Optional host scaffolding

> AI-generated scaffolding documentation starts here.

This directory contains machine-independent operational scaffolding for running the integration pipeline under a host supervisor. It is deliberately outside the authoritative integration manifest: these files are not required by the universal process, are not `infrastructure_files`, and are optional operational material rather than core process files.

The templates remove workstation-specific assumptions such as a particular external-media mount, filesystem UUID, incident-specific repair names, fixed CI run IDs, and absolute home-directory paths. Host-specific values are supplied through environment variables or `~/.config/mixxx-integration/config.sh`.

## Layout

- `dashboard/` - tmux dashboard panes and summary renderer
- `bin/integration-supervise` - resolves a job name to `<state-dir>/<job>/supervise.sh` and execs it
- `bin/integration-ci-watch` - polls one exact GitHub Actions run until completion
- `libexec/mixxx-integration-environment.sh` - shared environment/profile loading
- `systemd/` - user-unit templates and static units

## Installation example

```bash
mkdir -p ~/.local/share/mixxx-integration
cp -a host-scaffolding/dashboard ~/.local/share/mixxx-integration/
cp -a host-scaffolding/bin ~/.local/share/mixxx-integration/
cp -a host-scaffolding/libexec ~/.local/share/mixxx-integration/
cp -a host-scaffolding/systemd/. ~/.config/systemd/user/
chmod 755 ~/.local/share/mixxx-integration/dashboard/* \
    ~/.local/share/mixxx-integration/bin/*
systemctl --user daemon-reload
```

The dashboard executable bits matter. `dashboard-render-summary.py` is invoked through `python3`, but keeping it executable is harmless.

## Environment

Direct environment variables take precedence over `~/.config/mixxx-integration/config.sh`. Useful variables are:

- `MIXXX_INTEGRATION_STATE_DIR` - supervisor state root; defaults to `MIXXX_INTEGRATION_EXTERNAL_STATE_ROOT` or `~/.local/state/mixxx-integration`
- `MIXXX_INTEGRATION_STATUS_FILE` - pipeline status file; defaults to `/tmp/mixxx-integration-status`
- `MIXXX_INTEGRATION_TEST_LOG_DIR` - test-log directory; defaults to `/tmp/mixxx-test-logs`
- `MIXXX_INTEGRATION_CACHE_DIR` - sentinel/push state; defaults to `~/.cache/mixxx-integration`
- `MIXXX_INTEGRATION_INTEGRATION_DIR` - integration worktree; defaults to `~/src/mixxx-dev/integration`
- `MIXXX_INTEGRATION_TMUX_SESSION` - tmux session name; defaults to `mixxx-integration`
- `MIXXX_INTEGRATION_CI_REPO` - repository queried by CI watchers; defaults to `mxmilkiib/mixxx`

The systemd units read `%h/.config/mixxx-integration/config.sh` with `EnvironmentFile=-`, so the file is optional. `config.example.sh` in this directory is a commented skeleton documenting every supported variable; copy it into place and uncomment only what the host overrides.

## Service examples

```bash
systemctl --user enable --now mixxx-integration-dashboard.service
systemctl --user start mixxx-integration-job@full-pipeline.service
systemctl --user start mixxx-integration-validation@example-repair.service
systemctl --user start mixxx-integration-ci-watch@12345678901.service
```

`mixxx-integration-validation@.service` runs under a blocking sleep inhibitor and is appropriate for exact validation or repair pipelines. `mixxx-integration-job@.service` is the lower-risk generic supervisor for restartable jobs. In both cases the instance name is a job directory below the configured state root and must contain an executable `supervise.sh`.

`mixxx-integration-push-changed.path` uses the default state location because systemd `PathExists=` cannot expand arbitrary environment variables. A host using a different state root should copy that unit and adjust the one path line.

These units supervise user-provided scripts. They do not encode or bypass the universal process gates: exact validation, explicit authorization, privacy checks, and promotion rules remain in the core integration scripts.

> AI-generated scaffolding documentation ends here.
