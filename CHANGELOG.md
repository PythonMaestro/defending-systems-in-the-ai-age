# Changelog

All notable changes to this reader companion repository are recorded here. This file tracks the **repository**, not the book's manuscript.

The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and the project uses [Semantic Versioning](https://semver.org/spec/v2.0.0.html). Published tags are never moved or overwritten.

## [1.0.0-rc.2] — 2026-12-28

Post-`rc.1` review findings. The published `v1.0.0-rc.1` tag and its assets are
unchanged and were never moved; these corrections ship in this tag.

> **Reading the evidence in this repository.** Two distinct states are recorded
> here and must not be conflated:
>
> | | Frozen `v1.0.0-rc.1` | Repository `HEAD` |
> |---|---|---|
> | Tag and assets | Published, immutable, never moved | n/a |
> | Payload | 49 preserved files, 70 manifest entries | 49 preserved files, manifest regenerated from Git |
> | Regression suite | **absent** | `tests/`, `run_regression_tests.py` |
> | Payload-breakdown check | **absent** | `scripts/check_payload_breakdown.py` |
> | `CR-09-review` probe | historical **SURVIVED** | detected by the regression suite |
> | Evidence of record | `evidence/V4GA_Targeted_Probe_Index.csv`, `evidence/V4G12_*`, `evidence/V4G2_*`, `evidence/V4G3_*` | the same files, unchanged, **plus** `evidence/V4G14_*` |
>
> Historical evidence files are never edited. New results are written to new
> files. `evidence/V4G14_Targeted_Probe_Reverification.csv` records both the
> historical result and the new one per probe, and marks the 38 probes that
> were **not** re-executed as `NOT RE-EXECUTED` rather than inferring a result.

### Fixed

- **Documented payload breakdown was off by one.** `docs/compatibility-mapping.md`
  listed 13 preserved files under `evidence/`, which counted the relocated
  original manifest `evidence/V4G12_Source_SHA256SUMS.txt`. That file is a
  renamed entry, not preserved payload. The correct count is **12**, and the
  per-path table now sums to **49** preserved payload files, which with the two
  renamed entries accounts for all 51 original archive entries. The 49/49
  verification itself was always correct; only the prose breakdown was wrong.
- **README download instructions verified the wrong thing.** Section 18 told
  readers to run `shasum -c SHA256SUMS.txt` against a downloaded archive, but
  that manifest ships *inside* the archive and covers the extracted tree. The
  section is now an ordered flow: verify the ZIP against its `.sha256`
  **before extraction**, extract only on success, then verify the extracted
  tree, then verify provenance against the original package.

### Changed

- **`scripts/build_release.sh` builds from committed content, not the working
  tree.** It previously copied files from disk after listing tracked *paths* with
  `git ls-files`, so uncommitted working-tree edits could enter a release archive.
  It now reads content with `git show <commit>:<path>` and refuses to build from a
  dirty tree unless `ALLOW_DIRTY=1` is set explicitly. It also reports the source
  commit and the manifest hash as the stable build identity. `SHA256SUMS.txt` is
  copied from the commit and deliberately **not** regenerated at build time, so the
  committed manifest remains an independent check on the build. *(IR-06)*
- **The PostgreSQL lab is now a required release validation.** The job declares
  `PG_REQUIRED: "true"` and **fails** when a runner cannot execute the lab,
  instead of warning and continuing. It still prints a distinct
  `RESULT: PostgreSQL lab NOT EXECUTED` line, so an environment limitation
  remains distinguishable from a genuine pass — it is simply no longer a
  passing conclusion. A new "Confirm the database lab actually executed" step
  asserts both recorded results are present in the transcripts the job just
  produced, so the job cannot conclude success without them.
- **`actions/upload-artifact` pinned to v6** (`b7c566a772e6b6bfb58ed0dc250532a479d7789f`),
  which runs on Node 24. The previously pinned v5 targeted Node 20 and produced
  a runtime deprecation warning in each of the two jobs that upload transcripts.
  The other four pinned actions were checked and already run on Node 24.

### Added

- `scripts/check_payload_breakdown.py`, run in CI, derives the per-directory
  payload counts from the original manifest and fails if the documented table
  disagrees. It reproduces the off-by-one above as a failure.
- **Regression cover for the surviving `CR-09-review` mutation probe.**
  `tests/test_recovery_gate_reason_codes.py` asserts the *reason codes* that
  the Chapter 19 fixture's own `deny()` helper never checks, and
  `run_regression_tests.py` runs the suite as a CI gate that fails rather than
  skips. The historical probe survived because the fixture asserted only that
  the gate denied, never why; at the mutated boundary a second independent rule
  also fires, so the denial was over-determined and the weakened bound was
  invisible. Investigation evidence is in
  `evidence/V4G14_CR09_Mutation_Investigation_Transcript.txt`. The preserved
  fixture is **not** modified — it still matches the original V4G12 manifest
  byte for byte, and the new tests import it and pin its SHA-256.
- The release allowlist now includes `tests/` and `run_regression_tests.py`, so
  a reader's archive can run the same regression gate CI runs.

#### Independent review remediation (IR-01 … IR-10)

- **`docs/assurance-and-limitations.md`** — states what each reported number
  means and does not mean, bounds the secret scan to the credential patterns it
  actually matches, and lists what has **not** been done (no audit, no signing,
  no provenance attestation, no SLSA claim). Test counts, mutation detection and
  a green CI run are explicitly **not** proof of security. *(IR-07, IR-10)*
- **`docs/postgresql-tenant-trust-boundary.md`** — distinguishes mutable session
  context from authenticated tenant authority, documents nine limits of
  session-variable RLS (pooling, application-role compromise, `BYPASSRLS`, table
  ownership, referential-integrity side channels, operations outside policy
  evaluation), and sets out production tenant-binding architecture. Session-
  variable RLS is no longer described as unconditional isolation. *(IR-01)*
- **`postgresql/trust_boundary_check.sh`** — ten defensive checks on a disposable
  synthetic cluster, now a required CI step. TB-02b and TB-05 deliberately assert
  the *limits* of the pattern. The original lab is unchanged. *(IR-01)*
- **`docs/artifact-authenticity.md`** — separates integrity, publisher
  authentication, signatures, provenance and reproducible builds. No SLSA or
  certification claim is made. Records that the payload is **content-reproducible**
  but the ZIP archive is **not bit-reproducible**, because ZIP entries embed
  modification times; the payload manifest is the stable build identity. *(IR-06, IR-08)*
- **`docs/cr09-mutation-classification.md`** — states the explicit preconditions
  (P1–P6) behind the `CR-09-review` eligibility-equivalence claim, separates the
  structural argument from the bounded empirical searches (9,792 differential and
  722,600 boundary configurations), and **withdraws** the earlier claim that the
  new assertion removes over-determination — it documents it instead. The
  historical 38/39 outcome is unchanged. *(IR-03, IR-04)*
- **`evidence/V4G15_CR09_Semantic_Separation_Transcript.txt`** — new evidence file
  showing the reason-code assertions kill the mutant **without** fixture-digest
  verification (semantic-only: 8/8 pass vs. 3 failures), and reporting integrity
  and semantic failures separately. Corrects the failure count from 3 to the
  observed **4** (1 integrity + 3 semantic). Historical evidence files are
  unedited. *(IR-04)*
- **`scripts/verify_release.sh`** — selects exactly one checksum utility instead of
  running both platform alternatives, fails closed, and cannot extract an archive
  that did not verify. README §11/§18, `docs/getting-started.md` and
  `docs/reproducibility.md` updated to match. *(IR-02)*
- **Verification could pass without checking the requested archive.** The IR-02
  entry above claimed the helper "cannot extract an archive that did not verify".
  That claim was too strong, and the follow-up review was right to reject it. The
  script ran `sha256sum -c "$archive.sha256"`, which delegates the decision to the
  checksum file: if that file lists only *other* files, and those files are present
  and match, the utility reports `OK` and exits `0` — and the archive the reader
  asked about is never read at all. With `--extract`, an entirely unverified
  archive was then unpacked. Reproduced locally with synthetic files before the
  fix.

  `scripts/verify_release.sh` no longer delegates. It parses the checksum file
  itself, requires **exactly one** record naming the requested archive (matched on
  basename), computes that archive's digest in-script, and compares. Verification
  fails if no valid matching record exists, if more than one does, or if the
  computed digest differs. It refuses missing checksum files, empty or record-free
  files, and checksum files whose records are all unusable — including non-canonical
  formats such as BSD `SHA256 (f) = d`. A malformed line unrelated to the requested
  archive may be ignored with a diagnostic message rather than failing the run.
  Extraction begins only after the requested archive has itself passed; if
  extraction fails after that point, partial files may remain.

  Reader instructions carried the same defect and are corrected: README §18 now
  leads with the helper and, for the manual fallback, has readers compare digests
  directly instead of running `sha256sum -c` on a detached checksum file. README
  §11 and §18 Step 3 keep `-c`, which is correct there — `SHA256SUMS.txt` is a
  genuine multi-file manifest.

  Pinned by **`scripts/verify_release_tests.sh`**, 22 regression cases over
  synthetic local archives, gated in CI. The suite was mutation-tested against the
  pre-fix script, which it fails. *(IR-02A)*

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

[1.0.0-rc.2]: https://github.com/PythonMaestro/defending-systems-in-the-ai-age/releases/tag/v1.0.0-rc.2
[1.0.0-rc.1]: https://github.com/PythonMaestro/defending-systems-in-the-ai-age/releases/tag/v1.0.0-rc.1
