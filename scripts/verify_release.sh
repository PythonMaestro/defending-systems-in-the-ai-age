#!/usr/bin/env bash
# Verify a downloaded release archive against its detached SHA-256 file,
# then optionally extract it. Extraction NEVER runs unless the archive that
# was ASKED FOR has itself passed verification.
#
#   bash verify_release.sh <archive.zip>            # verify only
#   bash verify_release.sh <archive.zip> --extract  # verify, then extract on success
#
# Exit codes:
#   0  the requested archive verified (and extracted, if asked)
#   1  the requested archive's digest did NOT match - integrity failure
#   2  cannot verify: usage error, missing file, or an unusable checksum record
#   3  no SHA-256 utility (or unzip) available on this system
#
# Why this does not just run "sha256sum -c file.sha256":
#   That delegates the decision to the checksum file. If the file happens to
#   list only OTHER files, and those files are present and match, the utility
#   exits 0 - and the archive the reader actually asked about is never checked
#   at all. This script instead selects the single record naming the requested
#   archive, validates it, computes the archive's digest itself, and compares.
set -euo pipefail

archive="${1:-}"
extract="${2:-}"

die() { echo "ERROR: $1" >&2; shift; for l in "$@"; do echo "$l" >&2; done; }

if [[ -z $archive ]]; then
  echo "usage: verify_release.sh <archive.zip> [--extract]" >&2
  exit 2
fi
if [[ -n $extract && $extract != "--extract" ]]; then
  die "unknown option: $extract" "usage: verify_release.sh <archive.zip> [--extract]"
  exit 2
fi
if [[ ! -f $archive ]]; then
  die "archive not found: $archive"
  exit 2
fi

sumfile="$archive.sha256"
if [[ ! -f $sumfile ]]; then
  die "checksum file not found: $sumfile" \
      "Refusing to continue. Download the .sha256 file published with the release."
  exit 2
fi

# Select exactly one checksum utility. Never run both.
if command -v sha256sum >/dev/null 2>&1; then
  digest_of() { sha256sum -- "$1" | cut -d' ' -f1; }
  util="sha256sum"
elif command -v shasum >/dev/null 2>&1; then
  digest_of() { shasum -a 256 -- "$1" | cut -d' ' -f1; }
  util="shasum -a 256"
else
  die "no SHA-256 utility found (looked for sha256sum, shasum)." \
      "Refusing to continue: the archive cannot be verified on this system."
  exit 3
fi
echo "Using: $util"

want="${archive##*/}"          # compare on basename; records may carry a path
expected=""
matches=0
lineno=0
malformed=0
saw_record=0

# Parse the checksum file ourselves. Accept ONLY the canonical GNU/BSD-coreutils
# form: 64 lowercase hex, then "  " (text) or " *" (binary), then the filename.
# Anything else is an unexpected format and is refused rather than guessed at.
while IFS= read -r line || [[ -n $line ]]; do
  lineno=$((lineno + 1))
  [[ -z ${line//[[:space:]]/} ]] && continue        # blank
  [[ ${line:0:1} == "#" ]] && continue              # comment
  saw_record=1

  if [[ ! $line =~ ^[0-9a-f]{64}(\ \ |\ \*)[^[:space:]] ]]; then
    malformed=$((malformed + 1))
    echo "  refused line $lineno: not a valid SHA-256 record" >&2
    continue
  fi

  rec_digest="${line:0:64}"
  rec_name="${line:66}"                             # skip digest + 2 separator chars
  rec_base="${rec_name##*/}"

  if [[ $rec_base == "$want" ]]; then
    matches=$((matches + 1))
    expected="$rec_digest"
  fi
done < "$sumfile"

if [[ $saw_record -eq 0 ]]; then
  die "checksum file contains no records: $sumfile" \
      "Refusing to continue: there is nothing to verify against."
  exit 2
fi
if [[ $malformed -gt 0 && $matches -eq 0 ]]; then
  die "checksum file is not in a recognised SHA-256 format: $sumfile" \
      "Refused $malformed unusable line(s) and found no record for '$want'." \
      "Refusing to continue."
  exit 2
fi
if [[ $matches -eq 0 ]]; then
  die "no checksum record for '$want' in $sumfile" \
      "The checksum file lists other files, but not the archive you asked to verify." \
      "Refusing to continue: this archive has NOT been verified."
  exit 2
fi
if [[ $matches -gt 1 ]]; then
  die "ambiguous checksum file: $matches records name '$want' in $sumfile" \
      "Refusing to continue: a release checksum must be unambiguous."
  exit 2
fi

actual="$(digest_of "$archive")"
if [[ ! $actual =~ ^[0-9a-f]{64}$ ]]; then
  die "could not compute a SHA-256 digest for $archive"
  exit 2
fi

if [[ $actual != "$expected" ]]; then
  echo >&2
  echo "VERIFICATION FAILED - do NOT extract this archive." >&2
  echo "  file     : $archive" >&2
  echo "  expected : $expected" >&2
  echo "  actual   : $actual" >&2
  echo "Delete it and download again. If it fails a second time, do not use it." >&2
  exit 1
fi

echo "$want: OK ($actual)"
echo "Verification passed."

if [[ $extract == "--extract" ]]; then
  command -v unzip >/dev/null 2>&1 || { die "unzip not found."; exit 3; }
  target="${archive%.zip}"
  if [[ -e $target ]]; then
    die "$target already exists. Refusing to overwrite." \
        "Move or remove it, then re-run. The archive is verified and unchanged."
    exit 2
  fi
  # -n never overwrites and never prompts, so this cannot block on input.
  unzip -qn "$archive"
  echo "Extracted: $target"
fi
