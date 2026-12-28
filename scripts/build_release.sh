#!/usr/bin/env bash
# Build the reader companion release archive from an explicit allowlist.
# Nothing is included unless it matches a path listed in ALLOW below.
set -euo pipefail
cd "$(dirname "$0")/.."

version="${1:-v1.0.0-rc.1}"
outdir="release"
name="defending-systems-in-the-ai-age-companion-${version}"

# Build from a committed tree, never from working-tree content. `git ls-files`
# lists tracked PATHS but says nothing about whether the file on disk still
# matches the commit, so content is read with `git show <commit>:<path>`.
commit="$(git rev-parse HEAD)"
if [[ -n "$(git status --porcelain)" ]]; then
  if [[ "${ALLOW_DIRTY:-0}" == "1" ]]; then
    echo "WARNING: working tree is dirty; building from commit $commit anyway." >&2
    echo "         Uncommitted changes will NOT be included." >&2
  else
    echo "Refusing to build: working tree is not clean." >&2
    git status --short >&2
    echo "Commit or stash the changes, or set ALLOW_DIRTY=1 to build from $commit." >&2
    exit 1
  fi
fi
echo "Building $version from commit $commit"

# Explicit allowlist of reader-facing files and directories.
ALLOW=(
  README.md
  SECURITY.md
  CONTRIBUTING.md
  CHANGELOG.md
  requirements.txt
  run_python_labs.py
  run_regression_tests.py
  SHA256SUMS.txt
  labs
  tests
  postgresql
  assessments
  evidence
  plans
  docs
  scripts
  .github
  .gitignore
)
# LICENSE is included only once it exists (added after author approval).
[[ -f LICENSE ]] && ALLOW+=(LICENSE)

# Paths that must never appear in a release asset.
DENY_PATTERNS='(^|/)(\.git|\.venv|node_modules|\.env|\.claude)(/|$)|\.(pem|key|p12|pfx)$|Manuscript|Editorial|Independent_Review|Review_Pack'

rm -rf -- "$outdir/$name" "$outdir/$name.zip"
mkdir -p "$outdir/$name"

for path in "${ALLOW[@]}"; do
  [[ -e $path ]] || { echo "Allowlisted path missing: $path" >&2; exit 1; }
  if [[ -d $path ]]; then
    mkdir -p "$outdir/$name/$path"
    # Read committed content for every tracked file, so neither ignored
    # artefacts nor uncommitted working-tree edits can leak in.
    while IFS= read -r f; do
      mkdir -p "$outdir/$name/$(dirname "$f")"
      git show "$commit:$f" > "$outdir/$name/$f"
    done < <(git ls-files "$path")
  else
    git show "$commit:$path" > "$outdir/$name/$path"
  fi
done

# Refuse to ship anything matching the deny list.
if offenders=$(cd "$outdir/$name" && find . -type f | sed 's|^\./||' | grep -nE "$DENY_PATTERNS"); then
  echo "Refusing to build: disallowed paths present:" >&2
  echo "$offenders" >&2
  exit 1
fi

(cd "$outdir" && zip -qr "$name.zip" "$name")

# Record the bare filename so readers can verify in their download directory.
if command -v sha256sum >/dev/null 2>&1; then (cd "$outdir" && sha256sum "$name.zip" > "$name.zip.sha256")
else (cd "$outdir" && shasum -a 256 "$name.zip" > "$name.zip.sha256"); fi

echo "Built $outdir/$name.zip"
echo "Source commit: $commit"
echo "Files: $(cd "$outdir/$name" && find . -type f | wc -l | tr -d ' ')"
cat "$outdir/$name.zip.sha256"

# The ZIP container embeds per-entry modification times, so its hash is NOT
# stable across builds. The payload manifest IS stable and is therefore the
# reproducible build identity. See docs/artifact-authenticity.md.
if command -v sha256sum >/dev/null 2>&1; then
  manifest_hash=$(sha256sum "$outdir/$name/SHA256SUMS.txt" | cut -d' ' -f1)
else
  manifest_hash=$(shasum -a 256 "$outdir/$name/SHA256SUMS.txt" | cut -d' ' -f1)
fi
echo "Manifest SHA-256 (stable build identity): $manifest_hash"
