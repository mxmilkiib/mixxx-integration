# Machine-local execution profile for the Mixxx integration pipeline.
#
# Copy this file to ~/.config/mixxx-integration/config.sh and adjust the
# values for the host. Every variable is optional; uncomment only what the
# host actually needs to override. Direct environment variables take
# precedence over this file. This file is machine-local state: it must not
# be committed to the integration branch or published as universal process.
#
# The file conveys three kinds of information:
#   1. where volatile integration state lives (cache, logs, status)
#   2. whether an external-storage layout exists and how strictly to verify it
#   3. how the throttled publication driver behaves on this host

# - State locations ----------------------------------------------------------

# Exact build/test sentinel directory. Deleting a sentinel forces that tree
# to rebuild or retest; the pipeline never requires editing scripts.
# Default: ~/.cache/mixxx-integration
#MIXXX_INTEGRATION_CACHE_DIR="$HOME/.cache/mixxx-integration"

# Per-tree gtest output logs.
# Default: /tmp/mixxx-test-logs
#MIXXX_INTEGRATION_TEST_LOG_DIR="/tmp/mixxx-test-logs"

# Append-only pipeline progress log for tail -f and dashboard panes.
# Default: /tmp/mixxx-integration-status
#MIXXX_INTEGRATION_STATUS_FILE="/tmp/mixxx-integration-status"

# - External storage layout (optional) ---------------------------------------
#
# When EXTERNAL_MOUNT is set, the pipeline verifies the mount before running
# and relocates build directories under EXTERNAL_BUILD_ROOT, with cache, log,
# and status state symlinked to EXTERNAL_STATE_ROOT. When it is unset, every
# tree simply uses its local build directory and the default state paths.
#
# UUID and FSTYPE are strictness guards: when set, a mismatch aborts the
# pipeline rather than silently building onto the wrong filesystem (for
# example the internal disk because the external drive is not mounted).

# Mount point of the external build filesystem.
#MIXXX_INTEGRATION_EXTERNAL_MOUNT="/run/media/user/MIXXXBUILD"

# Expected filesystem UUID at that mount point (findmnt -n -o UUID).
#MIXXX_INTEGRATION_EXTERNAL_UUID=""

# Expected filesystem type at that mount point, for example btrfs or ext4.
#MIXXX_INTEGRATION_EXTERNAL_FSTYPE=""

# Persistent pipeline state root on the external filesystem.
# Default when a mount is set: <mount>/active/state
#MIXXX_INTEGRATION_EXTERNAL_STATE_ROOT=""

# Build directory root on the external filesystem.
# Default when a mount is set: <mount>/active/mixxx-dev
#MIXXX_INTEGRATION_EXTERNAL_BUILD_ROOT=""

# - Throttled publication driver ----------------------------------------------

# State directory for authorization batches, scan assessments, push events,
# and deferrals. Deleting authorized-batch.tsv blocks the batch; the driver
# never pushes a commit that was not exactly authorized.
# Default: <cache-dir>/push-changed
#MIXXX_INTEGRATION_PUSH_STATE_DIR=""

# Minimum seconds between the start of one branch push and the next.
# Default: 1200
#MIXXX_INTEGRATION_PUSH_INTERVAL_SECONDS="1200"
