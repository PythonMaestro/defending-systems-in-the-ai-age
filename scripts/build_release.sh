#!/usr/bin/env bash
# Build the reader companion release archive from an explicit allowlist.
# Nothing is included unless it matches a path listed in ALLOW below.
set -euo pipefail
cd "$(dirname "$0")/.."

version="${1:-v1.0.0-rc.1}"
outdir="release"
name="defending-systems-in-the-ai-age-companion-${version}"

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
    # Copy only files git tracks, so ignored artefacts can never leak in.
    while IFS= read -r f; do
      mkdir -p "$outdir/$name/$(dirname "$f")"
      cp "$f" "$outdir/$name/$f"
    done < <(git ls-files "$path")
  else
    cp "$path" "$outdir/$name/$path"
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
echo "Files: $(cd "$outdir/$name" && find . -type f | wc -l | tr -d ' ')"
cat "$outdir/$name.zip.sha256"
