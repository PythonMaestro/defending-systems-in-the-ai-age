# CR-09-review: classification, preconditions, and what the regression suite proves

The historical targeted mutation campaign ran **39 probes** against the shipped
teaching fixtures. **38 were detected; `CR-09-review` survived.** That outcome is
preserved exactly as recorded and is not restated here as anything better. This
document sets out *why* it survived, the **explicit preconditions** under which the
mutation is eligibility-equivalent, and precisely what the regression suite in
`tests/test_recovery_gate_reason_codes.py` does and does not demonstrate.

The full historical 918-mutant campaign has **not** been reproduced. Only the 39
selected probes were re-examined, and of those only `CR-09-review` was re-executed.

---

## 1. The mutation

In `labs/HarborDesk_Chapter19_Recovery_Gate_Lab_v0.1.py`, inside `advance()`:

```diff
-    or not s.entered <  approval.issued <= now
+    or not s.entered <= approval.issued <= now
```

The operand differs **only** when `approval.issued == s.entered` — a review issued at
the exact instant the incident entered its current stage. Everywhere else the two
expressions are identical, so no other input can distinguish them.

At that single boundary:

- **original** adds `review_required` to `issues`
- **mutant** does not

## 2. Why it survived

The lab's own `Tests.deny` helper asserts only that the gate **denied** and that the
incident state was not advanced. It never asserts *why*.

At `approval.issued == s.entered` a second, independent rule also fires, so the
denial is **over-determined**: two sufficient reasons are present, and removing one
leaves the other. An eligibility-only assertion cannot see the difference. This is a
**weak-assertion test gap**, not an equivalent mutant in the strict sense — the
mutation *is* observable, just not through `Decision.eligible`.

## 3. The structural argument, with its preconditions stated

**Claim.** Under the preconditions below, the mutant can never be `eligible` where the
original is not. The mutation is equivalent **with respect to `Decision.eligible`**,
and **not** equivalent with respect to `Decision.reasons`.

The argument is a pincer between two rules that become exact complements at the
boundary. Write `E = s.entered`, and at the boundary `approval.issued == E`.

- **Prestage rule.** For each kind in `NEEDED[target]`, if `e.observed <= E` then
  `prestage:<kind>` is added.
- **Review-ordering rule.** If any required, found record has
  `observed > approval.issued` — i.e. `observed > E` — then `review_precedes_evidence`
  is added.

Every required record must therefore satisfy `observed <= E` or `observed > E`, and:

- choosing `observed > E` for the `NEEDED[target]` kinds to avoid `prestage:*`
  **necessarily** triggers `review_precedes_evidence`;
- choosing `observed <= E` to avoid `review_precedes_evidence` **necessarily**
  triggers `prestage:*` for every `NEEDED[target]` kind.

Either way `issues` is non-empty, so `advance()` returns `eligible=False`. The removed
`review_required` cannot be the deciding reason, because another reason is always
present at this boundary.

**This holds only if all of the following are true:**

| # | Precondition | Why it matters |
|---|---|---|
| P1 | `NEEDED[target]` is **non-empty** for every reachable target | If a target needed no evidence, the prestage rule could not fire and the pincer would open |
| P2 | `NEEDED[target] ⊆ required` | `required` is the union over `STAGES[1:index+2]`, which includes `target`; the review-ordering rule only examines `required & found` |
| P3 | Every required kind is **present** in `found` | Otherwise `missing:<kind>` fires — still not eligible, but by a different rule |
| P4 | Each required record's `observed` is an **integer** and passes freshness | A non-integer or stale `observed` adds `freshness:<kind>` and short-circuits the comparison the argument relies on |
| P5 | The prestage comparison is `<=` and the review-ordering comparison is `>` | These are exact complements at `observed` vs `E`. **If either operator changed, the pincer would no longer be exhaustive and the equivalence claim would fail** |
| P6 | The transition is otherwise reachable — `target == STAGES[index+1]`, not the terminal stage, valid clock, valid manifest | Earlier guards `return` before `review_required` is ever evaluated |

**P5 is the fragile one.** The eligibility-equivalence of `CR-09-review` is not an
intrinsic property of the mutation; it is a consequence of how two *other* rules are
written. A future edit to either comparison could make this same probe
eligibility-distinguishing. The claim must be re-derived, not assumed, if those rules
change.

## 4. Bounded empirical evidence — distinct from the argument above

Section 3 is a **structural argument**. The searches below are **bounded empirical
evidence** that is consistent with it. They do not constitute a proof, and are not
presented as one: both enumerate finite grids and neither explores the full input
space (arbitrary integers, arbitrary record lists up to `MAX_RECORDS`, malformed
types).

