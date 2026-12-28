# Compatibility mapping

The companion payload is published under the **same relative paths** the book and `run_python_labs.py` expect. No file under `labs/`, `postgresql/`, `assessments/`, `evidence/` or `plans/` was moved, renamed or edited.

Two package-root files were renamed, because a GitHub repository root needs its own `README.md` and a repository-wide manifest. Both originals are preserved byte-for-byte.

| Original path in `Defending_Systems_V4G12_Reader_Companion_Candidate.zip` | Path in this repository | SHA-256 | Why |
|---|---|---|---|
| `README.md` | [`docs/v4g12-package-readme.md`](v4g12-package-readme.md) | `2c9f6f6ca64f289f104d3164232f8467b3f92643147f59e1d18c1e35dcfe66ab` | The repository root `README.md` is the new GitHub-facing document described in the book's companion instructions. The original package README is retained unchanged as the authoritative statement of the V4G12 candidate's scope and caveats. |
| `SHA256SUMS.txt` | [`evidence/V4G12_Source_SHA256SUMS.txt`](../evidence/V4G12_Source_SHA256SUMS.txt) | manifest of the 50 package files | The root `SHA256SUMS.txt` now covers the whole repository tree, including the new documentation and scripts. The original 50-entry package manifest is kept as the provenance record and is **never edited**. |

## Unchanged paths

| Path | Files | Status |
|---|---:|---|
| `labs/` | 20 | byte-for-byte identical |
| `postgresql/` | 7 | byte-for-byte identical |
| `assessments/` | 7 | byte-for-byte identical |
| `evidence/` (V4G2, V4G3, V4G12, V4GA) | 12 | byte-for-byte identical |
| `plans/` | 1 | byte-for-byte identical |
| `requirements.txt` | 1 | byte-for-byte identical |
| `run_python_labs.py` | 1 | byte-for-byte identical |

These 49 paths are the preserved payload. With the two renamed entries above
(`README.md` and `SHA256SUMS.txt`) they account for all 51 entries in the
original archive.

The repository's `evidence/` directory holds 13 files at its top level, not 12:
the extra one is the relocated original manifest
[`V4G12_Source_SHA256SUMS.txt`](../evidence/V4G12_Source_SHA256SUMS.txt), which is a
renamed entry listed above rather than a preserved payload file. It is therefore
counted once, in the rename table, and not here.

## Verifying the mapping

```sh
bash scripts/verify_source_integrity.sh
```

This checks all 49 payload entries against `evidence/V4G12_Source_SHA256SUMS.txt`, then separately confirms that `docs/v4g12-package-readme.md` still hashes to the original package `README.md` digest. It exits non-zero if either check fails.

## Added paths

These did not exist in the V4G12 package and are repository additions: the root `README.md`, `SECURITY.md`, `CONTRIBUTING.md`, `CHANGELOG.md`, `.gitignore`, the root `SHA256SUMS.txt`, `.github/workflows/validation.yml`, everything else under `docs/`, everything under `scripts/`, and the newly generated transcripts under `evidence/v4g13-local-rerun/`.

New results are deliberately kept in a separate directory so that the original V4G2, V4G3 and V4G12 transcripts remain distinguishable from any later rerun.
