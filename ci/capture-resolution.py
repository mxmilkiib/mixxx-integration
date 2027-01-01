#!/usr/bin/env python3
"""Capture the full context of the first merge conflict in the fleet.

Replicates the assembly computation from integrate.py until a branch fails
to merge, then writes a handoff package: machine-readable context, the
relevant diffs, and an agent-ready prompt describing the exact resolution
artifact to produce (a resolution merge commit) and how to validate it.

Exit 0 when the fleet assembles cleanly (nothing to capture), 1 when a
conflict was captured, 2 on usage or infrastructure errors.
"""

import argparse
import json
import pathlib
import shutil
import subprocess
import sys
import tempfile


def run(repo, *args, check=True):
    result = subprocess.run(
        ["git", "-C", str(repo), *args],
        capture_output=True, text=True,
    )
    if check and result.returncode != 0:
        raise RuntimeError(f"git {' '.join(args)}: {result.stderr.strip()[:300]}")
    return result


def conflicted_files(merge_tree_output):
    files = []
    for line in merge_tree_output.splitlines():
        if line.startswith("CONFLICT") and " in " in line:
            files.append(line.rsplit(" in ", 1)[1].strip())
    return sorted(set(files))


def capture(repo, manifest, branch, index, tree, ancestor, probe, output):
    sha = branch["sha"]
    ref = branch["ref"]
    files = conflicted_files(probe.stdout)
    output.mkdir(parents=True, exist_ok=True)
    (output / "merge-tree-output.txt").write_text(probe.stdout)

    for path in files:
        safe = path.replace("/", "_")
        integration_side = run(repo, "diff", ancestor, tree, "--", path).stdout
        branch_side = run(repo, "diff", ancestor, sha, "--", path).stdout
        (output / f"integration-changes-{safe}.diff").write_text(integration_side)
        (output / f"branch-changes-{safe}.diff").write_text(branch_side)

    context = {
        "ref": ref,
        "sha": sha,
        "position": index,
        "total_branches": len(manifest["branches"]),
        "base_sha": manifest["base_sha"],
        "accumulated_tree": tree,
        "merge_base": ancestor,
        "conflicted_files": files,
        "merged_before": [item["ref"] for item in manifest["branches"][:index]],
    }
    (output / "context.json").write_text(json.dumps(context, indent=2) + "\n")

    prompt = f"""# Resolution handoff: {ref}

The integration fleet of mxmilkiib/mixxx fails to merge branch `{ref}`
at `{sha}` (position {index + 1} of {len(manifest['branches'])} in the merge order).

## Task

Produce a **resolution merge commit** and report its full commit SHA.

The commit MUST satisfy exactly, no exceptions:

1. It has exactly two parents, in this order:
   - first parent: a commit whose tree is exactly `{tree}`
     (the accumulated integration tree - create one with
     `git commit-tree {tree} -m "accumulated integration tree"` if none exists)
   - second parent: `{sha}` (the branch head)
2. Its own tree is the correct semantic resolution of the conflict -
   the branch's intent preserved, adapted to the integration-side changes.

## Conflict facts

- Merge base of the two sides: `{ancestor}`
- Conflicted files: {', '.join(files) or 'see merge-tree-output.txt'}

## Available evidence in this package

- `merge-tree-output.txt` - raw `git merge-tree` output with conflict details
- `context.json` - machine-readable form of the facts above
- `integration-changes-*.diff` - what the integrated fleet changed in each
  conflicted file since the merge base
- `branch-changes-*.diff` - what the branch changed in each conflicted file
  since the merge base

## Suggested procedure

```sh
BASE_COMMIT=$(git commit-tree {tree} -m "accumulated integration tree")
git checkout --detach $BASE_COMMIT   # in a scratch clone of mxmilkiib/mixxx
git merge --no-commit {sha}          # produces the conflicts
# resolve each conflicted file, then:
git add -A
RESOLVED_TREE=$(git write-tree)
git commit-tree $RESOLVED_TREE -p $BASE_COMMIT -p {sha} \\
    -m "Resolve {ref} into the integration fleet"
```

## Validation (mandatory before reporting success)

Add the resulting commit SHA as the `resolution` field of the `{ref}` entry
in `manifest.json` of the mixxx-integration-milkii repository, then run:

```sh
python3 integrate.py --check
python3 integrate.py --output /tmp/resolution-test --local <local-mixxx-clone>
```

Both must succeed. The assembler verifies the parent structure and tree
bit-for-bit; a resolution that does not match both inputs is rejected.

## Publication note

The resolution commit must eventually be pushed to `mxmilkiib/mixxx` (any
branch, typically `draft/<date>-milkii-<name>-resolution`) for CI to fetch it.
The agent should report the SHA; pushing remains a human action.
"""
    (output / "HANDOFF.md").write_text(prompt)
    return context


def replicate_assembly(repo, manifest):
    base = manifest["base_sha"]
    tree = run(repo, "rev-parse", base + "^{tree}").stdout.strip()
    parents = [base]
    for index, item in enumerate(manifest["branches"]):
        sha = item["sha"]
        if "resolution" in item:
            inputs = run(repo, "show", "-s", "--format=%P", item["resolution"]).stdout.split()
            first_tree = run(repo, "rev-parse", inputs[0] + "^{tree}").stdout.strip()
            if len(inputs) != 2 or inputs[1] != sha or first_tree != tree:
                print(f"Resolution of {item['ref']} no longer matches its inputs - re-curate it")
                return item, index, tree, None, None
            tree = run(repo, "rev-parse", item["resolution"] + "^{tree}").stdout.strip()
        else:
            ancestor = run(repo, "merge-base", sha, *parents).stdout.strip()
            probe = run(repo, "merge-tree", f"--merge-base={ancestor}", tree, sha, check=False)
            if probe.returncode != 0:
                return item, index, tree, ancestor, probe
            tree = probe.stdout.splitlines()[0].strip()
        parents.append(sha)
    return None, None, tree, None, None


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", type=pathlib.Path,
                        default=pathlib.Path(__file__).resolve().parent.parent / "manifest.json")
    parser.add_argument("--local", type=pathlib.Path, required=True,
                        help="Existing mxmilkiib/mixxx clone to borrow objects from")
    parser.add_argument("--output", type=pathlib.Path, required=True)
    args = parser.parse_args()

    manifest = json.loads(args.manifest.read_text())
    scratch = pathlib.Path(tempfile.mkdtemp(prefix="capture-resolution-"))
    try:
        subprocess.run(
            ["git", "clone", "-q", "--shared", "--no-checkout", str(args.local), str(scratch / "source")],
            check=True,
        )
        repo = scratch / "source"
        item, index, tree, ancestor, probe = replicate_assembly(repo, manifest)
        if item is None:
            print(f"Fleet assembles cleanly ({len(manifest['branches'])} branches) - nothing to capture")
            return 0
        if probe is None:
            print(f"Broken resolution at {item['ref']} - re-curation needed, capture not applicable")
            return 2
        context = capture(repo, manifest, item, index, tree, ancestor, probe, args.output)
        print(f"Captured conflict at {context['ref']} into {args.output}")
        print(f"Conflicting files: {', '.join(context['conflicted_files']) or '(see output)'}")
        return 1
    finally:
        shutil.rmtree(scratch, ignore_errors=True)


if __name__ == "__main__":
    sys.exit(main())
