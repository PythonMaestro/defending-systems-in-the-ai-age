# Security policy

This repository contains **defensive** cybersecurity teaching material for the book *Defending Systems in the AI Age* by Ajeet Kumar Chakrawarty. It is not a deployed service and holds no production data.

## Scope

In scope:

- Defects in the companion code (`labs/`, `postgresql/`, `run_python_labs.py`, `scripts/`) that could harm a reader running the exercises as documented — for example unsafe file handling, a lab binding to a non-loopback interface, credential material written outside its private directory, or incomplete cleanup of a temporary cluster.
- A fixture that teaches a control incorrectly in a way that would mislead a reader into weakening a real system.
- Integrity problems: a published checksum that does not match its release asset.
- Accidental inclusion of sensitive material in this repository or a release asset.

Out of scope:

- The teaching fixtures' deliberate simplifications. They model one idea at a time and are explicitly not production-hardened; the bootstrap role handling in the PostgreSQL lab is called out in `postgresql/README.md` as something never to copy into production.
- Findings against HarborDesk as if it were a real system. It is fictional.
- Vulnerabilities in third-party dependencies, which belong upstream. Please report the upstream advisory here only if this repository pins an affected version.
- Anything requiring the reader to ignore the documented authorized-use guidance.

## Reporting a vulnerability

Report privately through GitHub's private vulnerability reporting on this repository: open the **Security** tab and choose **Report a vulnerability**. This opens a confidential advisory visible only to the maintainer.

Please do not open a public issue or pull request for an unfixed vulnerability, and do not include real credentials, customer data or third-party confidential material in a report.

A useful report includes: the affected file and version or release tag, the platform and tool versions you used, the exact commands run, what you observed, what you expected, and the impact on a reader following the documentation.

## What to expect

The maintainer will acknowledge the report, assess it against the scope above, and tell you whether it will be fixed, documented as a known limitation, or declined with reasons. Accepted fixes are noted in `CHANGELOG.md` and, where integrity is affected, the release checksums are reissued. Reporters are credited if they wish to be.

There is no bug bounty for this repository.

## Supported versions

Security fixes are applied to the latest release and to `main`. Prerelease candidates are superseded rather than patched. Published tags are never moved or overwritten; a corrected build is issued as a new version.

## Safe-use reminder

Run every exercise on synthetic data, offline fixtures, or an environment you are explicitly authorized to test. Never point the PostgreSQL exercise at an existing, shared or production database, and never supply live credentials or real tenant data.
