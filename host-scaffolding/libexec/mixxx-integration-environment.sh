#!/usr/bin/env bash
# shellcheck shell=bash
# AI-generated host-scaffolding support begins.

mixxx_integration_load_environment() {
    local config_var
    local -a config_vars=(
        MIXXX_INTEGRATION_STATE_DIR
        MIXXX_INTEGRATION_STATUS_FILE
        MIXXX_INTEGRATION_TEST_LOG_DIR
        MIXXX_INTEGRATION_CACHE_DIR
        MIXXX_INTEGRATION_INTEGRATION_DIR
        MIXXX_INTEGRATION_TMUX_SESSION
        MIXXX_INTEGRATION_CI_REPO
        MIXXX_INTEGRATION_EXTERNAL_MOUNT
        MIXXX_INTEGRATION_EXTERNAL_UUID
        MIXXX_INTEGRATION_EXTERNAL_FSTYPE
        MIXXX_INTEGRATION_EXTERNAL_STATE_ROOT
        MIXXX_INTEGRATION_EXTERNAL_BUILD_ROOT
    )
    local -A env_overrides=()

    for config_var in "${config_vars[@]}"; do
        if [[ -v "$config_var" ]]; then
            env_overrides["$config_var"]="${!config_var}"
        fi
    done

    local integration_config="${MIXXX_INTEGRATION_CONFIG:-$HOME/.config/mixxx-integration/config.sh}"
    if [[ -f "$integration_config" ]]; then
        # shellcheck disable=SC1090
        source "$integration_config"
    fi

    for config_var in "${config_vars[@]}"; do
        if [[ ${env_overrides[$config_var]+set} == set ]]; then
            printf -v "$config_var" '%s' "${env_overrides[$config_var]}"
        fi
    done

    if [[ -z "${MIXXX_INTEGRATION_STATE_DIR:-}" ]]; then
        if [[ -n "${MIXXX_INTEGRATION_EXTERNAL_STATE_ROOT:-}" ]]; then
            MIXXX_INTEGRATION_STATE_DIR="$MIXXX_INTEGRATION_EXTERNAL_STATE_ROOT"
        else
            MIXXX_INTEGRATION_STATE_DIR="${XDG_STATE_HOME:-$HOME/.local/state}/mixxx-integration"
        fi
    fi
    : "${MIXXX_INTEGRATION_STATUS_FILE:=/tmp/mixxx-integration-status}"
    : "${MIXXX_INTEGRATION_TEST_LOG_DIR:=/tmp/mixxx-test-logs}"
    : "${MIXXX_INTEGRATION_CACHE_DIR:=$HOME/.cache/mixxx-integration}"
    : "${MIXXX_INTEGRATION_INTEGRATION_DIR:=$HOME/src/mixxx-dev/integration}"
    : "${MIXXX_INTEGRATION_TMUX_SESSION:=mixxx-integration}"
    : "${MIXXX_INTEGRATION_CI_REPO:=mxmilkiib/mixxx}"

    export MIXXX_INTEGRATION_STATE_DIR
    export MIXXX_INTEGRATION_STATUS_FILE
    export MIXXX_INTEGRATION_TEST_LOG_DIR
    export MIXXX_INTEGRATION_CACHE_DIR
    export MIXXX_INTEGRATION_INTEGRATION_DIR
    export MIXXX_INTEGRATION_TMUX_SESSION
    export MIXXX_INTEGRATION_CI_REPO
}

mixxx_integration_load_environment

# AI-generated host-scaffolding support ends.
