# Scan Batch Assemble

Check a flat folder of scanned pages against a manifest before handing it off.
Each manifest row names a bundle, its one-based page number, and an input
filename. A clean run prints an ordered JSON copy plan with sortable,
zero-padded filenames. An unsafe run prints all findings and **withholds** the
entire copy plan so partial bundles cannot go unnoticed.

## Try it

Requires Python 3.10+; no packages or network access.

```sh
sh demo/run.sh
python3 scan_batch.py demo/manifest.csv /path/to/incoming-scans
python3 -m unittest discover -s tests
```

The demo creates temporary filename-only stubs, prints a clean plan, then
removes a page and verifies the plan is blocked.

## Contract

Use the exact CSV header `bundle,page,file`. Page numbers must begin at 1 and
be contiguous within each bundle; the manifest defines the final page. Names
are simple ASCII identifiers using letters, digits, underscores, and hyphens.
Accepted extensions are PNG, JPEG, TIFF, and PDF, with one file treated as one
manifest page. Matching is case-insensitive but case collisions are reported.
The source is a flat directory; symlinks and directories are not treated as
scan files. Unlisted scan files block the plan. Other formats are ignored.

Checks distinguish repeated rows, competing claims to the same page, source
files assigned to multiple pages, sequence gaps, missing sources, and
ambiguous filename matches. Exit status: 0 clean, 1 findings, 2 invalid input
or unreadable paths. This command never copies, renames, opens, or deletes a
scan file; for any later copy, resolve both paths under the intended roots
and verify each source still exists. It does not validate image contents or
split PDFs.
