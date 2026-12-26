#!/bin/bash
# Pre-push hook logic for mxmilkiib/mixxx.
# The actual .git/hooks/pre-push delegates to this versioned script.
# Gist: https://gist.github.com/mxmilkiib/5fb35c401736efed47ad7d78268c80b6

set -euo pipefail

remote="$1"
url="$2"
SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
INTEGRATION_DOC="$SCRIPT_DIR/INTEGRATION.md"
REPO_ROOT="$(git rev-parse --show-toplevel)"
BUILD_DIR="$REPO_ROOT/build"
CACHE_DIR="${HOME}/.cache/mixxx-integration"
HOOK_TIMEOUT=3600
PRIVATE_COMMIT_EMAIL="git@milkmiruku.com"
BUILD_JOBS=$(( $(nproc) - 2 )); [[ $BUILD_JOBS -lt 1 ]] && BUILD_JOBS=1

manifest_query() {
    python3 - "$INTEGRATION_DOC" "$@" <<'PY'
import hashlib
import json
import pathlib
import re
import sys

text = pathlib.Path(sys.argv[1]).read_text()
match = re.search(
    r"<!-- MIXXX_INTEGRATION_MANIFEST_START -->\s*```json\s*(.*?)\s*```\s*<!-- MIXXX_INTEGRATION_MANIFEST_END -->",
    text,
    re.DOTALL,
)
if not match:
    raise SystemExit("integration manifest not found")
data = json.loads(match.group(1))
if sys.argv[2] == "test-filter":
    print(":".join(data["test_exclusions"]))
elif sys.argv[2] == "order-sensitive-tests":
    print("\n".join(data.get("order_sensitive_tests", [])))
elif sys.argv[2] == "manifest-hash":
    canonical = json.dumps(data, sort_keys=True, separators=(",", ":")).encode()
    print(hashlib.sha256(canonical).hexdigest())
elif sys.argv[2] == "infrastructure-files":
    print("\n".join(data["infrastructure_files"]))
elif sys.argv[2] == "branch-base":
    defaults = data["branch_defaults"]
    ref = sys.argv[3]
    for branch in data["branches"]:
        if branch["ref"] == ref:
            print(branch.get("base", defaults["base"]))
            break
    else:
        raise SystemExit(f"branch absent from manifest: {ref}")
else:
    raise SystemExit("unknown manifest query")
PY
}

