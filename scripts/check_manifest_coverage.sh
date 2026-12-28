#!/usr/bin/env bash
# Check that SHA256SUMS.txt covers EVERY tracked file, and nothing else.
#
#   bash scripts/check_manifest_coverage.sh
#
# Why this exists, separately from `sha256sum -c SHA256SUMS.txt`:
#   `-c` verifies the entries the manifest happens to list. It cannot report a
#   tracked file that the manifest OMITS - an omitted file is simply never
#   considered, and the check still exits 0. The repository manifest drifted
#   exactly this way once: at commit 4db97cf it listed 75 entries while 83 files
#   were tracked, and `-c` reported OK throughout. This check closes that gap by
#   comparing the manifest's file list against Git's.
#
# The manifest necessarily excludes itself: a manifest cannot contain its own
# hash. So the expected relationship is
#     manifest entries == tracked files - 1 (SHA256SUMS.txt)
#
# Exit codes: 0 complete and exact · 1 coverage mismatch · 2 cannot run.
set -euo pipefail

cd "$(git rev-parse --show-toplevel)" || { echo "ERROR: not a Git repository" >&2; exit 2; }

manifest=SHA256SUMS.txt
[[ -f $manifest ]] || { echo "ERROR: $manifest not found" >&2; exit 2; }

tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT

# Tracked files, excluding the self-excluded manifest.
git ls-files | grep -v '^SHA256SUMS\.txt$' | sort > "$tmp/tracked"

# Manifest filenames: 64 hex + two separator characters, then the path.
awk 'NF && /^[0-9a-f]{64}(  | \*)/ { print substr($0, 67) }' "$manifest" | sort > "$tmp/listed"

tracked_n=$(grep -c . < "$tmp/tracked" || true)
listed_n=$(grep -c . < "$tmp/listed" || true)
total_n=$((tracked_n + 1))

# Guard against a manifest whose lines did not parse at all.
raw_n=$(grep -c . < "$manifest" || true)
if [[ $listed_n -ne $raw_n ]]; then
  echo "ERROR: $((raw_n - listed_n)) line(s) in $manifest are not canonical SHA-256 records." >&2
  exit 1
fi

unlisted=$(comm -23 "$tmp/tracked" "$tmp/listed")
orphaned=$(comm -13 "$tmp/tracked" "$tmp/listed")

unlisted_n=$(printf '%s' "$unlisted" | grep -c . || true)
orphaned_n=$(printf '%s' "$orphaned" | grep -c . || true)

echo "Tracked files            : $total_n (including $manifest itself)"
echo "Manifest entries         : $listed_n"
echo "Expected manifest entries: $tracked_n (tracked files minus the self-excluded manifest)"

if [[ -n $unlisted ]]; then
  echo
  echo "Tracked but NOT in the manifest - these are unverified:" >&2
  printf '  %s\n' $unlisted >&2
fi
if [[ -n $orphaned ]]; then
  echo
  echo "In the manifest but not tracked - stale records:" >&2
  printf '  %s\n' $orphaned >&2
fi

echo
echo "RESULT: manifest coverage - $unlisted_n unlisted, $orphaned_n orphaned"

if [[ $unlisted_n -ne 0 || $orphaned_n -ne 0 ]]; then
  echo "Run: bash scripts/generate_manifest.sh" >&2
  exit 1
fi
