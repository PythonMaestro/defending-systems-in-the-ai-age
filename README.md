# Defending Systems in the AI Age

**Engineering Secure Applications, Cloud Infrastructure, and Autonomous AI Systems Against Modern Cyber Threats**

Ajeet Kumar Chakrawarty · *The Cyber Resilience Engineering Series*, Book 1

Official reader companion repository · companion version **V4G12** · repository release candidate **v1.0.0-rc.1**

> **Status.** This is a reader-release *candidate*. The book's publication status, retail links and ISBN are not asserted anywhere in this repository. See [Known limitations](#14-known-limitations).

---

## 1. Purpose of this repository

This repository is the reader companion to *Defending Systems in the AI Age*. It contains the exact defensive teaching fixtures referenced by the book, the isolated PostgreSQL row-level-security exercise, the threat-to-defense traceability data, the assessment scenario catalogue, and the recorded local test evidence.

It exists so that a reader can:

- run the same programs the book discusses, offline, and observe the same results;
- verify by hash that the code they are running is the code the book describes;
- see precisely which claims are backed by executed local tests and which remain open, proposed assessment work.

HarborDesk is a **fictional teaching architecture**. Nothing here is a product, a deployment template, a penetration-testing tool, or a production configuration.

## 2. Intended audience

Application and platform engineers, security engineers, cloud and infrastructure engineers, AI/ML engineers building LLM and agent systems, and technical reviewers who want to check the book's claims rather than take them on trust. Readers are expected to be comfortable with Python, SQL and a Unix shell.

## 3. What this repository is not

- Not a vulnerability scanner, exploit kit, or offensive tooling.
- Not a verification of any deployed, cloud-managed or production system.
- Not a completed assessment programme. The 373 scenarios and 22 requirement groups are **proposed and OPEN**, not passed tests.

## 4. Book chapter to laboratory mapping

Chapter numbers below are the ones declared by the fixture filenames and their own module docstrings. Test counts are the locally executed, passing `unittest` methods recorded in [`evidence/V4G3_Local_Test_Index.csv`](evidence/V4G3_Local_Test_Index.csv).

