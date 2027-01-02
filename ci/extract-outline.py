#!/usr/bin/env python3
"""Extract per-branch knowledge from the legacy INTEGRATION.md outline.

The outline is semi-structured markdown: entries begin with "- [x] **ref**"
or "- [ ] **ref**" inside the status outline section and carry indented
fields (PR links, dates, Next actions, Specifics, Tested flags). This tool
translates what it can into structured JSON; fields it cannot parse are
preserved as raw text rather than dropped.

Exit 0 always; the output is a draft for curation, not authoritative state.
"""

import json
import pathlib
import re
import sys

ENTRY_RE = re.compile(r"^  - \[([ x])\] \*\*([^*]+)\*\*\s*(.*)$")
PR_RE = re.compile(r"\[#(\d+)\]\(https://github\.com/mixxxdj/mixxx/pull/(\d+)\)")
ISSUE_RE = re.compile(r"\[#(\d+)\]\(https://github\.com/mixxxdj/mixxx/issues/(\d+)\)")
DATES_RE = re.compile(
    r"Created: (?P<created>[0-9-]+)?"
    r"(?:, Last comment: (?P<last_comment>[0-9-]+|none)[^,()]*(?:\((?P<comment_author>[^)]+)\))?)?"
    r"(?:, Last review: (?P<last_review>[0-9-]+|none)[^()]*(?:\((?P<review_author>[^,)]+)(?:, (?P<review_state>[A-Z_]+))?\))?)?"
    r"(?:, Rebased: (?P<rebased>[0-9-]+)[^,]*)?"
    r"(?:, Updated: (?P<updated>[0-9-]+))?"
)
SECTION_RE = re.compile(r"^- [^\[]*\*\*(.+?)\*\*$|^  - \*\*(.+?)\*\*$")


def parse_entries(text):
    lines = text.splitlines()
    # restrict to the outline section
    try:
        start = next(i for i, l in enumerate(lines) if l.startswith("## Branch and Integration Status Outline"))
    except StopIteration:
        raise SystemExit("outline section not found")
    try:
        end = next(i for i in range(start + 1, len(lines)) if lines[i].startswith("## "))
    except StopIteration:
        end = len(lines)

    entries = []
    current = None
    section = None
    for line in lines[start:end]:
        section_match = SECTION_RE.match(line)
        entry_match = ENTRY_RE.match(line)
        if entry_match:
            if current:
                entries.append(current)
            current = {
                "ref": entry_match.group(2).strip(),
                "integrated": entry_match.group(1) == "x",
                "header_tail": entry_match.group(3).strip(),
                "section": section,
                "raw_lines": [],
            }
        elif section_match and not line.startswith("  - ["):
            section = (section_match.group(1) or section_match.group(2) or "").strip()
        elif line.startswith("- ") or line.startswith("  - ["):
            # top-level section header or a struck-through entry line: ends the current entry
            if current:
                entries.append(current)
                current = None
            if section_match:
                section = (section_match.group(1) or section_match.group(2) or "").strip()
        elif current is not None:
            current["raw_lines"].append(line)
    if current:
        entries.append(current)
    return entries


def translate(entry):
    out = {"ref": entry["ref"]}
    tail = entry["header_tail"]
    pr = PR_RE.search(tail)
    if pr:
        out["upstream_pr"] = int(pr.group(1))
    statuses = [s for s in ("CHANGES_ADDRESSED", "CHANGES_REQUESTED", "REVIEW_REQUIRED", "DRAFT", "MERGED", "RESOLVED") if s in tail]
    if statuses:
        out["outline_status"] = statuses
    if entry["section"]:
        out["outline_section"] = entry["section"]

    body = "\n".join(entry["raw_lines"])
    if not pr:
        pr = PR_RE.search(body)
        if pr:
            out["upstream_pr"] = int(pr.group(1))
    issue = ISSUE_RE.search(body)
    if issue:
        out["upstream_issue"] = int(issue.group(1))

    dates = DATES_RE.search(body)
    if dates:
        for key, value in dates.groupdict().items():
            if value and value != "none":
                out.setdefault("dates", {})[key] = value.strip()

    next_match = re.search(r"^\s*- Next: (.*)$", body, re.MULTILINE)
    if next_match:
        out["next"] = next_match.group(1).strip()

    tested = re.search(r"^\s*- Tested\?:\s*(.*)$", body, re.MULTILINE)
    if tested:
        out["tested"] = tested.group(1).strip()

    specifics_match = re.search(r"^\s*- Specifics:\n((?:\s+- .*\n?)+)", body, re.MULTILINE)
    if specifics_match:
        items = re.findall(r"^\s+- (.*)$", specifics_match.group(1), re.MULTILINE)
        out["specifics"] = [i.strip() for i in items]

    # preserve anything not captured as raw text for curation
    out["raw"] = body.strip()
    return out


def main():
    doc = pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else "/home/milkii/src/mixxx-dev/integration/INTEGRATION.md")
    entries = parse_entries(doc.read_text())
    translated = [translate(e) for e in entries]
    json.dump(translated, sys.stdout, indent=2)
    print(file=sys.stderr, end="")
    print(f"{len(translated)} entries extracted", file=sys.stderr)
    with_pr = sum(1 for t in translated if "upstream_pr" in t)
    with_next = sum(1 for t in translated if "next" in t)
    print(f"{with_pr} with PR, {with_next} with next-action", file=sys.stderr)


if __name__ == "__main__":
    main()
