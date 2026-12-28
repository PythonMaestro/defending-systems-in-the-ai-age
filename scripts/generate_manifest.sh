#!/usr/bin/env bash
# Regenerate SHA256SUMS.txt for the repository tree (tracked files only).
set -euo pipefail
cd "$(dirname "$0")/.."

if command -v sha256sum >/dev/null 2>&1; then hash_cmd=(sha256sum)
elif command -v shasum >/dev/null 2>&1; then hash_cmd=(shasum -a 256)
else echo "Need sha256sum or shasum" >&2; exit 1; fi

if git rev-parse --is-inside-work-tree >/dev/null 2>&1; then
  files=$(git ls-files | grep -v '^SHA256SUMS.txt$' | sort)
else
  files=$(find . -type f \
    -not -path './.git/*' -not -path './.venv/*' -not -path './postgresql/node_modules/*' \
    -not -name 'SHA256SUMS.txt' -not -name '.DS_Store' | sed 's|^\./||' | sort)
fi

printf '%s\n' "$files" | tr '\n' '\0' | xargs -0 "${hash_cmd[@]}" > SHA256SUMS.txt
echo "Wrote SHA256SUMS.txt with $(wc -l < SHA256SUMS.txt | tr -d ' ') entries."
