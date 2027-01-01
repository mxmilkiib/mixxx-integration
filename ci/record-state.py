#!/usr/bin/env python3
"""Record build automation state on the automation-state branch."""

import argparse
import base64
import datetime
import json
import subprocess


STATE_BRANCH = "automation-state"
STATE_PATH = "state/build-automation.json"


def gh_api(endpoint, method="GET", payload=None, allow_missing=False):
    command = ["gh", "api", endpoint]
    input_text = None
    if method != "GET":
        command.extend(["--method", method])
    if payload is not None:
        command.extend(["--input", "-"])
        input_text = json.dumps(payload)
    result = subprocess.run(
        command,
        input=input_text,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )
    if result.returncode != 0:
        if allow_missing and "404" in result.stderr:
            return None
        raise SystemExit(result.stderr.strip() or f"gh api failed for {endpoint}")
    return json.loads(result.stdout) if result.stdout.strip() else {}


def ensure_state_branch(repository):
    if gh_api(f"repos/{repository}/git/refs/heads/{STATE_BRANCH}", allow_missing=True):
        return
    repository_data = gh_api(f"repos/{repository}")
    default_ref = gh_api(f"repos/{repository}/git/refs/heads/{repository_data['default_branch']}")
    gh_api(
        f"repos/{repository}/git/refs",
        method="POST",
        payload={"ref": f"refs/heads/{STATE_BRANCH}", "sha": default_ref["object"]["sha"]},
    )


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--repository", required=True)
    parser.add_argument("--input-key", required=True)
    parser.add_argument("--status", choices=("success", "failure"), required=True)
    parser.add_argument("--run-id", required=True)
    parser.add_argument("--run-url", required=True)
    args = parser.parse_args()

    ensure_state_branch(args.repository)
    now = datetime.datetime.now(datetime.timezone.utc)
    state = {
        "input_key": args.input_key,
        "status": args.status,
        "run_id": int(args.run_id),
        "run_url": args.run_url,
        "updated_at": now.isoformat().replace("+00:00", "Z"),
    }

    content_endpoint = f"repos/{args.repository}/contents/{STATE_PATH}"
    existing = gh_api(f"{content_endpoint}?ref={STATE_BRANCH}", allow_missing=True)
    encoded = base64.b64encode((json.dumps(state, indent=2) + "\n").encode()).decode()
    payload = {
        "message": f"Record {args.status} for build automation",
        "content": encoded,
        "branch": STATE_BRANCH,
    }
    if existing and "sha" in existing:
        payload["sha"] = existing["sha"]
    gh_api(content_endpoint, method="PUT", payload=payload)
    print(f"Recorded {args.status} automation state for {args.input_key}")


if __name__ == "__main__":
    main()
