import argparse
import json
import os
from pathlib import Path
import re
import subprocess
import sys


def validate(manifest):
    def check_sha(value):
        if not isinstance(value, str) or not re.fullmatch("[0-9a-f]{40}", value):
            raise ValueError(f"Expected full Git object ID: {value}")

    check_sha(manifest["base_sha"])
    check_sha(manifest["tree"])
    if not isinstance(manifest["branches"], list):
        raise ValueError("Expected an ordered list of branches")
    seen = set()
    for item in manifest["branches"]:
        ref = item["ref"]
        dependencies = item.get("depends_on", [])
        if not isinstance(ref, str) or not isinstance(dependencies, list):
            raise ValueError("Expected a branch name and a list of prerequisites")
        if not ref or ref in seen or not set(dependencies) <= seen:
            raise ValueError(f"Duplicate branch or missing prerequisite: {ref}")
        check_sha(item["sha"])
        if "resolution" in item:
            check_sha(item["resolution"])
        seen.add(ref)


def assemble(manifest, output, local=None):
    validate(manifest)
    output.mkdir(parents=True)
    source = output / "source"

    def git(*args):
        return subprocess.check_output(["git", "-C", source, *args], text=True).strip()

    base = manifest["base_sha"]
    if local:
        subprocess.run(["git", "clone", "--shared", "--no-checkout", local, source], check=True)
    else:
        subprocess.run(["git", "init", "-q", source], check=True)
        pins = [item[k] for item in manifest["branches"] for k in ("sha", "resolution") if k in item]
        git("fetch", "--tags", f"https://github.com/{manifest['repository']}.git", base, *pins)

    git("checkout", "--detach", base)
    tree = git("rev-parse", base + "^{tree}")
    parents = [base]
    for item in manifest["branches"]:
        sha = item["sha"]
        print(f"Applying {item['ref']} at {sha}", flush=True)
        if "resolution" in item:
            merge = item["resolution"]
            inputs = git("show", "-s", "--format=%P", merge).split()
            if len(inputs) != 2 or inputs[1] != sha or git("rev-parse", inputs[0] + "^{tree}") != tree:
                raise ValueError(f"Resolution does not match both inputs: {merge}")
            tree = git("rev-parse", merge + "^{tree}")
        else:
            ancestor = git("merge-base", sha, *parents)
            tree = git("merge-tree", "--merge-base=" + ancestor, tree, sha).splitlines()[0]
        parents.append(sha)

    if tree != manifest["tree"]:
        raise ValueError(f"Assembled tree {tree} differs from expected {manifest['tree']}")
    git("read-tree", "-m", "-u", base, tree)
    git("diff", "--exit-code", tree)
    (output / "revisions.json").write_text(json.dumps(manifest, indent=2) + "\n")
    print(f"Verified {len(parents) - 1} branches: {tree}")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--manifest", type=Path, default=Path(__file__).with_name("manifest.json"))
    parser.add_argument("--local", type=Path, help="Borrow objects from an existing Mixxx clone")
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--check", action="store_true")
    mode.add_argument("--output", type=Path)
    args = parser.parse_args()
    os.environ["GIT_PAGER"] = "cat"
    try:
        manifest = json.loads(args.manifest.read_text())
        if args.check:
            validate(manifest)
        else:
            assemble(manifest, args.output, args.local)
    except subprocess.CalledProcessError as error:
        sys.exit(error.output or str(error))
    except (ValueError, KeyError, TypeError, OSError) as error:
        sys.exit(str(error))


if __name__ == "__main__":
    main()