KNOWN_FAILING="$(manifest_query test-filter)" || exit 1
mapfile -t ORDER_SENSITIVE_TESTS < <(manifest_query order-sensitive-tests)
mapfile -t PROTECTED_FILES < <(manifest_query infrastructure-files)
[[ ${#PROTECTED_FILES[@]} -gt 0 ]] || { echo "ERROR: Manifest has no infrastructure files."; exit 1; }
[[ ! -t 0 ]] || { echo "ERROR: Pre-push ref updates are required on stdin."; exit 1; }
mapfile -t UPDATES
[[ ${#UPDATES[@]} -gt 0 ]] || { echo "ERROR: Git supplied no pre-push ref updates."; exit 1; }

clang_format_required_version() {
    python3 - "$REPO_ROOT/.pre-commit-config.yaml" <<'PY'
import pathlib
import re
import sys

text = pathlib.Path(sys.argv[1]).read_text()
match = re.search(r"clang-format==([0-9][^\s'\"]*)", text)
if not match:
    raise SystemExit("clang-format version pin not found in .pre-commit-config.yaml")
print(match.group(1))
PY
}

clang_format_version_matches() {
    local version_output="$1" required_version="$2"
    [[ "$version_output" =~ clang-format\ version\ ([0-9]+\.[0-9]+\.[0-9]+) ]] && \
        [[ "${BASH_REMATCH[1]}" == "$required_version" ]]
}

find_pinned_clang_format() {
    local required_version="$1" candidate version_output
    if [[ -n "${MIXXX_CLANG_FORMAT:-}" ]]; then
        candidate="$MIXXX_CLANG_FORMAT"
        if [[ -x "$candidate" ]]; then
            version_output=$("$candidate" --version 2>/dev/null || true)
            if clang_format_version_matches "$version_output" "$required_version"; then
                printf '%s\n' "$candidate"
                return 0
            fi
        fi
        echo "ERROR: MIXXX_CLANG_FORMAT is not executable clang-format $required_version: $candidate" >&2
        return 1
    fi
    for candidate in "$HOME"/.cache/pre-commit/*/py_env-python*/bin/clang-format; do
        [[ -x "$candidate" ]] || continue
        version_output=$("$candidate" --version 2>/dev/null || true)
        if clang_format_version_matches "$version_output" "$required_version"; then
            printf '%s\n' "$candidate"
            return 0
        fi
    done
    echo "ERROR: clang-format $required_version was not found in the pre-commit environments." >&2
    echo "ERROR: Run pre-commit once for this checkout, or set MIXXX_CLANG_FORMAT." >&2
    return 1
}

is_dirty_tree() {
    ! env GIT_PAGER=cat git -C "$1" diff --quiet 2>/dev/null || \
    ! env GIT_PAGER=cat git -C "$1" diff --cached --quiet 2>/dev/null
}

build_signature() {
    local dir="$1" bin="$1/build/mixxx-test" cache="$1/build/CMakeCache.txt"
    [[ -f "$bin" && -f "$cache" ]] || return 1
    local head bin_mtime cache_hash linked_library_hash manifest_hash_value
    head=$(env GIT_PAGER=cat git -C "$dir" rev-parse HEAD)
    bin_mtime=$(stat -c %Y "$bin")
    cache_hash=$(sha256sum "$cache" | cut -d' ' -f1)
    linked_library_hash=$(ldd "$bin" | \
        awk '$2 == "=>" && $3 ~ /^\// {print $3} $1 ~ /^\// {print $1}' | \
        sort -u | while IFS= read -r library; do stat -c '%n:%Y:%s' "$library"; done | \
        sha256sum | cut -d' ' -f1)
    manifest_hash_value=$(manifest_query manifest-hash)
    printf '%s %s %s %s %s' "$head" "$bin_mtime" "$cache_hash" \
        "$linked_library_hash" "$manifest_hash_value"
}

is_test_binary_stale() {
    local bin="$1/build/mixxx-test"
    [[ -f "$bin" ]] && ldd "$bin" 2>/dev/null | grep -q "not found"
}

test_sentinel_valid() {
    local dir="$1" name sentinel signature
    name=$(basename "$dir")
    sentinel="$CACHE_DIR/${name}.tested"
    [[ -f "$sentinel" ]] || return 1
    is_dirty_tree "$dir" && return 1
    is_test_binary_stale "$dir" && return 1
    signature=$(build_signature "$dir") || return 1
    [[ "$(<"$sentinel")" == "$signature pass" ]]
}

negative_test_filter() {
    local exclusions="$KNOWN_FAILING" test_name
    for test_name in "${ORDER_SENSITIVE_TESTS[@]}"; do
        [[ -n "$exclusions" ]] && exclusions+=":"
        exclusions+="$test_name"
    done
    printf '%s\n' "-$exclusions"
}

ensure_relocated_build_source_link() {
    [[ -L "$BUILD_DIR" ]] || return 0
    local target parent compat compat_target desired_src
    target=$(readlink -f "$BUILD_DIR" 2>/dev/null || true)
    if [[ -z "$target" ]]; then
        echo "ERROR: Could not resolve relocated build symlink $BUILD_DIR."
        return 1
    fi
    parent=$(dirname "$target")
    compat="$parent/src"
    desired_src="$REPO_ROOT/src"
    if [[ -L "$compat" ]]; then
        compat_target=$(readlink -f "$compat" 2>/dev/null || true)
        if [[ "$compat_target" != "$desired_src" ]]; then
            echo "ERROR: Relocated build source link points to ${compat_target:-nowhere}, expected $desired_src."
            return 1
        fi
    elif [[ -e "$compat" ]]; then
        echo "ERROR: Relocated build source path is not a symlink: $compat."
        return 1
    else
        ln -s "$desired_src" "$compat" || {
            echo "ERROR: Could not create relocated build source link $compat."
            return 1
        }
    fi
}

has_non_delete=false
declare local_branch declared_base format_base infra_base
declare -a format_bases=() format_heads=()
for update in "${UPDATES[@]}"; do
    read -r local_ref local_oid remote_ref remote_oid <<< "$update"
    [[ "$local_oid" == "0000000000000000000000000000000000000000" ]] && continue
    has_non_delete=true
    local_branch="${local_ref#refs/heads/}"
    if ! declared_base=$(manifest_query branch-base "$local_branch" 2>/dev/null); then
        declared_base=upstream/main
    fi
    if [[ "$remote_oid" == "0000000000000000000000000000000000000000" ]]; then
        format_base=$(git merge-base "$local_oid" "$declared_base")
    else
        if ! env GIT_PAGER=cat git cat-file -e "$remote_oid^{commit}" 2>/dev/null; then
            env GIT_PAGER=cat git fetch --no-tags "$remote" "$remote_ref"
        fi
        # For force-pushes where remote_oid is not an ancestor of local_oid
        # (e.g. PR head repoint), use the declared base so only local commits
        # are format-checked, not upstream commits in the old→new range.
        if env GIT_PAGER=cat git merge-base --is-ancestor "$remote_oid" "$local_oid" 2>/dev/null; then
            format_base="$remote_oid"
        else
            format_base=$(git merge-base "$local_oid" "$declared_base")
        fi
    fi
    case "$remote_ref" in
        refs/heads/integration|refs/heads/integrating|refs/heads/integrated)
            # Promotion branches carry merge commits from multiple feature
            # branches; each branch was already format-checked individually.
            # git clang-format cannot traverse merge-commit ranges, and the
            # infrastructure file check is also skipped for these refs.
            continue
            ;;
    esac
    format_bases+=("$format_base")
    format_heads+=("$local_oid")
    # Infrastructure file check: only check local commits above the declared
    # base, not upstream commits in the old→new range. Upstream commits that
    # touch develop.yml etc. are fine — they are not our integration changes.
    infra_base=$(git merge-base "$local_oid" "$declared_base")
    for file in "${PROTECTED_FILES[@]}"; do
        if env GIT_PAGER=cat git log --diff-filter=ACDMR --name-only --pretty=format: \
                "${infra_base}..${local_oid}" -- "$file" | grep -q .; then
            echo "ERROR: $file is integration-only and cannot be pushed to $remote_ref ($url)."
            exit 1
        fi
    done
    if env GIT_PAGER=cat git log --format='%ae%n%ce' \
            "${infra_base}..${local_oid}" 2>/dev/null | grep -Fxq "$PRIVATE_COMMIT_EMAIL"; then
        echo "ERROR: commits in ${infra_base}..${local_oid} use the private commit email $PRIVATE_COMMIT_EMAIL; rewrite to the GitHub noreply identity before pushing."
        exit 1
    fi
done

$has_non_delete || exit 0

echo "Running clang-format style checks for every pushed range..."
if ! command -v git-clang-format >/dev/null 2>&1; then
    echo "ERROR: git-clang-format is required before pushing."
    exit 1
fi
required_clang_format_version=$(clang_format_required_version) || exit 1
clang_format_bin=$(find_pinned_clang_format "$required_clang_format_version") || exit 1
echo "Using clang-format $required_clang_format_version: $clang_format_bin"
for index in "${!format_heads[@]}"; do
    set +e
    style_diff=$(env GIT_PAGER=cat git clang-format --binary "$clang_format_bin" \
            --diff "${format_bases[$index]}" "${format_heads[$index]}" -- "*.cpp" "*.h" 2>/dev/null)
    style_rc=$?
    set -e
    if [[ $style_rc -eq 1 ]]; then
        echo "Style check failed for ${format_bases[$index]}..${format_heads[$index]}."
        printf '%s\n' "$style_diff" | head -30
        exit 1
    fi
    if [[ $style_rc -ne 0 ]]; then
        echo "ERROR: git clang-format could not inspect ${format_bases[$index]}..${format_heads[$index]} (exit $style_rc)."
        exit 1
    fi
done

if test_sentinel_valid "$REPO_ROOT"; then
    echo "Skipping redundant rebuild/test: exact integration test sentinel already covers this commit."
    exit 0
fi

echo "No valid exact test sentinel; falling back to rebuild/test validation."
if [[ ! -f "$BUILD_DIR/CMakeCache.txt" ]]; then
    echo "ERROR: Build directory is not configured at $BUILD_DIR."
    exit 1
fi
if ! grep -q '^CMAKE_BUILD_TYPE:STRING=RelWithDebInfo$' "$BUILD_DIR/CMakeCache.txt"; then
    echo "ERROR: $BUILD_DIR must use CMAKE_BUILD_TYPE=RelWithDebInfo."
    exit 1
fi
if ! ensure_relocated_build_source_link; then
    exit 1
fi
if ! CCACHE_BASEDIR="$REPO_ROOT" nice -n 15 cmake --build "$BUILD_DIR" \
        --target mixxx-test -- -j"$BUILD_JOBS"; then
    echo "ERROR: mixxx-test failed to build."
    exit 1
fi
if [[ ! -f "$BUILD_DIR/mixxx-test" ]] || \
   ldd "$BUILD_DIR/mixxx-test" 2>/dev/null | grep -q "not found"; then
    echo "ERROR: mixxx-test is missing or has unresolved shared libraries."
    exit 1
fi
if ! env GIT_PAGER=cat git -C "$REPO_ROOT" diff --quiet || \
   ! env GIT_PAGER=cat git -C "$REPO_ROOT" diff --cached --quiet; then
    echo "ERROR: Tracked working-tree changes make the test result ambiguous."
    exit 1
fi

echo "Running Mixxx tests before push..."
rc=0
test_timeout="$HOOK_TIMEOUT"
for isolated_test in "${ORDER_SENSITIVE_TESTS[@]}"; do
    test_timeout=120
    echo "Running order-sensitive test separately: $isolated_test"
    set +e
    list_output=$(cd "$BUILD_DIR" && ./mixxx-test \
        --gtest_list_tests --gtest_filter="$isolated_test" 2>&1)
    list_rc=$?
    set -e
    if [[ $list_rc -ne 0 ]] || ! grep -q '^  ' <<< "$list_output"; then
        echo "ERROR: Order-sensitive test is absent or listing failed: $isolated_test"
        printf '%s\n' "$list_output"
        exit 1
    fi
    set +e
    (cd "$BUILD_DIR" && timeout 120 ./mixxx-test \
        --gtest_filter="$isolated_test")
    rc=$?
    set -e
    [[ $rc -eq 0 ]] || break
done
if [[ $rc -eq 0 ]]; then
    main_filter=$(negative_test_filter)
    test_timeout="$HOOK_TIMEOUT"
    set +e
    (cd "$BUILD_DIR" && timeout "$HOOK_TIMEOUT" ./mixxx-test \
        --gtest_filter="$main_filter")
    rc=$?
    set -e
fi
if [[ $rc -eq 0 ]]; then
    echo "All tests passed."
    exit 0
fi
if [[ $rc -eq 124 ]]; then
    echo "ERROR: Tests timed out after ${test_timeout}s."
else
    echo "ERROR: Tests failed with exit code $rc."
fi
exit 1
