#!/usr/bin/env bash
# Regression tests for scripts/verify_release.sh (finding IR-02A).
#
# Everything here is synthetic and local: small text files named *.zip and
# hand-written .sha256 records. Nothing is downloaded, and no real release
# archive is required. All work happens in a temporary directory that is
# removed on exit.
#
#   bash scripts/verify_release_tests.sh
#
# Exit 0 if every case behaves as specified, 1 otherwise.
set -uo pipefail

here="$(cd "$(dirname "$0")" && pwd)"
VERIFY="$here/verify_release.sh"
[[ -f $VERIFY ]] || { echo "ERROR: $VERIFY not found" >&2; exit 2; }

work="$(mktemp -d)"
trap 'rm -rf "$work"' EXIT
cd "$work"

passed=0
failed=0

# digest_of <file> - uses whichever utility exists, same selection as the verifier
if command -v sha256sum >/dev/null 2>&1; then
  digest_of() { sha256sum -- "$1" | cut -d' ' -f1; }
else
  digest_of() { shasum -a 256 -- "$1" | cut -d' ' -f1; }
fi

# case <name> <expected_exit> <must_not_extract|may_extract> <dir> [args...]
run_case() {
  local name="$1" want_exit="$2" extract_rule="$3" dir="$4"; shift 4
  local out rc
  out="$(cd "$dir" && bash "$VERIFY" "$@" 2>&1)"; rc=$?
  local ok=1 why=""
  if [[ $rc -ne $want_exit ]]; then ok=0; why="expected exit $want_exit, got $rc"; fi
  if [[ $ok -eq 1 && $extract_rule == "must_not_extract" ]]; then
    if [[ -e "$dir/payload_src" ]]; then ok=0; why="extraction happened but must not have"; fi
  fi
  if [[ $ok -eq 1 && $extract_rule == "must_extract" ]]; then
    if [[ ! -e "$dir/payload_src" ]]; then ok=0; why="extraction did not happen"; fi
  fi
  if [[ $ok -eq 1 ]]; then
    printf 'PASS %-52s (exit %d)\n' "$name" "$rc"; passed=$((passed+1))
  else
    printf 'FAIL %-52s %s\n' "$name" "$why"; failed=$((failed+1))
    echo "$out" | sed 's/^/       | /'
  fi
}

# A real, if tiny, zip so that --extract has something valid to open.
mkzip() { # mkzip <dir>
  mkdir -p "$1"; ( cd "$1" && mkdir -p payload_src && echo "synthetic lab content" > payload_src/file.txt \
    && zip -qr app.zip payload_src && rm -rf payload_src ); }

# ---------------------------------------------------------------- 1. happy path
d=c01; mkzip $d; (cd $d && echo "$(digest_of app.zip)  app.zip" > app.zip.sha256)
run_case "valid digest, matching record" 0 may_extract $d app.zip

# ---------------------------------------------- 2. the IR-02A defect: unrelated
# The checksum file lists ONLY an unrelated file, and that file is PRESENT and
# CORRECT. "sha256sum -c" would exit 0 here without ever touching app.zip.
d=c02; mkzip $d
(cd $d && echo "decoy content" > decoy.txt && echo "$(digest_of decoy.txt)  decoy.txt" > app.zip.sha256)
run_case "record names only an unrelated file (IR-02A)" 2 must_not_extract $d app.zip --extract

# ------------------------------------------------------------- 3. wrong digest
d=c03; mkzip $d
(cd $d && echo "0000000000000000000000000000000000000000000000000000000000000000  app.zip" > app.zip.sha256)
run_case "incorrect digest" 1 must_not_extract $d app.zip --extract

# --------------------------------------------------------- 4. malformed digest
d=c04; mkzip $d; (cd $d && echo "deadbeef  app.zip" > app.zip.sha256)
run_case "malformed digest (too short)" 2 must_not_extract $d app.zip --extract

d=c05; mkzip $d; (cd $d && echo "$(digest_of app.zip | tr 'a-f' 'A-F')  app.zip" > app.zip.sha256)
run_case "malformed digest (uppercase hex)" 2 must_not_extract $d app.zip --extract

d=c06; mkzip $d; (cd $d && echo "zzzzzzzzzzzzzzzzzzzzzzzzzzzzzzzzzzzzzzzzzzzzzzzzzzzzzzzzzzzzzzzz  app.zip" > app.zip.sha256)
run_case "malformed digest (non-hex)" 2 must_not_extract $d app.zip --extract

