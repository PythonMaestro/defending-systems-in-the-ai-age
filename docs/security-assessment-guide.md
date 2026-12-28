# Security assessment guide

The `assessments/` directory is a **proposed assessment plan**, not a record of completed testing. Every one of the 373 scenarios and all 22 requirement groups carry status `OPEN`. Read that literally: nothing here has been executed against a deployed system.

This guide explains how to use the data without overstating it.

## The files

| File | Rows | What it is |
|---|---:|---|
| `V4G4_Threat_Defense_Traceability.csv` | 40 | One row per mapped threat family: attacker objective, enforcement point, secondary control, independence dependency, detection signal, containment, residual risk, scoped acceptance, and the evidence a real assessment would have to observe. |
| `V4G6_Threat_Coverage_Matrix.csv` | 40 | Each family's canonical scenario and candidate scenario count, with `integration_status`. |
| `V4G6_Assessment_Criteria.csv` | 373 | The proposed scenarios: chapter, owner role, scenario statement, pass / fail / inconclusive rules, required evidence artifacts, measurement requirements. |
| `V4G6_Requirement_Group_Crosswalk.csv` | 22 | Requirement groups, their candidate child scenarios, unresolved scope or gap, and the aggregation rule. |
| `V4G6_Unified_Evidence_Ledger.csv` | 395 | The 373 scenarios plus the 22 groups in one ledger, carrying provenance fields including prior rule text. |
| `V4G6_Assessment_Run_Record_Template.csv` | 373 | One blank run record per scenario, to be filled in when a scenario is actually executed. |
| `V4G7_Identifier_Index.csv` | 608 | Every identifier, its type, description, source and status. |

Each status column is explicit: scenarios are `OPEN`, requirement groups are `OPEN` (one is `OPEN FEATURE GATE`), and threat families are `OPEN / NOT EXECUTED`.

## Working through a scenario

1. **Start from the chapter.** Read the book chapter, then its row in `V4G4_Threat_Defense_Traceability.csv`. The traceability row tells you what the control is supposed to achieve and what evidence would demonstrate it.
2. **Locate the scoped case.** Use `V4G7_Identifier_Index.csv` and the unified ledger to find the candidate scenario and its identifier.
3. **Adapt the criteria to your environment.** The acceptance criteria are row-specific and written for a generic boundary. Rewrite them for an authorized, isolated environment you control.
4. **Freeze the parameters before testing.** Record the actual boundary, the revision under test, the expected decisions, and the observation coverage *first*. Deciding what counts as a pass after seeing the result is not an assessment.
5. **Record the run.** Copy the matching row of `V4G6_Assessment_Run_Record_Template.csv` and complete it: authorization scope, fixture revision, method and case population, expected results and numeric bounds, observation window and clock, independent oracle and observer, control dependencies and separation, collected evidence reference, observed counts and outcome, reviewer and date, expiry.
6. **Aggregate requirement groups separately.** A requirement group is satisfied only under its own aggregation rule. Candidate child links are *candidate* links — they do not prove the requirement is complete.

## Rules that keep the results honest

- **Missing evidence is not a PASS.** If you did not observe it, the outcome is `INCONCLUSIVE`. Each scenario has an explicit `inconclusive_rule` for exactly this reason.
- **An unexecuted scenario stays OPEN.** Do not change a status column without a completed run record behind it.
- **A negative result is a result.** The `fail_rule` and `negative_rule` columns exist so a failure is recorded, not reinterpreted.
- **Independence matters.** Several rows carry an `independence_dependency`: the control cannot be verified by the same component that enforces it. An observer that shares a failure mode with the thing it observes is not an independent oracle.
- **Evidence expires.** The run record has an `expiry_or_invalidation` field. A pass against revision *N* says nothing about revision *N+1*.
- **Do not inflate coverage.** The 40 mapped families are **not exhaustive**, and the candidate counts in the coverage matrix are editorial mappings, not executed tests.

## Provenance fields

The ledger deliberately retains historical editorial mapping fields — `prior_pass_rule`, `prior_fail_rule`, `prior_measurement_requirements`, `reviewed_candidate_threat_families`, `historical_context_note` — so earlier mappings are visible rather than silently overwritten. Where a `historical_context_note` says historical scenario text is retained, use the **current** criterion and the current manuscript.

The identifier index includes some historical source identifiers whose underlying draft material is not distributed with this companion. An identifier appearing there is not a promise that its source document is available.

## Relationship to the executed local tests

The 715 Python test methods and 36 PostgreSQL checks are **separate** from this catalogue. They are executed, offline, component-level fixture results. They do not close any of the 373 scenarios, which are scoped at the level of a deployed system.

Keep the two apart in anything you report. Conflating "715 local tests pass" with "the assessment programme passed" is precisely the error this file structure is designed to prevent.

## Authorization

Run any adapted scenario only against systems you own or have explicit written permission to test. Nothing in this catalogue authorizes scanning, probing or testing third-party systems.
