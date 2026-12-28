# Reproducibility

What was recorded, what was re-observed, and where environments differ.

## Reference environment (author's recording)

| Component | Version |
|---|---|
| Python | 3.12.16 |
| SQLite | 3.55.0 |
| `cryptography` | 50.0.0 |
| PostgreSQL server | 16.16 |
| Node.js | 24.24.0 |
| `pg` driver | 8.16.3 |

The original PostgreSQL recording used a pinned third-party embedded distribution (`@embedded-postgres/linux-x64@16.16.0-beta.19`). Its registry integrity was checked; its source code and publisher were **not** independently audited. Details are in [`../evidence/V4G2_Environment_and_Hashes.json`](../evidence/V4G2_Environment_and_Hashes.json). Prefer an approved PostgreSQL distribution for your own work.

## Verification rerun — 2026-12-28

Performed on macOS 26.5.1, x86-64.

| Validation | Expected | Observed | Status |
|---|---:|---:|---|
| Python programs | 20 | 20 | reproduced |
| Local Python test methods | 715 | 715 | reproduced |
| PostgreSQL checks | 36 | 36 | reproduced |
| Selected policy mutations detected | 5 | 5 | reproduced |
| Threat families | 40 | 40 | matches shipped data |
| Proposed assessment scenarios (all OPEN) | 373 | 373 | matches shipped data |
| Requirement groups (all OPEN) | 22 | 22 | matches shipped data |
| Payload files matching original manifest | 49 | 49 | byte-for-byte |

Environment actually used:

| Component | This rerun | Reference | Drift |
|---|---|---|---|
| Python | 3.12.13 | 3.12.16 | patch |
| SQLite | 3.50.4 | 3.55.0 | minor |
| `cryptography` | 50.0.0 | 50.0.0 | none |
| PostgreSQL server | 18.4 (Homebrew) | 16.16 (embedded) | **two major versions** |
| Node.js | 24.18.1 | 24.24.0 | patch |
| `pg` driver | 8.16.3 | 8.16.3 | none |

All 36 checks and all 5 mutation detections passed on PostgreSQL 18.4 despite the major-version drift. That is a useful datum — the RLS behaviour the lab asserts is stable across 16 → 18 — but it is **not** a reproduction of the 16.16 recording. To reproduce that exactly, install PostgreSQL 16 server tools and point `PG_BIN` at them.

New transcripts are in [`../evidence/v4g13-local-rerun/`](../evidence/v4g13-local-rerun/), kept separate from the original V4G2, V4G3 and V4G12 records, which are preserved unmodified.

## Known platform constraint: `cryptography` on x86-64 macOS

`cryptography==50.0.0` publishes macOS wheels for **arm64 only**. On an x86-64 Mac there is no matching wheel, so `uv` falls back to building the Rust extension from source. That build requires:

- **rustc ≥ 1.83.0** — the crate graph rejects older toolchains (`asn1 0.24.1`, `cryptography-rust 0.50.0` and others each require 1.83; `openssl-sys 0.9.117` requires 1.80)
- **OpenSSL 3** headers and libraries

If `uv pip install -r requirements.txt` fails with `rustc <version> is not supported by the following packages`, install a sufficient toolchain *additively* and build against Homebrew OpenSSL:

```sh
rustup toolchain install 1.83.0 --profile minimal     # leaves your default toolchain alone
export RUSTUP_TOOLCHAIN=1.83.0
export OPENSSL_DIR="$(brew --prefix openssl@3)"
export PKG_CONFIG_PATH="$OPENSSL_DIR/lib/pkgconfig"
uv pip install -r requirements.txt
```

The build took about 70 seconds on the verification machine. Do **not** downgrade the pinned `cryptography` version to avoid the build — the pin is part of the recorded evidence.

Linux x86-64, Linux aarch64 and arm64 macOS all have prebuilt wheels and need none of this.

## Reproducing the figures yourself

```sh
uv venv --python 3.12
uv pip install -r requirements.txt

.venv/bin/python run_python_labs.py                   # 715 / 20 programs
.venv/bin/python run_regression_tests.py              # 9 / 9 regression assertions
bash scripts/verify_source_integrity.sh               # 49 payload files vs original manifest
.venv/bin/python scripts/check_counts.py              # documented baselines vs shipped data
.venv/bin/python scripts/check_payload_breakdown.py   # documented payload breakdown adds up
# Select one utility and run only that one; see README section 11.
# A failed check must not fall through to the other utility.
if command -v sha256sum >/dev/null 2>&1; then sha256sum -c -- SHA256SUMS.txt
else shasum -a 256 -c -- SHA256SUMS.txt; fi            # repository tree integrity
bash scripts/verify_release_tests.sh                  # 22 / 22 package-verifier cases

cd postgresql
npm ci --ignore-scripts
PG_BIN="$(pg_config --bindir)" bash run_lab.sh          # 36/36
PG_BIN="$(pg_config --bindir)" python mutation_check.py # 5/5
```

`run_python_labs.py` verifies each program's SHA-256 against `evidence/V4G3_Local_Test_Index.csv` before executing it, and requires the observed test count to equal the recorded count. A changed fixture fails rather than passing quietly.

## What is not reproducible here

- **The historical 918-mutant campaign.** It is not included and its reproduction is **not claimed**. What is included is the targeted selection in [`../evidence/V4GA_Targeted_Probe_Index.csv`](../evidence/V4GA_Targeted_Probe_Index.csv), recording **38 detected of 39 — one survived**. The private reproducibility archive is not distributed.
- **Any production or integration assessment.** `production_assessments_executed` is `0` in the recorded environment file. All 373 scenarios and 22 requirement groups remain OPEN.
- **Cloud-managed database behaviour.** No PgBouncer, managed service, application membership or production access path is exercised.

## If your numbers differ

Report it. A mismatch between a documented count and an observed one is in scope for an issue, and a mismatch between a published checksum and a release asset is in scope for [`../SECURITY.md`](../SECURITY.md). Include your platform, tool versions, the exact commands and the actual output.
