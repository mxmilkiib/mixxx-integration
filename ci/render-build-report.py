#!/usr/bin/env python3
"""Render the static GitHub Pages report for a milkii integrated build."""

import argparse
import datetime
import html
import json
import pathlib
import subprocess


def gh_json(args):
    result = subprocess.run(
        ["gh", *args],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )
    if result.returncode:
        raise RuntimeError(result.stderr.strip() or "gh API request failed")
    return json.loads(result.stdout)


def gh_asset_text(repository, asset_id):
    result = subprocess.run(
        [
            "gh", "api",
            "-H", "Accept: application/octet-stream",
            f"repos/{repository}/releases/assets/{asset_id}",
        ],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )
    if result.returncode:
        raise RuntimeError(result.stderr.strip() or "gh asset download failed")
    return result.stdout.decode(errors="replace").strip()


def human_size(size):
    for unit in ("B", "KiB", "MiB", "GiB"):
        if size < 1024 or unit == "GiB":
            return f"{size:.1f} {unit}" if unit != "B" else f"{size} B"
        size /= 1024
    return f"{size} B"


def esc(value):
    return html.escape(str(value))


def short(sha):
    return sha[:10]


SORT_SCRIPT = """
document.querySelectorAll('th[data-sort]').forEach(function (th) {
  th.addEventListener('click', function () {
    var table = th.closest('table');
    var index = Array.from(th.parentNode.children).indexOf(th);
    var ascending = th.dataset.ascending !== 'true';
    th.dataset.ascending = ascending;
    var rows = Array.from(table.tBodies[0].rows);
    rows.sort(function (a, b) {
      var x = a.cells[index].dataset.sortValue || a.cells[index].textContent;
      var y = b.cells[index].dataset.sortValue || b.cells[index].textContent;
      var numeric = parseFloat(x) - parseFloat(y);
      var order = isNaN(numeric) ? x.localeCompare(y) : numeric;
      return ascending ? order : -order;
    });
    rows.forEach(function (row) { table.tBodies[0].appendChild(row); });
  });
});
"""

STYLE = """
body { font-family: system-ui, sans-serif; margin: 2rem auto; max-width: 72rem; padding: 0 1rem; color: #1c1c1c; }
h1 { font-size: 1.5rem; }
h2 { font-size: 1.15rem; margin-top: 2rem; border-bottom: 1px solid #ccc; padding-bottom: 0.25rem; }
table { border-collapse: collapse; width: 100%; font-size: 0.9rem; }
th, td { border: 1px solid #d0d0d0; padding: 0.3rem 0.5rem; text-align: left; vertical-align: top; }
th { background: #f0f0f0; cursor: pointer; user-select: none; white-space: nowrap; }
tr:nth-child(even) { background: #fafafa; }
code, .mono { font-family: ui-monospace, monospace; font-size: 0.85em; }
.summary { display: grid; grid-template-columns: auto 1fr; gap: 0.25rem 1.25rem; font-size: 0.95rem; }
.summary dt { font-weight: 600; }
.summary dd { margin: 0; }
pre { background: #f6f6f6; border: 1px solid #ddd; padding: 0.5rem; overflow-x: auto; font-size: 0.8rem; }
.notice { background: #fff8e0; border: 1px solid #e0d000; padding: 0.5rem 0.75rem; font-size: 0.9rem; }
a { color: #0645ad; }
"""


def render_branch_rows(manifest, fork):
    rows = []
    for index, item in enumerate(manifest["branches"], 1):
        sha = item["sha"]
        commit_url = f"https://github.com/{fork}/commit/{sha}"
        dependencies = item.get("depends_on", [])
        dep_text = ", ".join(esc(d.removeprefix("feature/").removeprefix("bugfix/").removeprefix("draft/")) for d in dependencies)
        resolution = item.get("resolution")
        if resolution:
            resolution_html = f'<a href="https://github.com/{fork}/commit/{resolution}"><code>{short(resolution)}</code></a>'
        else:
            resolution_html = ""
        rows.append(
            "<tr>"
            f'<td data-sort-value="{index}">{index}</td>'
            f"<td>{esc(item['ref'])}</td>"
            f'<td><a href="{commit_url}"><code>{short(sha)}</code></a></td>'
            f"<td>{dep_text}</td>"
            f"<td>{resolution_html}</td>"
            "</tr>"
        )
    return "\n".join(rows)


def render_resource_rows(sources):
    rows = []
    for name in ("taglib1", "deere_redo", "launchpad_pro_mk3", "akai_mpd218", "korg_nanokontrol2"):
        source = sources.get(name)
        if not source:
            continue
        url = source["url"]
        commit = source["commit"]
        link = url.removesuffix(".git")
        rows.append(
            "<tr>"
            f"<td>{esc(name)}</td>"
            f'<td><a href="{esc(link)}">{esc(link)}</a></td>'
            f'<td><a href="{link}/commit/{commit}"><code>{short(commit)}</code></a></td>'
            "</tr>"
        )
    return "\n".join(rows)