| Chapter | Laboratory | Defensive focus | Local tests |
|---:|---|---|---:|
| 4 | [`labs/HarborDesk_Chapter04_Authorization_Lab_v0.1.py`](labs/HarborDesk_Chapter04_Authorization_Lab_v0.1.py) | Identity, authentication and authorization decisions | 13 |
| 5 | [`labs/HarborDesk_Chapter05_API_Lab_v0.1.py`](labs/HarborDesk_Chapter05_API_Lab_v0.1.py) | Web application and API security (isolated WSGI + SQLite, no listening socket) | 24 |
| 6 | [`labs/HarborDesk_Chapter06_Isolation_Lab_v0.1.py`](labs/HarborDesk_Chapter06_Isolation_Lab_v0.1.py) | Multi-tenant SaaS isolation, constraints, cache and queued reads | 19 |
| 6 | [`postgresql/`](postgresql/) | PostgreSQL 16 row-level security, pooling and policy boundaries | 36 database checks (see §8) |
| 7 | [`labs/Chapter_07_Data_Secrets_Encryption_Lab.py`](labs/Chapter_07_Data_Secrets_Encryption_Lab.py) | Secrets handling and encryption | 22 |
| 8 | [`labs/Chapter_08_Infrastructure_Boundaries_Lab.py`](labs/Chapter_08_Infrastructure_Boundaries_Lab.py) | Cloud and network boundary policy (no sockets or cloud calls) | 34 |
| 9 | [`labs/HarborDesk_Chapter09_Release_Policy_Lab_v0.1.py`](labs/HarborDesk_Chapter09_Release_Policy_Lab_v0.1.py) | Software supply-chain and release gates | 37 |
| 10 | [`labs/HarborDesk_Chapter10_Developer_Agent_Policy_Lab_v0.2.py`](labs/HarborDesk_Chapter10_Developer_Agent_Policy_Lab_v0.2.py) | AI-generated code security, developer-agent capability limits | 42 |
| 11 | [`labs/HarborDesk_Chapter11_Model_Boundary_Lab_v0.1.py`](labs/HarborDesk_Chapter11_Model_Boundary_Lab_v0.1.py) | LLM security and prompt-injection defense at the model boundary | 36 |
| 12 | [`labs/HarborDesk_Chapter12_Retrieval_Boundary_Lab_v0.1.py`](labs/HarborDesk_Chapter12_Retrieval_Boundary_Lab_v0.1.py) | RAG and retrieval security, memory isolation | 44 |
| 13 | [`labs/HarborDesk_Chapter13_Tool_Gateway_Lab_v0.1.py`](labs/HarborDesk_Chapter13_Tool_Gateway_Lab_v0.1.py) | MCP and external tool security (policy fixture, not an MCP implementation) | 51 |
| 14 | [`labs/HarborDesk_Chapter14_Autonomous_Action_Lab_v0.1.py`](labs/HarborDesk_Chapter14_Autonomous_Action_Lab_v0.1.py) | Autonomous AI agent action boundaries and approval | 51 |
| 15 | [`labs/HarborDesk_Chapter15_Independent_Verification_Lab_v0.1.py`](labs/HarborDesk_Chapter15_Independent_Verification_Lab_v0.1.py) | Social-engineering prevention and independent business verification | 43 |
| 16 | [`labs/HarborDesk_Chapter16_Detection_Lab_v0.2.py`](labs/HarborDesk_Chapter16_Detection_Lab_v0.2.py) | Security monitoring and detection | 58 |
| 17 | [`labs/HarborDesk_Chapter17_AI_Triage_Lab_v0.1.py`](labs/HarborDesk_Chapter17_AI_Triage_Lab_v0.1.py) | Deterministic security triage (not an LLM or response executor) | 46 |
| 18 | [`labs/HarborDesk_Chapter18_Verification_Lab_v0.1.py`](labs/HarborDesk_Chapter18_Verification_Lab_v0.1.py) | Independent control verification and release evidence | 48 |
| 19 | [`labs/HarborDesk_Chapter19_Recovery_Gate_Lab_v0.1.py`](labs/HarborDesk_Chapter19_Recovery_Gate_Lab_v0.1.py) | Incident response and recovery gating | 50 |
| 20 | [`labs/HarborDesk_Chapter20_Continuous_Assurance_Lab_v0.2.py`](labs/HarborDesk_Chapter20_Continuous_Assurance_Lab_v0.2.py) | Continuous security assurance | 46 |
| cross-chapter | [`labs/Architecture_Defensive_Fixtures.py`](labs/Architecture_Defensive_Fixtures.py) | Supplemental architecture-level defensive fixtures | 17 |
| cross-chapter | [`labs/HarborDesk_Composed_Defense_Lab_v0.3.py`](labs/HarborDesk_Composed_Defense_Lab_v0.3.py) | Composed policy checks across controls | 25 |
| cross-chapter | [`labs/MCP_Request_State_Fixture.py`](labs/MCP_Request_State_Fixture.py) | `requestState` integrity and one-time continuation | 9 |
| | | **Total** | **715** |

Chapters 1–3 are conceptual and ship no executable fixture. Full defensive coverage, including the topics without a dedicated fixture, is mapped in [`assessments/V4G4_Threat_Defense_Traceability.csv`](assessments/V4G4_Threat_Defense_Traceability.csv).

## 5. Repository directory guide