Recorded in `evidence/V4G14_CR09_Mutation_Investigation_Transcript.txt`:

| Search | Scope | Result |
|---|---|---|
| Differential harness | **9,792** configurations over stages, targets, clocks, issuance times, observation times | **0** eligibility differences; **3,264** reason-only differences |
| Attempted refutation | **722,600** boundary configurations, brute-forcing `approval.issued == s.entered` | mutant `eligible=True` at boundary: **0**; eligibility-distinguishing inputs: **0** |

The second search was an explicit attempt to *refute* the structural claim and failed
to do so. Failure to refute within a bounded grid is supporting evidence, not proof.

**Therefore:** the correct statement is *"no eligibility-distinguishing input was found
within the enumerated grids, and a structural argument explains why none exists given
P1–P6"* — not *"the mutation is proven equivalent."*

## 5. What the regression suite actually demonstrates

### 5.1 Correction to an earlier characterisation

An earlier report stated that the new assertion *"isolates the boundary so the denial
is no longer over-determined."* **That is wrong**, and the statement is withdrawn.
Over-determination at `approval.issued == s.entered` is a property of the gate's logic
and is **retained**. The suite does not remove it — it *documents* it, in a test named
`test_denial_at_the_boundary_is_over_determined`.

The probe is killed by two different means:

1. **Asserting reason membership at the over-determined input.** Even with two rules
   firing, `review_required` must be *present* in `decision.reasons`. The mutant omits
   it, so the assertion fails.
2. **Choosing a different witness** where the masking rule cannot fire. With evidence
   observed *before* stage entry, the prestage rule already trips, so
   `review_precedes_evidence` is not what distinguishes the two implementations, and
   the reason tuple can be asserted exactly.

### 5.2 Integrity and semantic failures, reported separately

IR-04 requires that the reason-code assertions be shown to distinguish the mutant
**independently of fixture-digest verification**. The suite contains both kinds of
check, and they are reported separately here.

Against the mutant, the **full 9-test suite** produces **4 failures** — one integrity,
three semantic:

| Class | Test | Kind |
|---|---|---|
| `FixtureIntegrity` | `test_lab_matches_the_recorded_manifest_hash` | **integrity** |
| `ReviewIssuanceLowerBound` | `test_denial_at_the_boundary_is_over_determined` | semantic |
| `ReviewIssuanceLowerBound` | `test_isolated_boundary_reason_set_is_exact` | semantic |
| `ReviewIssuanceLowerBound` | `test_review_issued_at_stage_entry_is_rejected_by_name` | semantic |

> **Correction.** `evidence/V4G14_CR09_Mutation_Investigation_Transcript.txt` records
> `FAILED (failures=3)` for this run. The observed count is **4**. The historical
> evidence file is preserved unedited, as required; this document is the correction of
> record, and the re-run is captured in
> `evidence/V4G15_CR09_Semantic_Separation_Transcript.txt`.

Excluding `FixtureIntegrity` entirely — so that **no digest is checked at all** — the
remaining **8 semantic tests** give:

| Implementation | Result | Exit |
|---|---|---|
| Shipped fixture (`322a0481…e930e4`) | **8/8 pass**, 0 failures | 0 |
| `CR-09-review` mutant (`694e2a17…29ead0`) | **3 failures**, 0 errors | 1 |

**This is the IR-04 claim, and it is now evidenced:** the semantic assertions kill the
mutant on their own. The digest check is defence in depth against fixture drift; it is
not what detects this mutation.

Observed failure messages, verbatim:

```
AssertionError: 'review_required' not found in ('review_precedes_evidence',)
AssertionError: Tuples differ:
  ('prestage:evidence_preserved', 'prestage:restriction_verified')
  != ('prestage:evidence_preserved', 'prestage:restriction_verified', 'review_required')
```

## 6. Scope limits

- The probe is detected **in the current repository `HEAD`**, by a suite that did not
  exist at `v1.0.0-rc.1`. The frozen RC.1 tag still carries the historical
  **SURVIVED** result, and that tag is not modified.
- **38 of 39** selected probes were detected historically. One survived. Neither the
  38 nor the full 918-mutant campaign was re-executed; they are marked
  `NOT RE-EXECUTED` in `evidence/V4G14_Targeted_Probe_Reverification.csv` rather than
  inferred.
- Killing one probe is evidence about **one** weak assertion. It is not evidence that
  the suite would detect other mutations, nor that the gate is correct.
- The shipped lab is preserved **byte for byte** and was never edited. All mutant runs
  were performed on disposable copies outside the repository.