def collect_packages(repository, release):
    assets = release["assets"]
    by_name = {asset["name"]: asset for asset in assets}
    packages = []
    for asset in assets:
        name = asset["name"]
        if not name.endswith(".pkg.tar.zst"):
            continue
        checksum_asset = by_name.get(name + ".sha256")
        provenance_asset = by_name.get(name + ".provenance.txt")
        checksum = ""
        provenance = ""
        if checksum_asset:
            checksum = gh_asset_text(repository, checksum_asset["id"]).split()[0]
        if provenance_asset:
            provenance = gh_asset_text(repository, provenance_asset["id"])
        lane = "stable" if "_stable-" in name else "unstable" if "_unstable-" in name else "unknown"
        packages.append(
            {
                "name": name,
                "lane": lane,
                "size": asset["size"],
                "url": asset["browser_download_url"],
                "checksum": checksum,
                "provenance": provenance,
            }
        )
    packages.sort(key=lambda package: package["lane"])
    return packages


def render_package_sections(packages):
    sections = []
    for package in packages:
        provenance_html = ""
        if package["provenance"]:
            provenance_html = f"<h3>Provenance</h3><pre>{esc(package['provenance'])}</pre>"
        sections.append(
            f"<h3>{esc(package['lane'])} lane</h3>"
            f"<dl class=\"summary\">"
            f"<dt>Package</dt><dd><a href=\"{esc(package['url'])}\"><code>{esc(package['name'])}</code></a></dd>"
            f"<dt>Size</dt><dd>{human_size(package['size'])}</dd>"
            f"<dt>sha256</dt><dd><code>{esc(package['checksum'])}</code></dd>"
            f"</dl>"
            f"{provenance_html}"
        )
    return "\n".join(sections)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--manifest", type=pathlib.Path, default=pathlib.Path("manifest.json"))
    parser.add_argument("--release-tag", required=True)
    parser.add_argument("--repository", required=True)
    parser.add_argument("--run-id", required=True)
    parser.add_argument("--mixxx-version", required=True)
    parser.add_argument("--output", type=pathlib.Path, required=True)
    args = parser.parse_args()

    manifest = json.loads(args.manifest.read_text())
    fork = manifest.get("repository", "mxmilkiib/mixxx")
    release = gh_json(["api", f"repos/{args.repository}/releases/tags/{args.release_tag}"])
    packages = collect_packages(args.repository, release)
    if not packages:
        raise SystemExit(f"No packages found on release {args.release_tag}")

    tree = manifest["tree"]
    base = manifest["base_sha"]
    branch_count = len(manifest["branches"])
    resolution_count = sum(1 for item in manifest["branches"] if "resolution" in item)
    generated = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    release_url = release["html_url"]
    run_url = f"https://github.com/{args.repository}/actions/runs/{args.run_id}"
    container = manifest.get("package_sources", {}).get("container", "")

    html_text = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<title>mixxx-milkii integrated build {esc(short(tree))}</title>
<style>{STYLE}</style>
</head>
<body>
<h1>mixxx-milkii integrated build report</h1>
<p class="notice">Unsigned personal integration build for testing. Use a disposable environment
rather than replacing a working DJ setup.</p>

<h2>Build identity</h2>
<dl class="summary">
<dt>Mixxx version</dt><dd>{esc(args.mixxx_version)} (upstream <code>{esc(manifest.get('base', 'main'))}</code> plus {branch_count} integration branches)</dd>
<dt>Assembled tree</dt><dd><code>{esc(tree)}</code></dd>
<dt>Upstream base</dt><dd><a href="https://github.com/mixxxdj/mixxx/commit/{base}"><code>{esc(short(base))}</code></a></dd>
<dt>Release</dt><dd><a href="{esc(release_url)}">{esc(args.release_tag)}</a></dd>
<dt>Build run</dt><dd><a href="{run_url}">{esc(args.run_id)}</a></dd>
<dt>Container</dt><dd><code>{esc(container)}</code></dd>
<dt>Generated</dt><dd>{generated}</dd>
</dl>

<h2>Packages</h2>
{render_package_sections(packages)}

<h2>Integration branch fleet ({branch_count} branches, {resolution_count} curated resolutions)</h2>
<p>Merged in order into the upstream base. A resolution is an exact-context merge
commit whose parents must be the rolling tree and the branch tip.</p>
<table>
<thead><tr>
<th data-sort>#</th><th data-sort>Branch</th><th data-sort>Commit</th><th data-sort>Depends on</th><th data-sort>Resolution</th>
</tr></thead>
<tbody>
{render_branch_rows(manifest, fork)}
</tbody>
</table>

<h2>Package resource pins</h2>
<table>
<thead><tr><th data-sort>Resource</th><th data-sort>Source</th><th data-sort>Commit</th></tr></thead>
<tbody>
{render_resource_rows(manifest.get('package_sources', {}))}
</tbody>
</table>

<h2>Verification</h2>
<p>The assembler verified the combined tree <code>{esc(tree)}</code> bit-for-bit against the
authoritative manifest before compilation. Tests ran serially during the package build;
exclusions: {esc(', '.join(manifest.get('test_exclusions') or []) or 'none')}.</p>

<script>{SORT_SCRIPT}</script>
</body>
</html>
"""
    args.output.mkdir(parents=True, exist_ok=True)
    (args.output / "index.html").write_text(html_text)
    print(f"Wrote report to {args.output / 'index.html'}")


if __name__ == "__main__":
    main()
