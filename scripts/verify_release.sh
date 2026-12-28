#!/usr/bin/env bash
# Verify a downloaded release archive against its detached SHA-256 file,
# then optionally extract it. Extraction NEVER runs unless verification passed.
#
#   bash verify_release.sh <archive.zip>            # verify only
#   bash verify_release.sh <archive.zip> --extract  # verify, then extract on success
#
# Exit codes: 0 verified (and extracted, if asked), 1 verification failed,
# 2 usage or missing input, 3 no SHA-256 utility available.
set -euo pipefail

archive="${1:-}"
extract="${2:-}"

if [[ -z $archive ]]; then
  echo "usage: verify_release.sh <archive.zip> [--extract]" >&2
  exit 2
fi
if [[ ! -f $archive ]]; then
  echo "ERROR: archive not found: $archive" >&2
  exit 2
fi
if [[ ! -f "$archive.sha256" ]]; then
  echo "ERROR: checksum file not found: $archive.sha256" >&2
  echo "Refusing to continue. Download the .sha256 file published with the release." >&2
  exit 2
fi

# Select exactly one checksum utility. Never run both.
if command -v sha256sum >/dev/null 2>&1; then
  check=(sha256sum -c --)
elif command -v shasum >/dev/null 2>&1; then
  check=(shasum -a 256 -c --)
else
  echo "ERROR: no SHA-256 utility found (looked for sha256sum, shasum)." >&2
  echo "Refusing to continue: the archive cannot be verified on this system." >&2
  exit 3
fi
echo "Using: ${check[*]}"

if ! "${check[@]}" "$archive.sha256"; then
  echo >&2
  echo "VERIFICATION FAILED - do NOT extract this archive." >&2
  echo "Delete it and download again. If it fails a second time, do not use it." >&2
  exit 1
fi

echo "Verification passed."

if [[ $extract == "--extract" ]]; then
  command -v unzip >/dev/null 2>&1 || { echo "ERROR: unzip not found." >&2; exit 3; }
  target="${archive%.zip}"
  if [[ -e $target ]]; then
    echo "ERROR: $target already exists. Refusing to overwrite." >&2
    echo "Move or remove it, then re-run. The archive is verified and unchanged." >&2
    exit 2
  fi
  # -n never overwrites and never prompts, so this cannot block on input.
  unzip -qn "$archive"
  echo "Extracted: $target"
fi
