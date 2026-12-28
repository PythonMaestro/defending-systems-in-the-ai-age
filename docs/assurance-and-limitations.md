# Assurance and limitations: what the validation results actually mean

This repository reports several numbers — 715 passing tests, 36 database checks,
5 of 5 policy mutations detected, 10 of 10 trust-boundary checks, a green CI badge.
Each is a real result. **None of them is evidence that this material is secure**, and
this document exists so that no reader, reviewer or release note treats them as such.

The guiding rule: **a test result is a statement about the conditions that were
tested.** Extending it beyond those conditions is an error, not a summary.

---

## 1. What each reported number means — and does not

| Reported | What it actually means | What it does **not** mean |
|---|---|---|
| **715 passing local test methods, 20/20 programs** | Every shipped teaching fixture's own assertions passed, under the pinned environment | Not that the fixtures are correct, complete, or model their controls adequately. The fixtures' assertions were written alongside the fixtures |
| **36/36 PostgreSQL checks** | The RLS lab's assertions held on a disposable synthetic cluster | Not that tenant isolation is achieved. See `postgresql-tenant-trust-boundary.md` §3 for nine documented limits |
| **5/5 policy mutations detected** | Five *selected, hand-written* policy weakenings were caught | Not that arbitrary policy weakenings would be caught. Five is a sample, not a measure of suite strength |
| **10/10 trust-boundary checks** | The documented RLS behaviours and limits reproduced as described | Two of those checks (TB-02b, TB-05) **assert a weakness**. A pass there confirms the weakness still exists |
| **38/39 historical probes detected** | One targeted campaign detected 38 probes; `CR-09-review` survived | Not that all mutations were detected. The full 918-mutant campaign was **not** reproduced |
| **Green CI** | The configured jobs ran and their assertions held on GitHub-hosted runners | Not an audit, not a security review, not proof of anything beyond what those jobs check |
| **Matching SHA-256** | The bytes match the recorded hash | Not authenticity. See `artifact-authenticity.md` |

### Specifically: test counts are not a security metric

A count measures how many assertions exist, not how good they are. `CR-09-review` is
the repository's own worked proof of this: the lab's tests passed, the count was
unchanged, and a real behavioural weakening went undetected for an entire release —
because the assertions checked *that* the gate denied and never *why*. Adding tests
raised no number that would have caught it. Changing what the tests assert did.

### Specifically: mutation detection is not proof

Detecting a mutation shows the suite distinguishes *that* mutation. It says nothing
about mutations not written, and nothing about faults that no mutation operator
models. Mutation scores are a lower bound on test weakness, never an upper bound on
code correctness.

---

## 2. Scope of the secret scan

The CI `secret-scan` job is a **pattern match over a fixed list of credential
formats**, not a comprehensive secrets audit. Its findings must be reported as
findings *within that scope*.

**What it checks:** tracked files (`git ls-files`) and full commit history
(`git log -p --all`) against regexes for a specific set of formats — AWS access key
IDs (`AKIA`/`ASIA`), GitHub tokens (`ghp_`/`gho_`/`ghu_`/`ghs_`/`ghr_`,
`github_pat_`), Anthropic (`sk-ant-`) and OpenAI-style (`sk-`) keys, Slack tokens
(`xox[baprs]-`), Google API keys (`AIza`), PEM private-key headers, and JWT prefixes.
A second step rejects tracked or historical paths matching `.env`, `*.pem`, `*.key`,
`*.p12`, `*.pfx`, `id_rsa`, `.claude/`, and private author material (`Manuscript_V`,
`Editorial_Disposition`, `Independent_Review`, `Review_Pack`).

**The correct way to state the result:**

> No strings matching the scanned credential patterns were found in tracked files or
> commit history, and no denylisted private or sensitive path is tracked.

**Not:** "the repository contains no secrets."

**What it would miss:** any credential format not in the pattern list; high-entropy
secrets with no recognisable prefix; passwords, connection strings and API keys in
generic formats; base64- or otherwise-encoded material; secrets split across lines;
credentials in untracked files or in a fork's history; and anything in binary files
(`grep -I` skips them). It is a regression guard against a known class of mistake,
and it is correctly scoped for that purpose.

---

## 3. What has *not* been done

Stated plainly, so that absence is never mistaken for a passing result:

- No independent security audit, penetration test or third-party code review.
- No formal verification of any fixture.
- No threat model validated against a real deployment.
- No supply-chain attestation: no signing, no provenance attestation, no SLSA
  compliance at any level, no reproducible-build certification.
- No dynamic analysis, fuzzing or sanitizer runs.
- No review of the third-party embedded PostgreSQL distribution's source or publisher
  — only its package-registry integrity was checked.
- No testing of connection pooling, cloud-managed databases, or any production access
  path.
- The 373 proposed scenarios and 22 requirement groups are **proposals**, not
  completed integration tests, and are not counted as coverage anywhere.

## 4. Environment dependence of the reported results

Results depend on the pinned environment, and differ outside it. Observed during
V4G15 verification:

| Interpreter | Result |
|---|---|
| Project `.venv` (Python 3.12.13, `cryptography==50.0.0`) | **715 passing, 20/20 programs matched**, exit 0 |
| System Python 3.13.5 (no `cryptography`) | **656 passing, 18/20 matched** — `Chapter_07_Data_Secrets_Encryption_Lab.py` and `HarborDesk_Chapter09_Release_Policy_Lab_v0.1.py` reported a count mismatch |

The second row is an **environment limitation, not a defect**, and is recorded rather
than omitted. Reproduce results with the pinned dependencies; a differing count means
the environment differs, and should be investigated before the result is used.

## 5. How to state a result correctly

Bound every claim by the thing that was actually exercised:

| Instead of | Write |
|---|---|
| "Tenant isolation is enforced." | "Session-variable RLS supplies a tenant predicate and fails closed when unset; it does not survive a session that can re-`SET` the variable (TB-02b) or a `BYPASSRLS` role (TB-05)." |
| "The release is verified." | "The archive's SHA-256 matches the published value, which establishes integrity, not authenticity." |
| "All mutations were detected." | "38 of 39 selected probes were detected; `CR-09-review` survived and is now covered by a regression suite that did not exist at RC.1." |
| "The build is reproducible." | "The payload is content-reproducible from a given commit; the ZIP archive is not bit-reproducible." |
| "CI proves the code is secure." | "The configured validation jobs passed at commit `<sha>`." |
| "No secrets in the repository." | "No strings matching the scanned credential patterns were found in tracked files or history." |

## 6. Standing limitation

This is **defensive teaching material**. The fixtures model one idea at a time and
are deliberately simplified; several are explicitly labelled as things never to copy
into production. Nothing in this repository has been assessed for production use, and
no statement in it should be read as a production-readiness or certification claim.
