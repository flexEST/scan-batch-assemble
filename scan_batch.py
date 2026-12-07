"""Validate and plan a batch handover without altering source files."""
import argparse
import csv
import json
import os
import re
import sys
from pathlib import Path

ID = r"[A-Za-z0-9][A-Za-z0-9_-]{0,63}"
SAFE_FILE = re.compile(ID + r"\.(?:png|jpe?g|tiff?|pdf)", re.I)
ID_RX = re.compile(ID)
COLUMNS = ["bundle", "page", "file"]


def plan(manifest, source):
    wanted = {}
    used = {}
    issues = []
    with manifest.open(newline="", encoding="utf-8-sig") as stream:
        reader = csv.reader(stream, strict=True)
        if next(reader, None) != COLUMNS:
            raise ValueError("manifest header must be bundle,page,file")
        for row in reader:
            if (len(row) != 3 or not ID_RX.fullmatch(row[0]) or
                    not re.fullmatch(r"[1-9][0-9]{0,4}", row[1]) or
                    not SAFE_FILE.fullmatch(row[2])):
                raise ValueError(f"invalid manifest row ending on line {reader.line_num}")
            bundle, page, filename = row
            key = (bundle.lower(), int(page))
            if key in wanted:
                kind = "duplicate_row" if wanted[key] == (bundle, filename) else "conflicting_page"
                issues.append({"kind": kind, "line": reader.line_num, "bundle": bundle, "page": key[1]})
            else:
                wanted[key] = (bundle, filename)
            uses = used.setdefault(filename.lower(), set())
            if uses and key not in uses:
                issues.append({"kind": "source_reused", "line": reader.line_num, "file": filename})
            uses.add(key)

    if not wanted:
        raise ValueError("manifest has no pages")
    physical = {}
    with os.scandir(source) as entries:
        for entry in entries:
            if not SAFE_FILE.fullmatch(entry.name):
                continue
            if entry.is_file(follow_symlinks=False):
                physical.setdefault(entry.name.lower(), []).append(entry.name)
    for key in sorted(physical):
        physical[key].sort()
        if key not in used:
            issues.append({"kind": "unexpected_files", "files": physical[key]})

    copies = []
    previous = {}
    names = {}
    for (key_bundle, page), (bundle, filename) in sorted(wanted.items()):
        if key_bundle in names and names[key_bundle] != bundle:
            issues.append({"kind": "bundle_case_conflict", "bundle": bundle})
        names.setdefault(key_bundle, bundle)
        expected = previous.get(key_bundle, 0) + 1
        if expected != page:
            issues.append({"kind": "missing_sequence", "bundle": bundle, "from": expected, "to": page - 1})
        previous[key_bundle] = page
        matches = physical.get(filename.lower(), [])
        if not matches:
            issues.append({"kind": "missing_file", "file": filename})
        elif len(matches) != 1:
            issues.append({"kind": "ambiguous_source", "file": filename, "matches": matches})
        else:
            copies.append({"source": matches[0], "destination": f"{bundle}/{page:05d}{Path(filename).suffix.lower()}"})
    return {"status": "blocked" if issues else "ready", "issues": issues, "copies": [] if issues else copies}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest", type=Path)
    parser.add_argument("source", type=Path)
    args = parser.parse_args(argv)
    try:
        result = plan(args.manifest, args.source)
    except (ValueError, OSError, csv.Error) as error:
        print(f"error: {error}", file=sys.stderr)
        return 2
    print(json.dumps(result, indent=2))
    return 0 if result["status"] == "ready" else 1


if __name__ == "__main__":
    sys.exit(main())
