#!/bin/sh
set -eu
cd "$(dirname "$0")/.."
work="$(mktemp -d)"
trap 'rm -rf "$work"' EXIT INT TERM
mkdir "$work/scan"
# These are filename-only demo stubs; the tool does not inspect image contents.
touch "$work/scan/scan-001.jpg" "$work/scan/scan-002.png" "$work/scan/scan-004.tiff"
python3 scan_batch.py demo/manifest.csv "$work/scan"
rm "$work/scan/scan-002.png"
status=0
python3 scan_batch.py demo/manifest.csv "$work/scan" || status=$?
test "$status" -eq 1
