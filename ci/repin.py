#!/usr/bin/env python3
"""Re-pin a fleet branch in manifest.json and recompute the expected tree.

Re-pinning is the routine maintenance operation of the pinned fleet:
a branch tip moved deliberately (new commits, an accepted rebase), so the
manifest pin follows it. Assembly is merge-based, so re-pinning one branch
does not disturb pins that precede it - but any resolution whose context
it invalidates is reported, because resolutions are exact-context.

Usage:
    python3 ci/repin.py <ref> [<sha>] [--local /path/to/mixxx]

With no <sha>, the current local branch tip is used. The manifest is only
written when the full assembly verifies; a conflict or an invalidated
resolution stops the write and names the branch that needs re-curation
(see ci/capture-resolution.py).
"""

import argparse
import json
from pathlib import Path
import subprocess
import sys

sys.dont_write_bytecode = True


def git(gitdir, *args, check=True):
    result = subprocess.run(
        ["git", "--git-dir", str(gitdir), *args],
        capture_output=True, text=True,
    )
    if check and result.returncode != 0:
        raise SystemExit(f"git {args[0]}: {result.stderr.strip()[:300]}")
    return result


def tree_of(gitdir, obj):
    return git(gitdir, "rev-parse", obj + "^{tree}").stdout.strip()


def compute_tree(manifest, gitdir):
    """Replicate the assembler computation. Returns the final tree, or
    raises SystemExit naming the position where assembly stops."""
    base = manifest["base_sha"]
    tree = tree_of(gitdir, base)
    parents = [base]
    for item in manifest["branches"]:
        sha = item["sha"]
        if "resolution" in item:
            inputs = git(gitdir, "show", "-s", "--format=%P", item["resolution"]).stdout.split()
            if len(inputs) != 2 or inputs[1] != sha or tree_of(gitdir, inputs[0]) != tree:
                raise SystemExit(
                    f"resolution for {item['ref']} no longer matches its exact"
                    f" context after re-pinning - re-curate it (ci/capture-resolution.py)"
                )
            tree = tree_of(gitdir, item["resolution"])
        else:
            ancestor = git(gitdir, "merge-base", sha, *parents).stdout.strip()
            probe = git(gitdir, "merge-tree", "--merge-base=" + ancestor, tree, sha, check=False)
            if probe.returncode != 0:
                raise SystemExit(
                    f"conflict merging {item['ref']} after re-pinning - curate a"
                    f" resolution (ci/capture-resolution.py)"
                )
            tree = probe.stdout.splitlines()[0].strip()
        parents.append(sha)
    return tree


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("ref", help="Fleet branch ref to re-pin")
    parser.add_argument("sha", nargs="?", help="New pin (default: local branch tip)")
    parser.add_argument("--manifest", type=Path, default=Path(__file__).parent.parent / "manifest.json")
    parser.add_argument("--local", type=Path, default=Path("/home/milkii/src/mixxx"),
                        help="Mixxx clone or worktree holding the objects")
    args = parser.parse_args()

    gitdir = Path(subprocess.run(
        ["git", "-C", str(args.local), "rev-parse", "--git-dir"],
        capture_output=True, text=True, check=True,
    ).stdout.strip())
    if not gitdir.is_absolute():
        gitdir = args.local / gitdir

    manifest = json.loads(args.manifest.read_text())
    target = next((b for b in manifest["branches"] if b["ref"] == args.ref), None)
    if target is None:
        raise SystemExit(f"not a fleet branch: {args.ref}")

    sha = args.sha or git(gitdir, "rev-parse", args.ref).stdout.strip()
    git(gitdir, "cat-file", "-e", sha + "^{commit}")
    old = target["sha"]
    if sha == old:
        raise SystemExit(f"pin unchanged: {sha}")
    target["sha"] = sha
    if "resolution" in target:
        inputs = git(gitdir, "show", "-s", "--format=%P", target["resolution"]).stdout.split()
        if len(inputs) == 2 and inputs[1] != sha:
            raise SystemExit(
                f"{args.ref} has a pinned resolution bound to the old tip - curate a"
                f" resolution for the new tip first, then re-pin with the resolution in place"
            )

    tree = compute_tree(manifest, gitdir)
    manifest["tree"] = tree
    args.manifest.write_text(json.dumps(manifest, indent=2) + "\n")
    print(f"{args.ref}: {old[:12]} -> {sha[:12]}")
    print(f"tree: {tree}")


if __name__ == "__main__":
    main()
