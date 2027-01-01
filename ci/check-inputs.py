#!/usr/bin/env python3
"""Decide whether the exact pinned inputs already have a successful build."""

import argparse
import base64
import hashlib
import json
import os
import pathlib
import subprocess
import sys


STATE_BRANCH = "automation-state"
STATE_PATH = "state/build-automation.json"


def input_key(manifest):
    # The key is the manifest alone. The assembled tree is verified bit-for-bit
    # against the manifest during assembly, so the process cannot change the
    # output without failing assembly; only the pins determine the package
    # inputs. Rebuilds after process-only changes are forced manually through
    # workflow_dispatch.
    encoded = json.dumps(manifest, sort_keys=True, separators=(",", ":")).encode()
    return hashlib.sha256(encoded).hexdigest()


def gh_api(endpoint):
    result = subprocess.run(
        ["gh", "api", endpoint],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )
    if result.returncode != 0:
        if "404" in result.stderr:
            return None
        raise SystemExit(result.stderr.strip() or f"gh api failed for {endpoint}")
    return json.loads(result.stdout)


def read_state(repository):
    data = gh_api(f"repos/{repository}/contents/{STATE_PATH}?ref={STATE_BRANCH}")
    if not data:
        return None
    try:
        return json.loads(base64.b64decode(data["content"]).decode())
    except (KeyError, ValueError) as error:
        print(f"Ignoring unreadable automation state: {error}", file=sys.stderr)
        return None


def write_output(name, value):
    value = str(value).lower() if isinstance(value, bool) else str(value)
    output_path = os.environ.get("GITHUB_OUTPUT")
    if output_path:
        with open(output_path, "a", encoding="utf-8") as output:
            output.write(f"{name}={value}\n")
    print(f"{name}={value}")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--repository", required=True)
    parser.add_argument("--event-name", required=True)
    args = parser.parse_args()

    manifest_path = pathlib.Path("manifest.json")
    if not manifest_path.is_file() or not pathlib.Path("integrate.py").is_file():
        write_output("input_key", "")
        write_output("should_build", True)
        write_output("reason", "fork mode has no pinned manifest gate")
        return

    key = input_key(json.loads(manifest_path.read_text()))
    state = read_state(args.repository)

    should_build = True
    if args.event_name == "workflow_dispatch":
        reason = "manual dispatch"
    elif state is None:
        reason = "no previous automation state"
    elif state.get("input_key") != key:
        reason = "inputs changed"
    elif state.get("status") == "success":
        should_build = False
        reason = "exact inputs already built successfully"
    else:
        reason = "retrying after the previous failure"

    write_output("input_key", key)
    write_output("should_build", should_build)
    write_output("reason", reason)


if __name__ == "__main__":
    main()
