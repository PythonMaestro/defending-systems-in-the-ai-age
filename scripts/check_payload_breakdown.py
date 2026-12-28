#!/usr/bin/env python3
"""Cross-check the documented payload breakdown against the original manifest.

``docs/compatibility-mapping.md`` publishes a per-directory count of the
preserved V4G12 payload files. That table is prose, so it can drift away from
the manifest it describes. This check derives the real counts from
``evidence/V4G12_Source_SHA256SUMS.txt`` and fails if the table disagrees.

The original archive holds 51 entries: 50 listed in the manifest, plus the
manifest itself. Of those 50, ``README.md`` is a renamed entry, leaving 49
preserved payload files. The relocated manifest is counted in the rename table,
never in the payload breakdown.
"""

from __future__ import annotations

import collections
import pathlib
import re
import sys

MANIFEST = pathlib.Path("evidence/V4G12_Source_SHA256SUMS.txt")
MAPPING = pathlib.Path("docs/compatibility-mapping.md")

RENAMED = {"README.md", "SHA256SUMS.txt"}
EXPECTED_PAYLOAD_TOTAL = 49
EXPECTED_ARCHIVE_ENTRIES = 51


def manifest_counts() -> collections.Counter[str]:
    """Count preserved payload files per top-level path from the manifest."""
    counts: collections.Counter[str] = collections.Counter()
    for line in MANIFEST.read_text().splitlines():
        if not line.strip():
            continue
        path = line.split(maxsplit=1)[1].strip().removeprefix("./")
        if path in RENAMED:
            continue
        counts[path.split("/")[0] if "/" in path else path] += 1
    return counts


def documented_counts() -> dict[str, int]:
    """Parse the per-path counts out of the 'Unchanged paths' table."""
    section = MAPPING.read_text().split("## Unchanged paths", 1)
    if len(section) != 2:
        sys.exit("FAILED: no 'Unchanged paths' section in docs/compatibility-mapping.md")
    body = section[1].split("##", 1)[0]
    found: dict[str, int] = {}
    for row in re.finditer(r"^\|\s*`([^`]+)`[^|]*\|\s*(\d+)\s*\|", body, re.M):
        found[row.group(1).rstrip("/")] = int(row.group(2))
    return found


def main() -> int:
    actual = {k.rstrip("/"): v for k, v in manifest_counts().items()}
    documented = documented_counts()

    total = sum(actual.values())
    failures: list[str] = []

    if total != EXPECTED_PAYLOAD_TOTAL:
        failures.append(f"manifest payload total is {total}, expected {EXPECTED_PAYLOAD_TOTAL}")

    entries = total + len(RENAMED)
    if entries != EXPECTED_ARCHIVE_ENTRIES:
        failures.append(
            f"payload ({total}) + renamed ({len(RENAMED)}) = {entries}, "
            f"expected {EXPECTED_ARCHIVE_ENTRIES} archive entries"
        )

    for path in sorted(set(actual) | set(documented)):
        want, got = actual.get(path), documented.get(path)
        if want is None:
            failures.append(f"{path}: documented as {got} but absent from the payload manifest")
        elif got is None:
            failures.append(f"{path}: {want} payload files but missing from the documented table")
        elif want != got:
            failures.append(f"{path}: manifest has {want}, documentation claims {got}")
        else:
            print(f"ok   {path:22} {want}")

    if failures:
        print("\nFAILED: documented payload breakdown does not match the manifest", file=sys.stderr)
        for f in failures:
            print(f"  - {f}", file=sys.stderr)
        return 1

    print(f"\nOK: documented breakdown sums to {total} preserved payload files")
    print(f"OK: {total} payload + {len(RENAMED)} renamed = {entries} original archive entries")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
