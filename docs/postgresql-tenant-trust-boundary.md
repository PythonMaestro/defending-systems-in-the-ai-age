# PostgreSQL tenant isolation: where the trust boundary actually is

This document states precisely what the HarborDesk PostgreSQL lab demonstrates and,
more importantly, **what it does not**. It exists because row-level security is
routinely described as "tenant isolation" without qualifying the assumption that
makes it work — and that assumption is where real systems fail.

Nothing here is a certification or an assurance claim. Every statement is bounded by
the conditions listed in [§8](#8-what-was-actually-tested).

---

## 1. The distinction that matters

> **Session context is a value the session can choose. Tenant authority is a property
> the session cannot change. Row-level security built on the first is not isolation;
> it is a guardrail.**

`postgresql/setup.sql` deliberately implements **two different models** on the same
table so the difference is visible side by side.

### Pattern A — shared role + session variable (a guardrail)

```sql
CREATE POLICY shared_read ON hd.ticket FOR SELECT
    TO hd_reader, hd_writer
    USING (tenant_id = NULLIF(current_setting('harbordesk.tenant_id', true), ''));
```

Every tenant uses the same database role. The tenant is read from
`current_setting('harbordesk.tenant_id', true)` — a **mutable session variable**.
Any statement the session can execute can also execute `SET harbordesk.tenant_id`.

**The session selects its own tenant. The database is not authenticating that choice.**

This is verified, not asserted. `postgresql/trust_boundary_check.sh` TB-02b opens one
`hd_reader` session, sets the tenant to `north`, re-sets it to `south` in the *same*
session, and reads south's data. The check passes — because that is exactly what this
pattern permits.

### Pattern B — role-bound tenant (an authenticated boundary)

```sql
CREATE POLICY fixed_north ON hd.ticket FOR ALL TO hd_north
    USING (tenant_id = 'north');
```

The tenant is bound to the **authenticated database role**. There is no session
variable to change. TB-03b and TB-03c confirm that `SET harbordesk.tenant_id = 'south'`
has no effect at all on an `hd_north` session: it still sees only `north`, and reaches
zero south rows.

**Authority here derives from authentication.** The cost is a role per tenant, which
does not scale to large tenant counts — which is why Pattern A is so common, and why
its limits must be understood rather than assumed away.

---

## 2. What Pattern A does defend against

It is a real control, and dismissing it would be as wrong as overselling it.

- **An omitted `WHERE tenant_id = ...` predicate.** The most common multi-tenant bug.
  The policy supplies the predicate even when the query forgets it.
- **A mistaken join** that would otherwise widen a result set across tenants.
- **An unscoped `UPDATE`/`DELETE`**, via `WITH CHECK` on the write policies.
- **Fail-closed defaults.** TB-01 and TB-01b confirm that an unset or empty setting
  matches **nothing**, not everything. A forgotten `SET` yields zero rows, not a full
  table scan. This is the single most valuable property of the pattern.

---

## 3. What Pattern A does *not* defend against

| # | Limitation | Why | Evidence |
|---|---|---|---|
| L1 | **SQL injection reaching statement level** | An attacker who can execute arbitrary SQL can `SET harbordesk.tenant_id` to any value, or `RESET` it. RLS then faithfully enforces the attacker's choice. | TB-02b |
| L2 | **Connection pooling** | A pooled connection carries session state. If a connection is returned to the pool with `harbordesk.tenant_id` still set and reused by another tenant's request without a reset, the second request runs under the first tenant's context. Transaction-scoped `SET LOCAL` plus a pooler in transaction mode mitigates this; session-mode pooling with plain `SET` does not. | Not tested — see §8 |
| L3 | **Application-role compromise** | The application credential *is* the trust anchor. Anything holding it can select any tenant. RLS adds no barrier to a compromised application. | TB-02b |
| L4 | **Privileged roles** | A `BYPASSRLS` role reads every tenant and no policy applies. TB-05 creates such a role and confirms it reads all 3 rows across both tenants. Superusers bypass RLS unconditionally. | TB-05 |
| L5 | **Table ownership** | Without `FORCE ROW LEVEL SECURITY`, the table owner is exempt from its own policies. The lab sets `FORCE`, and TB-04 confirms the owner then reads 0 rows. Omit `FORCE` and ownership becomes a silent bypass. | TB-04 |
| L6 | **Referential integrity leakage** | Foreign keys, unique constraints and primary keys are enforced **outside** policy evaluation. A unique-violation or FK error can reveal that a row exists in another tenant without ever returning it. RLS controls row visibility, not constraint side channels. | Not tested — see §8 |
| L7 | **Operations outside RLS enforcement** | `COPY TO`/`FROM` as a privileged role, logical replication, physical backups, `pg_dump` run with sufficient privilege, extension code, `SECURITY DEFINER` functions, and most maintenance tooling do not evaluate row policies. Backups in particular contain every tenant's data regardless of any policy. | Not tested — see §8 |
| L8 | **Timing and error side channels** | Policy evaluation cost and error messages can differ in ways that disclose the existence of non-visible rows. | Not tested |
| L9 | **The `BYPASSRLS` attribute drifting onto a role later** | The lab pins `NOBYPASSRLS` on all five application roles at creation. Nothing in the database prevents a later `ALTER ROLE ... BYPASSRLS`. | Schema review |

**Therefore:** session-variable RLS must not be described as unconditional tenant
isolation. It is a defence-in-depth layer whose strength is bounded by whoever can
execute SQL on the connection.

---

## 4. Production-grade tenant binding

Ordered from weakest to strongest. Most real systems should combine several.

1. **Transaction-scoped context, never session-scoped.** Use `SET LOCAL` inside the
   transaction that needs it, so the value cannot outlive the transaction and cannot
   survive return to a pool. Pair with a pooler in **transaction** mode.
2. **Set the context from a verified claim, in one place.** The tenant must be derived
   from an authenticated request (a validated token claim or a server-side session
   lookup) and applied by a single, audited middleware layer — never from a request
   parameter, header, or anything the caller supplies directly.
3. **Separate the credential from the context.** If the tenant is a session variable,
   the application credential is the real trust boundary. Treat it as such: rotate it,
   restrict it to the minimum grants, and never share it with components that handle
   untrusted input.
4. **Role-bound tenancy where the tenant count permits.** Pattern B. A role per tenant,
   or per tenant-group, moves the boundary into authentication. Strongest per-query
   guarantee; worst scaling.
5. **Physical separation for high-assurance tenants.** A database or cluster per
   tenant. Expensive, and the only model that removes the shared-engine assumption
   entirely. Appropriate for regulated or high-value tenants, not usually for all.
6. **Defence in depth above the database.** Application-level checks (as modelled in
   the Chapter 4, 5 and 6 labs) must not be removed because RLS exists. RLS is the
   backstop for an application bug; the application check is the backstop for a policy
   gap. Each covers the other's failure mode.
7. **Detect, don't only prevent.** Audit tenant-context assignment, alert on
   `SET`/`RESET` of the tenant variable outside the sanctioned middleware, monitor for
   `BYPASSRLS` grants and role-attribute changes, and test policies continuously —
   `postgresql/mutation_check.py` is the lab's model of exactly that.

---

## 5. Verifying the claims yourself

```sh
cd postgresql
PG_BIN="$(pg_config --bindir)" bash trust_boundary_check.sh
```

Creates a disposable cluster on a free loopback port with ephemeral SCRAM
credentials, runs ten checks, then shuts down and deletes the cluster. It never
touches an existing database and takes no host or credential argument.

Expected final line:

```
RESULT: trust boundary check - 10 passed, 0 failed
```

---

## 6. The ten checks

| ID | Demonstrates |
|---|---|
| TB-00 | synthetic fixture loaded: 3 rows, 2 `north` / 1 `south` |
| TB-01 | unset tenant setting returns **0 rows** — fail-closed |
| TB-01b | empty tenant setting returns **0 rows** — fail-closed |
| TB-02a | shared role reads its selected tenant |
| TB-02b | **the same session re-selects another tenant and reads its data** |
| TB-03a | role-bound session works with no session setting at all |
| TB-03b | role-bound session ignores a hostile `SET` entirely |
| TB-03c | role-bound session reaches 0 rows of the other tenant |
| TB-04 | `FORCE ROW LEVEL SECURITY` constrains the table owner |
| TB-05 | a `BYPASSRLS` role reads **every** tenant |

TB-02b and TB-05 are the two that matter most. They are deliberately written as
passing assertions of a weakness, not as failures: the pattern behaves exactly as
designed, and the design has limits.

---

## 7. Relationship to the rest of the repository

- `postgresql/setup.sql` — both policy models, preserved unchanged.
- `postgresql/run_lab.sh` + `postgresql/lab.mjs` — the original 36-check lab
  (`RESULT n/36 PASS`), preserved unchanged.
- `postgresql/mutation_check.py` — five policy mutations (`RLS-02`, `RLS-03`, `RLS-09`,
  `RLS-11`, `RLS-20`); weakening a policy must fail the build.
- `postgresql/trust_boundary_check.sh` — **added** for this document. It does not modify
  or replace the original lab.

---

## 8. What was actually tested

Scope bounds for every claim above.

- **Environment:** a single disposable PostgreSQL **18.4** (Homebrew) cluster on
  macOS, loopback only, one table, five application roles, three synthetic rows.
  CI runs the original 36-check lab, the five mutations and these ten checks on
  `ubuntu-24.04` against whichever PostgreSQL server tools that runner image provides
  — the workflow probes `/usr/lib/postgresql/*/bin` and prints the version into the
  job log rather than pinning one; **16.16 was observed** on the run for commit
  `4db97cf`. The historical 16.16 recording in `docs/reproducibility.md` used a
  pinned embedded distribution and is a separate environment from both. No other
  version, platform or configuration was tested.
- **Tested:** L1, L3 (TB-02b), L4 (TB-05), L5 (TB-04), fail-closed defaults (TB-01/01b),
  role-bound enforcement (TB-03a/b/c).
- **NOT tested — reasoned from PostgreSQL's documented behaviour and schema review,
  not from execution here:** L2 (connection pooling — no pooler is involved in this
  lab at all), L6 (referential-integrity side channels), L7 (COPY, replication,
  backups, `SECURITY DEFINER`, extensions), L8 (timing side channels), L9 (role
  attribute drift over time).
- **Not evidence of production security.** Ten passing checks on a synthetic
  three-row fixture demonstrate the stated behaviours under the stated conditions and
  nothing beyond them.