| Path | Contents |
|---|---|
| [`labs/`](labs/) | The twenty Python defensive teaching fixtures, byte-for-byte as referenced by the book. |
| [`run_python_labs.py`](run_python_labs.py) | Hash-checks and runs all twenty programs, asserting the recorded per-program test counts. |
| [`run_regression_tests.py`](run_regression_tests.py) | Runs the regression suite in [`tests/`](tests/) and fails on any missing or failing assertion. |
| [`tests/`](tests/) | Post-release regression assertions that the preserved fixtures' own tests do not make. Not teaching fixtures. |
| [`postgresql/`](postgresql/) | Disposable PostgreSQL row-level-security exercise, locked npm manifest and instructions. |
| [`assessments/`](assessments/) | 40 threat-family mappings, 373 proposed scenarios, 22 requirement groups, criteria, run-record template, identifier index. |
| [`evidence/`](evidence/) | Original V4G2/V4G3/V4G12 transcripts and indexes, plus `v4g13-local-rerun/` containing newly generated results kept separate from the originals. |
| [`plans/`](plans/) | Chapter 9 delivery-control and evidence plan referenced by the book. |
| [`docs/`](docs/) | Getting started, lab guide, assessment guide, reproducibility notes, the compatibility mapping, and the scope-and-limitations documents listed in §5.1. |
| [`scripts/`](scripts/) | Integrity verification, baseline and payload-breakdown checks, manifest generation, and release packaging. |
| [`SHA256SUMS.txt`](SHA256SUMS.txt) | Integrity manifest for the repository tree. |
| [`evidence/V4G12_Source_SHA256SUMS.txt`](evidence/V4G12_Source_SHA256SUMS.txt) | The original, unmodified V4G12 package manifest, retained for provenance. |

### 5.1 Scope and limitations

Read these before quoting any result from this repository. Each states what the
corresponding evidence does **and does not** establish.

| Document | Covers |
|---|---|
| [`docs/assurance-and-limitations.md`](docs/assurance-and-limitations.md) | What the test counts, mutation results, CI status and secret scan actually mean; what has **not** been done |
| [`docs/postgresql-tenant-trust-boundary.md`](docs/postgresql-tenant-trust-boundary.md) | Mutable session context vs. authenticated tenant authority; nine documented limits of session-variable RLS; production tenant-binding architecture |
| [`docs/artifact-authenticity.md`](docs/artifact-authenticity.md) | Checksums vs. publisher authentication, signatures, provenance and reproducible builds |
| [`docs/cr09-mutation-classification.md`](docs/cr09-mutation-classification.md) | Why the `CR-09-review` probe survived, the preconditions behind its eligibility-equivalence, and what the regression suite proves |

Summarised in one line: **a result is a statement about the conditions that were
tested.** Passing tests, detected mutations, a matching checksum and a green CI run
are not proof of security.

## 6. Installation requirements

