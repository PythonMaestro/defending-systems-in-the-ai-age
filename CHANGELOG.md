# Changelog

All notable changes to this reader companion repository are recorded here. This file tracks the **repository**, not the book's manuscript.

The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and the project uses [Semantic Versioning](https://semver.org/spec/v2.0.0.html). Published tags are never moved or overwritten.

## [Unreleased]

Nothing yet.

## [1.0.0-rc.1] — 2026-12-28

First public reader-companion release candidate, built from companion package **V4G12** (`Defending_Systems_V4G12_Reader_Companion_Candidate.zip`, SHA-256 `acbb3edc9a7e9ff3a65b6d7464b2bf79ffc1a0faac772ccd6cfb6c9c5bf9cee0`).

This is a **prerelease**. `v1.0.0` is reserved for the final companion after independent review and author approval.

### Added

- Repository scaffolding: `README.md`, `SECURITY.md`, `CONTRIBUTING.md`, this changelog, `.gitignore`.
- Reader documentation under `docs/`: getting started, lab guide, security assessment guide, reproducibility notes, and the compatibility mapping for the two renamed package files.
- `scripts/verify_source_integrity.sh` — verifies the companion payload byte-for-byte against the original V4G12 manifest.
- `scripts/check_counts.py` — asserts the documented baselines (20 / 715 / 40 / 373 / 22 / 39 probes) against the shipped data files.
- `scripts/generate_manifest.sh` — regenerates the repository `SHA256SUMS.txt`.
- `scripts/build_release.sh` — builds the release archive from an explicit allowlist of reader-facing files.
- `LICENSE` — MIT License for the companion source code, with an explicit scope boundary reserving all rights in the book's manuscript, prose, artwork and diagrams. Applied with author approval on 2026-12-28.
- `.github/workflows/validation.yml` — least-privilege validation workflow covering Python compilation and execution, dependency and manifest integrity, data-structure and identifier consistency, documentation checks, secret scanning, and a disposable PostgreSQL job.
- `evidence/v4g13-local-rerun/` — newly generated local rerun transcripts, kept separate from the original V4G2/V4G3/V4G12 records.
- `evidence/V4G12_Source_SHA256SUMS.txt` — the original V4G12 manifest, retained unmodified for provenance.

### Changed

- The V4G12 package payload is published under its original relative paths. Two files were renamed, with a compatibility mapping in `docs/compatibility-mapping.md`:
  - package `README.md` → `docs/v4g12-package-readme.md` (byte-for-byte; the repository root `README.md` is the new GitHub-facing document)
  - package `SHA256SUMS.txt` → `evidence/V4G12_Source_SHA256SUMS.txt` (byte-for-byte; the root `SHA256SUMS.txt` now covers the full repository tree)

### Unchanged

- All 49 companion payload files under `labs/`, `postgresql/`, `assessments/`, `evidence/` and `plans/`, plus `requirements.txt` and `run_python_labs.py`, are byte-for-byte identical to the V4G12 package. No fixture source, pinned dependency version or recorded transcript was modified.

### Verified locally on 2026-12-28

Environment: macOS 26.5.1 x86-64, Python 3.12.13, SQLite 3.50.4, `cryptography` 50.0.0, Node v24.18.1, npm 11.16.0, PostgreSQL 18.4, `pg` 8.16.3.

| Validation | Expected | Observed |
|---|---:|---:|
| Python programs | 20 | 20 |
| Local Python test methods | 715 | 715 |
| PostgreSQL checks | 36 | 36 |
| Selected policy mutations detected | 5 | 5 |
| Threat families | 40 | 40 |
| Proposed assessment scenarios (all OPEN) | 373 | 373 |
| Requirement groups (all OPEN) | 22 | 22 |
| Payload files matching original manifest | 49 | 49 |

### Known limitations in this release

- All 373 assessment scenarios and all 22 requirement groups remain **OPEN**. No production assessment has been executed.
- The 40 mapped threat families are not exhaustive.
- The historical targeted probe index records 38 detected of 39 selected reproductions, one survived. The full historical 918-mutant campaign is **not** included and its reproduction is **not** claimed.
- The PostgreSQL rerun used PostgreSQL 18.4, not the reference 16.16, and Node v24.18.1, not the reference 24.24.0. All 36 checks and all 5 mutation detections still passed.
- Python 3.12.13 and SQLite 3.50.4 differ from the reference 3.12.16 and 3.55.0.
- `cryptography==50.0.0` publishes arm64-only macOS wheels; on x86-64 macOS it builds from source and requires rustc ≥ 1.83 and OpenSSL 3.
- The book's publication status, retail links and ISBN are not asserted.

[Unreleased]: https://github.com/PythonMaestro/defending-systems-in-the-ai-age/compare/v1.0.0-rc.1...HEAD
[1.0.0-rc.1]: https://github.com/PythonMaestro/defending-systems-in-the-ai-age/releases/tag/v1.0.0-rc.1