# ------------------------------------------------------- 5. ambiguous records
d=c07; mkzip $d
(cd $d && { echo "$(digest_of app.zip)  app.zip"; echo "$(digest_of app.zip)  app.zip"; } > app.zip.sha256)
run_case "duplicate records for the archive" 2 must_not_extract $d app.zip --extract

d=c08; mkzip $d
(cd $d && { echo "$(digest_of app.zip)  app.zip"
            echo "0000000000000000000000000000000000000000000000000000000000000000  app.zip"; } > app.zip.sha256)
run_case "conflicting records for the archive" 2 must_not_extract $d app.zip --extract

# ----------------------------------------------------- 6. unexpected formats
d=c09; mkzip $d; (cd $d && echo "SHA256 (app.zip) = $(digest_of app.zip)" > app.zip.sha256)
run_case "BSD-style format" 2 must_not_extract $d app.zip --extract

d=c10; mkzip $d; (cd $d && printf '' > app.zip.sha256)
run_case "empty checksum file" 2 must_not_extract $d app.zip --extract

d=c11; mkzip $d; (cd $d && printf '# only a comment\n\n' > app.zip.sha256)
run_case "checksum file with no records" 2 must_not_extract $d app.zip --extract

d=c12; mkzip $d; (cd $d && echo "not a checksum file at all" > app.zip.sha256)
run_case "free text instead of a checksum" 2 must_not_extract $d app.zip --extract

# ------------------------------------------------------------ 7. missing input
d=c13; mkzip $d; (cd $d && rm -f app.zip.sha256)
run_case "missing .sha256 file" 2 must_not_extract $d app.zip --extract

d=c14; mkdir -p $d
run_case "missing archive" 2 must_not_extract $d nope.zip

d=c15; mkzip $d
run_case "no arguments" 2 must_not_extract $d

d=c16; mkzip $d; (cd $d && echo "$(digest_of app.zip)  app.zip" > app.zip.sha256)
run_case "unknown option" 2 must_not_extract $d app.zip --wat

# ------------------------------------------------- 8. accepted valid variants
d=c17; mkzip $d; (cd $d && echo "$(digest_of app.zip) *app.zip" > app.zip.sha256)
run_case "binary-mode separator ' *'" 0 may_extract $d app.zip

d=c18; mkzip $d; (cd $d && echo "$(digest_of app.zip)  release/v1/app.zip" > app.zip.sha256)
run_case "record carries a path prefix" 0 may_extract $d app.zip

d=c19; mkzip $d
(cd $d && { echo "# release manifest"; echo ""
            echo "1111111111111111111111111111111111111111111111111111111111111111  other.txt"
            echo "$(digest_of app.zip)  app.zip"
            echo "2222222222222222222222222222222222222222222222222222222222222222  notes.md"; } > app.zip.sha256)
run_case "archive listed among other records" 0 may_extract $d app.zip

# --------------------------------------------------------- 9. extraction gate
d=c20; mkzip $d; (cd $d && echo "$(digest_of app.zip)  app.zip" > app.zip.sha256)
out=$(cd $d && bash "$VERIFY" app.zip --extract 2>&1); rc=$?
if [[ $rc -eq 0 && -d "$d/payload_src" ]]; then
  printf 'PASS %-52s (exit 0)\n' "extraction proceeds after verification"; passed=$((passed+1))
else
  printf 'FAIL %-52s rc=%s\n' "extraction proceeds after verification" "$rc"; failed=$((failed+1))
  echo "$out" | sed 's/^/       | /'
fi

d=c21; mkzip $d; (cd $d && echo "$(digest_of app.zip)  app.zip" > app.zip.sha256 && mkdir -p app)
out=$(cd $d && bash "$VERIFY" app.zip --extract 2>&1); rc=$?
if [[ $rc -eq 2 ]]; then
  printf 'PASS %-52s (exit 2)\n' "refuses to overwrite an existing target"; passed=$((passed+1))
else
  printf 'FAIL %-52s rc=%s\n' "refuses to overwrite an existing target" "$rc"; failed=$((failed+1))
fi

# -------------------------------------------- 10. tampered archive, right name
d=c22; mkzip $d
(cd $d && echo "$(digest_of app.zip)  app.zip" > app.zip.sha256 && echo "tampered" >> app.zip)
run_case "archive modified after the record was made" 1 must_not_extract $d app.zip --extract

echo
if [[ $failed -eq 0 ]]; then
  echo "RESULT: package verifier - $passed passed, $failed failed"
  exit 0
else
  echo "RESULT: package verifier - $passed passed, $failed failed"
  exit 1
fi
