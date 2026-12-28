#!/usr/bin/env bash
# Verify the companion payload is byte-for-byte identical to the original V4G12 package.
# The root README.md and SHA256SUMS.txt are repository-specific; see docs/compatibility-mapping.md.
set -euo pipefail
cd "$(dirname "$0")/.."

manifest=evidence/V4G12_Source_SHA256SUMS.txt
test -f "$manifest" || { echo "Missing $manifest" >&2; exit 1; }

if command -v sha256sum >/dev/null 2>&1; then
  check() { sha256sum -c "$1"; }
  digest() { sha256sum "$1" | awk '{print $1}'; }
elif command -v shasum >/dev/null 2>&1; then
  check() { shasum -a 256 -c "$1"; }
  digest() { shasum -a 256 "$1" | awk '{print $1}'; }
else
  echo "Need sha256sum or shasum" >&2; exit 1
fi

work=$(mktemp -d); trap 'rm -rf -- "$work"' EXIT
grep -v '  README.md$' "$manifest" > "$work/payload.txt"
expected=$(wc -l < "$work/payload.txt" | tr -d ' ')

echo "Verifying $expected payload files against the original V4G12 manifest..."
check "$work/payload.txt" > "$work/out.txt" 2>&1 || { grep -v ': OK$' "$work/out.txt" >&2; echo "PAYLOAD INTEGRITY FAILED" >&2; exit 1; }
ok=$(grep -c ': OK$' "$work/out.txt" || true)

# The package README is preserved under a documented new path.
pkg_readme=docs/v4g12-package-readme.md
want=$(grep '  README.md$' "$manifest" | awk '{print $1}')
got=$(digest "$pkg_readme")
if [[ "$want" != "$got" ]]; then
  echo "FAILED: $pkg_readme does not match the original package README.md" >&2
  echo "  expected $want" >&2; echo "  observed $got" >&2; exit 1
fi

echo "OK: $ok/$expected payload files match the original V4G12 manifest."
echo "OK: $pkg_readme matches the original package README.md byte-for-byte."
