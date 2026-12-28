# Contributing

Thank you for helping improve the reader companion to *Defending Systems in the AI Age*.

This repository accompanies a published technical book, so it has an unusual constraint: **the shipped fixtures are hash-pinned to the book's text.** Changing them silently would break the correspondence readers rely on.

## Before you start

- Read [`README.md`](README.md) and [`SECURITY.md`](SECURITY.md).
- For a suspected vulnerability, use private reporting — not a pull request.
- For anything larger than a typo, open an issue first so the change can be checked against the book.

## The hash-pinning rule

Files under `labs/` and the `postgresql/` lab sources are recorded with SHA-256 digests in `evidence/V4G3_Local_Test_Index.csv`, `evidence/V4G2_Environment_and_Hashes.json` and `evidence/V4G12_Source_SHA256SUMS.txt`, and `run_python_labs.py` verifies them at runtime.

A change to a shipped fixture therefore requires: the code change, an updated per-program test count where it changed, a regenerated repository manifest, a `CHANGELOG.md` entry, and an explanation of the effect on the book's text. The original V4G12 manifest in `evidence/V4G12_Source_SHA256SUMS.txt` is **never** edited — it is the provenance record, and divergence from it is expected and documented rather than hidden.

Original transcripts in `evidence/` are historical records. Never edit them. New results belong in a separate directory such as `evidence/v4g13-local-rerun/`.

Published example filenames are not renamed or moved without a compatibility mapping in [`docs/compatibility-mapping.md`](docs/compatibility-mapping.md).

## What is welcome

- Corrections to documentation, typos and broken links.
- Clearer explanations in `docs/`.
- Portability fixes that let the exercises run on more platforms without changing what they teach.
- Additional defensive utilities or tests **where a concrete gap is identified**. Document the reason, the affected book chapter, the expected result and the observed evidence. Do not add tests to inflate counts.
- Reports that a documented count, claim or checksum does not match what you observed.

## What is not accepted

- Offensive tooling, exploit code, scanners, persistence, evasion or credential collection.
- Anything that operates on real systems, live credentials, production configuration or non-synthetic data.
- Dependency upgrades to verified pinned versions without a stated reason and fresh evidence. Do not silently migrate the PostgreSQL lab's npm workflow to another package manager.
- Claims of passing deployment or integration scenarios that were not executed.
- Changes that move an OPEN assessment scenario to PASS without recorded evidence.

## Development setup

```sh
uv venv --python 3.12
uv pip install -r requirements.txt
.venv/bin/python run_python_labs.py
.venv/bin/python run_regression_tests.py
bash scripts/verify_source_integrity.sh
.venv/bin/python scripts/check_counts.py
.venv/bin/python scripts/check_payload_breakdown.py
```

All five commands must exit zero before you open a pull request. CI runs the same checks on `ubuntu-24.04`.

For new Python utilities, use type hints and a short docstring stating what the utility does and what it does not verify. For new Node.js projects, prefer `pnpm`; the existing PostgreSQL lab keeps `npm ci` with its committed lockfile. Match the surrounding style; avoid adding dependencies.

## Pull requests

Keep each pull request to one concern. In the description, state what you changed, how you verified it (with the commands and actual output), and which documented counts or hashes were affected. Report failures and skipped checks honestly — a pull request that says what did not work is more useful than one that implies everything passed.

By contributing you agree your contribution is licensed under the repository's source-code license as recorded in `LICENSE`, and you confirm you have the right to submit it. The book's manuscript, prose, artwork and diagrams remain © Ajeet Kumar Chakrawarty, all rights reserved, and are not covered by that license.
