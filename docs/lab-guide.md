# Lab guide

Twenty self-contained Python fixtures plus one isolated PostgreSQL exercise. Every fixture is offline: no sockets, no cloud calls, no credentials, no network. Each models **one idea at a time** and is deliberately simpler than a production control.

## How to read a fixture

Each file opens with a docstring stating what it is and what it is *not*. Take that seriously — it is the scope boundary. A fixture that says "not an MCP implementation or OAuth verifier" is teaching a policy decision, not shipping a protocol.

Run one with:

```sh
.venv/bin/python labs/<file>.py
```

## The Python fixtures

| Ch. | File | What it teaches | Tests |
|---:|---|---|---:|
| 4 | `HarborDesk_Chapter04_Authorization_Lab_v0.1.py` | In-memory synthetic authorization: who may do what, decided in one place. | 13 |
| 5 | `HarborDesk_Chapter05_API_Lab_v0.1.py` | Web/API security through an isolated WSGI + SQLite adapter with **no listening socket**. | 24 |
| 6 | `HarborDesk_Chapter06_Isolation_Lab_v0.1.py` | Single-process tenant isolation: SQLite constraints, cache behavior, queued reads. | 19 |
| 7 | `Chapter_07_Data_Secrets_Encryption_Lab.py` | Secrets handling and encryption on synthetic data; the one fixture using `cryptography`. | 22 |
| 8 | `Chapter_08_Infrastructure_Boundaries_Lab.py` | Cloud and network boundary policy as a model — no sockets, targets or cloud calls. | 34 |
| 9 | `HarborDesk_Chapter09_Release_Policy_Lab_v0.1.py` | Supply-chain release gates over synthetic blobs; no installs. | 37 |
| 10 | `HarborDesk_Chapter10_Developer_Agent_Policy_Lab_v0.2.py` | Capability limits for an AI developer agent; no OS access or command execution. | 42 |
| 11 | `HarborDesk_Chapter11_Model_Boundary_Lab_v0.1.py` | LLM boundary and prompt-injection defense as policy; no live model. | 36 |
| 12 | `HarborDesk_Chapter12_Retrieval_Boundary_Lab_v0.1.py` | RAG/retrieval scoping and memory isolation; no real vector database. | 44 |
| 13 | `HarborDesk_Chapter13_Tool_Gateway_Lab_v0.1.py` | External tool / MCP gateway policy decisions. | 51 |
| 14 | `HarborDesk_Chapter14_Autonomous_Action_Lab_v0.1.py` | Autonomous agent action limits and approval, on local SQLite. | 51 |
| 15 | `HarborDesk_Chapter15_Independent_Verification_Lab_v0.1.py` | Social-engineering resistance via independent verification; synthetic people and cases. | 43 |
| 16 | `HarborDesk_Chapter16_Detection_Lab_v0.2.py` | Detection logic on synthetic telemetry; no production connectivity or response. | 58 |
| 17 | `HarborDesk_Chapter17_AI_Triage_Lab_v0.1.py` | Deterministic triage; explicitly **not** an LLM or a response executor. | 46 |
| 18 | `HarborDesk_Chapter18_Verification_Lab_v0.1.py` | Independent control verification and release evidence. | 48 |
| 19 | `HarborDesk_Chapter19_Recovery_Gate_Lab_v0.1.py` | Incident recovery as a state machine; no live restoration. | 50 |
| 20 | `HarborDesk_Chapter20_Continuous_Assurance_Lab_v0.2.py` | Continuous assurance; no live discovery, telemetry or deployment. | 46 |
| — | `Architecture_Defensive_Fixtures.py` | Supplemental architecture-level fixtures. | 17 |
| — | `HarborDesk_Composed_Defense_Lab_v0.3.py` | What happens when controls compose — and where composition fails. | 25 |
| — | `MCP_Request_State_Fixture.py` | `requestState` integrity and one-time continuation. | 9 |
| | | **Total** | **715** |

## The PostgreSQL row-level-security exercise

This is the only exercise that starts a real server process. Read [`../postgresql/README.md`](../postgresql/README.md) before running it.

### What it does

`run_lab.sh` creates a **disposable** cluster: a fresh `initdb` in a private `mktemp -d` directory, a free port chosen at random, binding **exclusively to `127.0.0.1`**, `scram-sha-256` host authentication with a random 32-byte password, local auth rejected, and no Unix socket. On exit — success, failure or interrupt — it stops the cluster and deletes the directory. If a clean shutdown fails it keeps the private directory and says so, rather than leaving a running server behind silently.

It refuses to run as root. It takes no host, URL or credential argument, so there is no way to aim it at an existing database by passing a flag.

### Running it

```sh
cd postgresql
npm ci --ignore-scripts
PG_BIN="$(pg_config --bindir)" bash run_lab.sh
```

Keep `npm ci` with the committed `package-lock.json` — the pinned `pg@8.16.3` driver is part of the recorded evidence. Do not migrate this lab to another package manager.

### What the 36 checks cover

Two RLS models (runtime context and fixed roles), distinct login authentication, selected writes and role privileges, `WITH CHECK` on ownership change, same-backend pool reuse, separate concurrent backends, explicit and error-driven rollback, stale custom settings, grant withdrawal on an idle connection, and final synthetic-data integrity.

### What RLS here does *not* prove

`setup.sql` implements **two different** tenancy models, and the difference between
them is the point of the exercise:

- **Shared role + session variable** reads the tenant from
  `current_setting('harbordesk.tenant_id', true)` — a **mutable session value**. Any
  session that can run SQL can re-set it and select another tenant. This is a guardrail
  against a forgotten `WHERE` clause, **not** an authenticated tenant boundary.
- **Role-bound tenancy** (`fixed_north`, `fixed_south`) derives the tenant from the
  authenticated role, and a hostile `SET` has no effect on it at all.

Run the added defensive verification to see both behaviours, including the cases where
session-variable RLS does **not** hold:

```sh
PG_BIN="$(pg_config --bindir)" bash trust_boundary_check.sh
```

Ten checks on a disposable synthetic cluster. Two of them — a session re-selecting
another tenant, and a `BYPASSRLS` role reading every tenant — **pass by asserting a
weakness**, because the pattern behaves exactly as designed and the design has limits.

Do not read either model as unconditional tenant isolation. Connection pooling,
application-role compromise, privileged roles, table ownership, referential-integrity
side channels and operations outside policy evaluation (`COPY`, replication, backups,
`SECURITY DEFINER` functions) are **not** contained by row-level security. Those limits,
the evidence for each, and production-grade tenant-binding architecture are documented in
[`postgresql-tenant-trust-boundary.md`](postgresql-tenant-trust-boundary.md).

### Proving the checks have teeth

```sh
PG_BIN="$(pg_config --bindir)" python mutation_check.py
```

This perturbs five policy definitions in turn and asserts that a specific check fails for each. Expected output:

```
RESULT 5/5 targeted policy mutations detected
```

A suite that passes is weak evidence; a suite that **fails when the policy is broken** is stronger. That is what this script measures.

### What it does not test

No PgBouncer, no cloud-managed database, no application membership, no production access path. The server and client authenticate with ephemeral local credentials, not real tenant authentication.

## Limits you should keep in mind

- These are **local fixture results**. They model separate components; they are not one deployed service.
- Teaching code trades robustness for clarity. Do not copy it into production — especially the lab's bootstrap role handling, which exists to demonstrate a privileged boundary.
- HarborDesk is fictional. Findings "against HarborDesk" are findings against a teaching model.
