# Getting started

This guide gets the Python fixtures running from a clean checkout. It assumes a Unix shell; Windows notes are included where the commands differ.

## 1. What you need

- `uv` (Python environment and package manager)
- Python 3.12.x — `uv` can fetch it for you
- Git

The PostgreSQL exercise is optional and needs more; see [`lab-guide.md`](lab-guide.md).

## 2. Get the files

Either clone the repository:

```sh
git clone https://github.com/PythonMaestro/defending-systems-in-the-ai-age.git
cd defending-systems-in-the-ai-age
```

…or download the companion archive from the repository's **Releases** page and verify it before unpacking:

```sh
ARCHIVE="defending-systems-in-the-ai-age-companion-v1.0.0-rc.1.zip"
bash scripts/verify_release.sh "$ARCHIVE" --extract
```

That helper selects whichever checksum utility this system provides, locates the
single checksum record naming **the archive you asked about**, computes that
archive's digest itself, and **extracts only if that archive verified**.

The verifier requires exactly one valid checksum record matching the requested
archive. It independently computes and compares the archive's SHA-256 digest.
Verification fails if no valid matching record exists, multiple valid matching
records exist, or the computed digest differs. Malformed unrelated records may be
ignored with a diagnostic message.

Extraction begins only after successful checksum verification. The helper refuses
extraction when the expected destination directory already exists. If extraction
itself fails after verification, partial files may remain. Do not use a partially
extracted directory; remove it safely and repeat the verified extraction procedure.

Run it from a clone of this repository. The copy inside the archive is only
reachable after extraction, which is too late to gate on. See `README.md` §18 for a
manual fallback if you have neither.

To check the extracted tree afterwards:

```sh
# Select exactly one checksum utility for this system. Do not run both.
if command -v sha256sum >/dev/null 2>&1; then SHACHECK=(sha256sum -c --)
elif command -v shasum  >/dev/null 2>&1; then SHACHECK=(shasum -a 256 -c --)
else echo "No SHA-256 utility found - cannot verify; stop here."; SHACHECK=(false)
fi

"${SHACHECK[@]}" SHA256SUMS.txt
```

If any line reads `FAILED`, stop and do not use the archive.

## 3. Create the environment

From the repository root:

```sh
uv venv --python 3.12
uv pip install -r requirements.txt
```

`requirements.txt` pins one direct dependency, `cryptography==50.0.0`. If installation fails on x86-64 macOS, read [`reproducibility.md`](reproducibility.md) — that platform has no prebuilt wheel for this version and needs a source build.

## 4. Run everything

```sh
.venv/bin/python run_python_labs.py
```

On Windows: `.venv\Scripts\python.exe run_python_labs.py`.

Expect the final line:

```
RESULT: 715 passing local test methods, 20/20 programs matched
```

The runner hash-checks each program before running it, so a modified fixture fails rather than quietly passing. Anything other than `20/20` and a zero exit status is a failure — investigate it, don't ignore it.

## 5. Run one lab

```sh
.venv/bin/python labs/HarborDesk_Chapter04_Authorization_Lab_v0.1.py
```

Each fixture prints a standard `unittest` summary. The per-program expected count is in `evidence/V4G3_Local_Test_Index.csv`.

## 6. Check integrity

```sh
bash scripts/verify_source_integrity.sh              # payload matches the original V4G12 package
.venv/bin/python scripts/check_counts.py             # documented baselines match the shipped data
.venv/bin/python scripts/check_payload_breakdown.py  # documented per-directory payload counts add up
.venv/bin/python run_regression_tests.py             # regression assertions on the preserved fixtures
```

Each command exits non-zero on failure. Treat a non-zero exit as a failure to investigate, not a warning to skip.

## 7. Where to go next

| You want to… | Read |
|---|---|
| Understand what each lab teaches and run the database exercise | [`lab-guide.md`](lab-guide.md) |
| Use the threat matrices and scenario catalogue | [`security-assessment-guide.md`](security-assessment-guide.md) |
| Reproduce the recorded evidence exactly, or understand environment drift | [`reproducibility.md`](reproducibility.md) |
| See what the V4G12 candidate itself claims | [`v4g12-package-readme.md`](v4g12-package-readme.md) |

## Before you run anything

Every exercise is offline and synthetic by design. Keep it that way: run on synthetic data, offline fixtures, or an environment you are explicitly authorized to test. Never point the PostgreSQL exercise at an existing, shared or production database, and never supply live credentials or real tenant data.
