# Defending Systems in the AI Age — Reader companion
Ajeet Kumar Chakrawarty | The Cyber Resilience Engineering Series, Book 1

**Version:** V4G12 reader-release candidate. Corresponds to the V4G11 technical manuscript. It has not been published at a public location. This package is for author review before public distribution.

HarborDesk is a fictional teaching architecture. All code is intended for isolated, authorized teaching environments with synthetic data. The included test programs model separate components and assumptions; they are not a common deployed service, a penetration-testing tool, or a production configuration. Do not run the PostgreSQL lab against an existing database or use live credentials, systems, or customer data.

## Where to start

| Directory / file | Purpose |
|---|---|
| `labs/` | Twenty self-contained Python defensive teaching fixtures, identical to the book's source snapshot. |
| `run_python_labs.py` | Checks source hashes and runs the exact twenty programs. |
| `postgresql/` | Separate isolated PostgreSQL 16 RLS exercise, locked npm dependencies and instructions. |
| `evidence/` | Prior local results, listing index, historical selected-probe index, and new V4G12 rerun transcripts. |
| `assessments/` | Forty threat-family mappings, 373 proposed scenarios, 22 requirement groups, row-level criteria, run-record template, and identifier index. |
| `plans/` | Chapter 9 delivery-control evidence plan referenced by the book; historical scope is explicit. |
| `SHA256SUMS.txt` | Integrity check for every included file other than the manifest itself. |

## Python fixtures

Reference tested environment: Python 3.12.16, SQLite 3.55.0, cryptography 50.0.0. Install Python and uv from approved sources. Example for Bash on an isolated Linux/macOS system:

```sh
uv venv --python 3.12
uv pip install -r requirements.txt
.venv/bin/python run_python_labs.py
```

On Windows, the virtual-environment interpreter is `.venv\Scripts\python.exe`. Run from the package root. The dependency file pins the directly used dependency, not a full platform-specific supply-chain lock; review transitive dependencies before use. The fixtures require no cloud account, API key, service endpoint, or network connection to run after dependencies are installed. Individual lab files can also be run with the same interpreter.

The runner executes each program, checks that the hash matches the original evidence index, and checks the test count and process status. The recorded rerun returned 715 passing local test methods in 20 programs. A failure, missing program or changed file is not a pass. The runner is a convenience tool, not a verification of a deployed system.

## PostgreSQL exercise

Follow `postgresql/README.md` in a clean, disposable development environment using an approved PostgreSQL 16 distribution. It creates its own loopback-only local cluster with ephemeral credentials. Run as an unprivileged user. The original locked Node driver is included as a dependency manifest, not as installed code. The V4G12 rerun used the same pinned prior native test distribution (not independently source-audited), PostgreSQL 16.16, Node v24.24.0, driver pg 8.16.3. It observed 36 passing database checks and detected all five selected policy mutations. This does not verify a real shared-pool, cloud-managed database, application membership or production authorization.

## From threat families to evidence

1. Read the relevant chapter and corresponding entry in `V4G4_Threat_Defense_Traceability.csv`.
2. Use the identifier index and ledger to locate the scoped proposed case.
3. Adapt its row-specific acceptance criteria to an authorized isolated environment. Freeze actual boundary, revision, expected decisions and observation coverage before testing.
4. Copy the run-record template to record outcomes, evidence and reviewer. Do not turn missing evidence into a PASS.
5. Evaluate requirement-group coverage separately; candidate links do not prove complete requirements.

The 40 mapped families are not exhaustive. All 373 scenario statuses and 22 requirement groups remain OPEN (one group is an open feature gate). The ledger is a proposed plan, not completed tests. Assessment files preserve historical editorial mapping fields to avoid silently altering provenance. The identifier index includes some historical source identifiers; not all old draft material is distributed. The targeted historical probe index records 38 detected out of 39 selected historical reproductions, one survived; this reader ZIP does not contain the complete 918-mutant campaign or its private reproducibility archive. Full historical campaign reproduction is not claimed.

## Integrity and rights

On systems with GNU coreutils, run `sha256sum -c SHA256SUMS.txt` in this directory. On macOS use `shasum -a 256 -c SHA256SUMS.txt`. This checks byte integrity, not a trusted publication signature.

The author must approve the distribution location, rights and license before this candidate becomes a public release. No open-source license, ISBN, support address or published download URL has been assumed. Historical evidence does not constitute warranties or production assurance.