| Requirement | Reference version (author's environment) | Notes |
|---|---|---|
| Python | 3.12.16 | 3.12.x expected; install via `uv`. |
| `uv` | any recent release | Python environment and package manager. |
| `cryptography` | 50.0.0 (pinned) | The only direct Python dependency. |
| PostgreSQL server tools | 16.x (`postgres`, `initdb`, `pg_ctl`) | Only for the optional database exercise. |
| Node.js | 24.24.0 | Only for the optional database exercise. |
| npm | ships with Node | Used with the committed lockfile via `npm ci`. |

No cloud account, API key, service endpoint or network access is required to run the Python fixtures once dependencies are installed.

## 7. Python setup using `uv`

From the repository root:

```sh
uv venv --python 3.12
uv pip install -r requirements.txt
.venv/bin/python run_python_labs.py
```

On Windows the interpreter is `.venv\Scripts\python.exe`.

`requirements.txt` pins the single directly used dependency. It is **not** a full platform-specific supply-chain lock; review transitive dependencies before use in your own environment. See [`docs/reproducibility.md`](docs/reproducibility.md) for a known x86-64 macOS build constraint.

## 8. PostgreSQL laboratory setup

Read [`postgresql/README.md`](postgresql/README.md) first. Run it only in a clean, disposable development environment, as an unprivileged OS user.

```sh
cd postgresql
npm ci --ignore-scripts
PG_BIN="$(pg_config --bindir)" bash run_lab.sh
PG_BIN="$(pg_config --bindir)" python mutation_check.py
```

The runner creates its own temporary cluster, selects a free port, binds **exclusively to loopback**, uses random SCRAM credentials held in a mode-0700 directory, and shuts down and deletes the cluster on exit. There is no external host or credential argument.

**Never point this exercise at an existing or production database.**

`mutation_check.py` deliberately perturbs five policy definitions and asserts that the suite detects each one — it demonstrates that the checks have teeth, rather than merely passing.

## 9. Running individual labs

Every fixture is self-contained and runs under the same interpreter:

```sh
.venv/bin/python labs/HarborDesk_Chapter13_Tool_Gateway_Lab_v0.1.py
```

Each prints a standard `unittest` summary. The expected per-program count is the `tests_passed` column of [`evidence/V4G3_Local_Test_Index.csv`](evidence/V4G3_Local_Test_Index.csv).

## 10. Running the complete offline test suite

```sh
.venv/bin/python run_python_labs.py
```

The runner refuses to report success unless, for all twenty programs, the file hash matches the recorded index, the process exits zero, the `unittest` summary reports `OK`, and the observed test count equals the recorded count. A failure, a missing program or a changed file is **not** a pass.

Expected final line:

```
RESULT: 715 passing local test methods, 20/20 programs matched
```

## 11. Verifying file integrity

Repository tree:

```sh
# Select exactly one checksum utility for this system. Do not run both.
if command -v sha256sum >/dev/null 2>&1; then SHACHECK=(sha256sum -c --)
elif command -v shasum  >/dev/null 2>&1; then SHACHECK=(shasum -a 256 -c --)
else echo "No SHA-256 utility found - cannot verify; stop here."; SHACHECK=(false)
fi

"${SHACHECK[@]}" SHA256SUMS.txt
```

To confirm the companion payload is byte-for-byte identical to the original V4G12 package:

```sh
bash scripts/verify_source_integrity.sh
```

This checks the 49 payload files against the original, unmodified manifest in `evidence/V4G12_Source_SHA256SUMS.txt`. Hashes prove byte integrity, not a trusted publication signature.

## 12. Using the threat-assessment matrices

1. Read the chapter, then its row in [`assessments/V4G4_Threat_Defense_Traceability.csv`](assessments/V4G4_Threat_Defense_Traceability.csv).
2. Use [`assessments/V4G7_Identifier_Index.csv`](assessments/V4G7_Identifier_Index.csv) and the unified ledger to locate the scoped proposed case.
3. Adapt its row-specific acceptance criteria to an authorized, isolated environment. Freeze the actual boundary, revision, expected decisions and observation coverage **before** testing.
4. Copy [`assessments/V4G6_Assessment_Run_Record_Template.csv`](assessments/V4G6_Assessment_Run_Record_Template.csv) to record outcomes, evidence and reviewer. **Do not turn missing evidence into a PASS.**
5. Evaluate requirement-group coverage separately; candidate links do not prove complete requirements.

Full guidance: [`docs/security-assessment-guide.md`](docs/security-assessment-guide.md).

## 13. What the local results mean

| Figure | Value | What it means |
|---|---:|---|
| Python programs | 20 | Shipped, hash-pinned teaching fixtures. |
| Local Python tests | 715 | `unittest` methods that pass offline, in-process, on synthetic fixtures. |
| PostgreSQL checks | 36 | Assertions against a disposable local cluster. |
| Selected policy mutations detected | 5 of 5 | Deliberate policy defects the suite caught. |
| Threat families | 40 | Mapped families — **not exhaustive**. |
| Proposed assessment scenarios | 373 | **All OPEN.** Proposed plan, not completed tests. |
| Requirement groups | 22 | **All OPEN** (21 OPEN, 1 OPEN FEATURE GATE). |

These are **local fixture results**. They model separate components and assumptions. They do not demonstrate a running service, a cloud-managed database, application membership, production authorization, or any deployed system.

### Historical mutation testing

The targeted historical probe index records **38 detected of 39 selected reproductions — one survived** ([`evidence/V4GA_Targeted_Probe_Index.csv`](evidence/V4GA_Targeted_Probe_Index.csv)). This repository does **not** contain the full historical 918-mutant campaign or its private reproducibility archive, and reproduction of that campaign is **not claimed**.

## 14. Known limitations

- The book's publication status, retail availability, ISBN and purchase links are **not asserted** here.
- All 373 scenarios and all 22 requirement groups are OPEN. No production assessment has been executed.
- The 40 mapped threat families are not exhaustive.
- Local results cover isolated fixtures only — no PgBouncer, cloud-managed database, application membership or production access path is tested.
- `requirements.txt` pins the direct dependency only, not the transitive supply chain.
- `cryptography==50.0.0` publishes **arm64-only** macOS wheels; on x86-64 macOS it must build from source and requires rustc ≥ 1.83 and OpenSSL 3. See [`docs/reproducibility.md`](docs/reproducibility.md).
- Assessment files retain historical editorial mapping fields to avoid silently altering provenance; the identifier index includes some historical identifiers whose source material is not distributed.
- Historical evidence is not a warranty or production assurance.

## 15. Authorized use

This repository is for **defensive** cybersecurity education.

- Run the exercises only against synthetic data, offline fixtures, or environments you are explicitly authorized to test.
- Do not run the PostgreSQL lab against an existing, shared or production database.
- Do not use live credentials, real tenant data, or customer information.
- Do not adapt the material for unauthorized scanning, persistence, evasion, credential collection or any offensive activity against systems you do not own and have written permission to test.

Teaching code is optimized for clarity of a single idea, not for production hardening. Do not copy fixtures — particularly the lab's bootstrap role handling — into production.

## 16. Versioning and releases

Repository releases are tagged `vMAJOR.MINOR.PATCH`, with prereleases suffixed `-rc.N`.

- `v1.0.0-rc.1` — first public reader-companion release candidate, built from companion package V4G12.
- `v1.0.0` is **reserved** for the final companion after independent review and author approval.

Published tags are never moved or overwritten. Release assets are generated from an explicit allowlist of reader-facing files and ship with SHA-256 checksums. See [`CHANGELOG.md`](CHANGELOG.md).

**The published `v1.0.0-rc.1` asset is a frozen snapshot, not the current tree.** It does not contain `tests/`, `run_regression_tests.py` or `scripts/check_payload_breakdown.py`, all of which were added after it was cut. If you downloaded `rc.1` and want the corrections, clone the repository instead, or wait for the next tag. The unreleased-changes table in [`CHANGELOG.md`](CHANGELOG.md) lists exactly what differs.

## 17. Reporting a security issue

Please report suspected vulnerabilities in this companion code privately — see [`SECURITY.md`](SECURITY.md). Do not open a public issue for an unfixed vulnerability.

## 18. Downloading the companion

Download **both** assets from this repository's [Releases](https://github.com/PythonMaestro/defending-systems-in-the-ai-age/releases) page: the companion archive and its `.sha256` checksum file.

**Verify the archive before extracting it.** A corrupted or tampered archive should be rejected before any of its contents reach your filesystem.

### Step 1 — verify the downloaded ZIP (before extraction)

The reliable way is the helper script, which verifies the archive **you asked
about** and extracts only on success:

```sh
VERSION="v1.0.0-rc.1"
ARCHIVE="defending-systems-in-the-ai-age-companion-$VERSION.zip"

bash scripts/verify_release.sh "$ARCHIVE"
```

Set `VERSION` to the release tag you actually downloaded. The helper lives in this
repository (`scripts/verify_release.sh`), so run it from a clone, or from a copy
downloaded alongside the archive. It is also present inside the archive — but that
copy is only reachable *after* extraction, which is too late to gate on.

Expect exactly one line naming your archive, then a pass line:

```
defending-systems-in-the-ai-age-companion-v1.0.0-rc.1.zip: OK (3f2a…)
Verification passed.
```

The verifier requires exactly one valid checksum record matching the requested
archive. It independently computes and compares the archive's SHA-256 digest.
Verification fails if no valid matching record exists, multiple valid matching
records exist, or the computed digest differs. Malformed unrelated records may be
ignored with a diagnostic message.

It exits `0` only when the requested archive verified: `1` on digest mismatch, `2`
when the archive or its `.sha256` is missing or unreadable, when no valid record
names your archive, or when more than one does, and `3` when no SHA-256 utility is
available.

If it reports anything other than a pass, **stop — do not extract the archive.**
Delete it and download again. Cross-check the digest against the one published in the
release notes; if they still differ, do not use the archive.

#### If you cannot run the helper

Compare the digests yourself. Compute the digest of the archive you downloaded, then
read the record published for it:

```sh
# Select exactly one checksum utility for this system. Do not run both:
# on macOS `sha256sum` is often absent, on many Linux images `shasum` is.
if command -v sha256sum >/dev/null 2>&1; then SHASUM=(sha256sum)
elif command -v shasum  >/dev/null 2>&1; then SHASUM=(shasum -a 256)
else echo "No SHA-256 utility found - cannot verify; stop here."; SHASUM=(false)
fi

"${SHASUM[@]}" "$ARCHIVE"     # the digest of the file on your disk
cat "$ARCHIVE.sha256"          # the digest recorded for it
```

The two 64-character digests must be identical, **and** the filename printed by
`cat` must be the archive you are about to extract. Cross-check the same digest
against the release notes.

> **Do not verify with `sha256sum -c "$ARCHIVE.sha256"` alone.**
> `-c` checks whatever the checksum file happens to list. If that file names only
> other files, and those files are present and match, the utility reports `OK` and
> exits `0` — while your archive is never checked at all. Some `sha256sum` builds
> also exit `0` on an empty or malformed checksum file. A success line is only
> meaningful if it names *your* archive. The helper script enforces that; `-c` does
> not.

### Step 2 — extract only after Step 1 passes

Let the helper gate extraction, so that unpacking cannot happen unless the archive
itself verified:

```sh
bash scripts/verify_release.sh "$ARCHIVE" --extract
```

Extraction begins only after successful checksum verification. The helper refuses
extraction when the expected destination directory already exists. If extraction
itself fails after verification, partial files may remain. Do not use a partially
extracted directory; remove it safely and repeat the verified extraction procedure.

If you verified by hand instead, extract only after you have confirmed the two
digests match, and only then:

```sh
unzip "$ARCHIVE" && cd "${ARCHIVE%.zip}"
```

### Step 3 — verify the extracted tree

`SHA256SUMS.txt` is a genuine multi-file manifest covering the whole payload, so `-c`
is the right tool here — unlike Step 1, you are checking every file it lists, not one
named archive.

```sh
# Select exactly one checksum utility for this system. Do not run both.
if command -v sha256sum >/dev/null 2>&1; then SHACHECK=(sha256sum -c --)
elif command -v shasum  >/dev/null 2>&1; then SHACHECK=(shasum -a 256 -c --)
else echo "No SHA-256 utility found - cannot verify; stop here."; SHACHECK=(false)
fi

"${SHACHECK[@]}" SHA256SUMS.txt
```

Every line must read `OK`, with no `FAILED` line and no warning about unreadable files.

`SHA256SUMS.txt` covers the other files in the archive but, necessarily, not itself:
a manifest cannot contain its own hash. Step 1 is what establishes the integrity of
the manifest, which is why it must not be skipped.

### Step 4 — verify provenance against the original package

```sh
bash scripts/verify_source_integrity.sh
```

This confirms the 49 preserved payload files still match the original, unmodified V4G12 manifest.

These hashes prove byte integrity only. They are not a trusted publication signature and do not by themselves establish who produced the archive.

## Copyright and licensing

The book *Defending Systems in the AI Age*, its manuscript, artwork, diagrams and prose are © Ajeet Kumar Chakrawarty. All rights reserved. They are **not** licensed under an open-source license.

The companion **source code** (`labs/`, `postgresql/`, `scripts/`, `run_python_labs.py` and the workflow
configuration) is licensed under the **MIT License** — see [`LICENSE`](LICENSE), which also states the
scope boundary between the code and the book's copyrighted content. Documentation and the assessment,
evidence and plan data are provided for reader use alongside the book and are not placed under an
open-source license. Third-party license notices, where present, are preserved.

Author and repository maintainer: **Ajeet Kumar Chakrawarty** ([@PythonMaestro](https://github.com/PythonMaestro)).
