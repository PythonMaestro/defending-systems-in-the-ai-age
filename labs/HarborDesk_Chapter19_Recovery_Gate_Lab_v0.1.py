"""Offline fictional incident recovery state machine. No live response or restoration."""

from dataclasses import dataclass, replace
import unittest

STAGES = (
    "restricted",
    "contained",
    "remediated",
    "restored_isolated",
    "limited_service",
    "normal_service",
)
NEEDED = {
    "contained": {"restriction_verified", "evidence_preserved"},
    "remediated": {"cause_addressed", "trust_reestablished"},
    "restored_isolated": {"candidate_verified", "restore_reconciled"},
    "limited_service": {
        "tenant_boundaries",
        "monitoring_verified",
        "dependencies_ready",
    },
    "normal_service": {
        "limited_service_verified",
        "continuity_reconciled",
    },
}
ALL_KINDS = set().union(*NEEDED.values())
MAX_AGE = 60
MAX_RECORDS = 64
MIN_LIMITED_DWELL = 5  # synthetic ticks; deployment-specific


@dataclass(frozen=True)
class Incident:
    case: str = "case1"
    scope: str = "north-fixture"
    generation: int = 1
    stage: str = "restricted"
    entered: int = 100


@dataclass(frozen=True)
class Record:
    kind: str
    case: str = "case1"
    scope: str = "north-fixture"
    generation: int = 1
    observed: int = 105
    status: str = "verified"


@dataclass(frozen=True)
class Review:
    case: str = "case1"
    scope: str = "north-fixture"
    generation: int = 1
    target: str = "contained"
    active: bool = True
    independent: bool = True
    expires: int = 120
    issued: int = 105


@dataclass(frozen=True)
class Decision:
    state: Incident
    eligible: bool
    reasons: tuple


def integer(x):
    return type(x) is int and x >= 0


def valid_state(s):
    return (
        type(s) is Incident
        and s.stage in STAGES
        and type(s.case) is str
        and bool(s.case)
        and type(s.scope) is str
        and bool(s.scope)
        and integer(s.generation)
        and integer(s.entered)
    )


def binds(obj, s):
    return (
        obj.case == s.case
        and obj.scope == s.scope
        and integer(obj.generation)
        and obj.generation == s.generation
    )


def advance(s, target, records, approval, *, now):
    (
        "Checks trusted fixture assertions. No real identity, "
        "approval, "
        "or effects."
    )
    if not valid_state(s):
        raise ValueError("invalid incident")
    issues = set()
    if not integer(now) or now < s.entered:
        return Decision(s, False, ("invalid_clock",))
    index = STAGES.index(s.stage)
    if index == len(STAGES) - 1 or target != STAGES[index + 1]:
        return Decision(s, False, ("invalid_transition",))
    if (
        type(approval) is not Review
        or not binds(approval, s)
        or approval.target != target
        or approval.active is not True
        or approval.independent is not True
        or not integer(approval.expires)
        or now >= approval.expires
        or not integer(approval.issued)
        or not s.entered < approval.issued <= now
    ):
        issues.add("review_required")
    if (
        s.stage == "limited_service"
        and now - s.entered < MIN_LIMITED_DWELL
    ):
        issues.add("limited_dwell")
    if type(records) is not list or len(records) > MAX_RECORDS:
        return Decision(s, False, ("invalid_manifest",))
    found = {}
    for e in records:
        if (
            type(e) is not Record
            or type(e.kind) is not str
            or e.kind not in ALL_KINDS
        ):
            issues.add("invalid_record")
            continue
        if not binds(e, s):
            issues.add("scope:" + e.kind)
            continue
        if e.kind in found and found[e.kind] != e:
            issues.add("conflict:" + e.kind)
        found[e.kind] = e
        if (
            not integer(e.observed)
            or not 0 <= now - e.observed <= MAX_AGE
        ):
            issues.add("freshness:" + e.kind)
        elif e.kind in NEEDED[target] and e.observed <= s.entered:
            issues.add("prestage:" + e.kind)
        if (
            target == "normal_service"
            and e.kind == "limited_service_verified"
            and integer(e.observed)
            and e.observed < s.entered + MIN_LIMITED_DWELL
        ):
            issues.add("limited_evidence_dwell")
        if e.status != "verified":
            issues.add("unverified:" + e.kind)
    # Prior-stage assertions must still be present and current in this
    # fixture.
    required = set().union(*(NEEDED[x] for x in STAGES[1 : index + 2]))
    issues.update("missing:" + k for k in required - found.keys())
    if type(approval) is Review and integer(approval.issued):
        if any(
            integer(found[k].observed)
            and found[k].observed > approval.issued
            for k in required & found.keys()
        ):
            issues.add("review_precedes_evidence")
    if issues:
        return Decision(s, False, tuple(sorted(issues)))
    return Decision(replace(s, stage=target, entered=now), True, ())


def restrict(s, *, now):
    """New concern/reopened case invalidates prior generation of assertions."""
    if not valid_state(s) or not integer(now) or now < s.entered:
        raise ValueError("invalid restriction")
    return replace(
        s, stage="restricted", generation=s.generation + 1, entered=now
    )


def records_for(target, **kwargs):
    index = STAGES.index(target)
    kinds = set().union(*(NEEDED[x] for x in STAGES[1 : index + 1]))
    return [replace(Record(k), **kwargs) for k in sorted(kinds)]


class Tests(unittest.TestCase):
    def check(
        self,
        s=None,
        target="contained",
        records=None,
        approval=None,
        now=110,
    ):
        s = Incident() if s is None else s
        return advance(
            s,
            target,
            records_for(target) if records is None else records,
            Review(target=target) if approval is None else approval,
            now=now,
        )

    def deny(self, **kwargs):
        r = self.check(**kwargs)
        self.assertFalse(r.eligible)
        self.assertEqual(r.state, kwargs.get("s", Incident()))

    def modified(self, **kwargs):
        r = records_for("contained")
        r[0] = replace(r[0], **kwargs)
        return r

    def test_contained(self):
        self.assertEqual(self.check().state.stage, "contained")

    def test_full_path(self):
        s = Incident()
        history = []
        for i, target in enumerate(STAGES[1:], 1):
            now = 100 + i * 5
            history.extend(
                Record(k, observed=now) for k in sorted(NEEDED[target])
            )
            d = advance(
                s,
                target,
                history,
                Review(target=target, expires=200, issued=now),
                now=now,
            )
            self.assertTrue(d.eligible, d.reasons)
            s = d.state
        self.assertEqual(s.stage, "normal_service")

    def test_missing_one(self):
        self.deny(records=records_for("contained")[:1])

    def test_empty(self):
        self.deny(records=[])

    def test_skip(self):
        self.deny(target="normal_service")

    def test_repeat_stage(self):
        self.deny(s=Incident(stage="contained"))

    def test_normal_terminal(self):
        self.deny(s=Incident(stage="normal_service"))

    def test_wrong_case(self):
        self.deny(records=self.modified(case="case2"))

    def test_wrong_scope(self):
        self.deny(records=self.modified(scope="south-fixture"))

    def test_wrong_generation(self):
        self.deny(records=self.modified(generation=0))

    def test_boolean_generation(self):
        self.deny(records=self.modified(generation=True))

    def test_failed(self):
        self.deny(records=self.modified(status="failed"))

    def test_unknown(self):
        self.deny(records=self.modified(status="unknown"))

    def test_stale(self):
        self.deny(
            s=Incident(entered=0), records=self.modified(observed=49)
        )

    def test_fresh_boundary(self):
        self.assertTrue(
            self.check(
                s=Incident(entered=0),
                records=self.modified(observed=50),
            ).eligible
        )

    def test_future(self):
        self.deny(records=self.modified(observed=111))

    def test_pre_stage(self):
        self.deny(records=self.modified(observed=99))

    def test_bad_timestamp(self):
        self.deny(records=self.modified(observed=True))

    def test_unknown_kind(self):
        self.deny(records=self.modified(kind="unrecognized"))

    def test_bad_record(self):
        self.deny(records=records_for("contained") + [{}])

    def test_duplicate_exact(self):
        r = records_for("contained")
        self.assertTrue(self.check(records=r + r).eligible)

    def test_conflicting_records(self):
        r = records_for("contained")
        self.deny(records=r + [replace(r[0], observed=106)])

    def test_conflict_reverse(self):
        r = records_for("contained")
        self.deny(records=[replace(r[0], status="failed")] + r)

    def test_invalid_manifest(self):
        self.deny(records=tuple(records_for("contained")))

    def test_record_bound(self):
        self.deny(records=records_for("contained") * 33)

    def test_not_independent(self):
        self.deny(approval=Review(independent=False))

    def test_inactive(self):
        self.deny(approval=Review(active=False))

    def test_truthy_active(self):
        self.deny(approval=Review(active=1))

    def test_wrong_review_target(self):
        self.deny(approval=Review(target="remediated"))

    def test_wrong_review_case(self):
        self.deny(approval=Review(case="case2"))

    def test_wrong_review_scope(self):
        self.deny(approval=Review(scope="south-fixture"))

    def test_wrong_review_generation(self):
        self.deny(approval=Review(generation=0))

    def test_review_expired(self):
        self.deny(approval=Review(expires=110))

    def test_bad_review_expiration(self):
        self.deny(approval=Review(expires=True))

    def test_bad_clock(self):
        self.deny(now=True)

    def test_clock_regression(self):
        self.deny(now=99)

    def test_prior_evidence_required(self):
        self.deny(
            s=Incident(stage="contained"),
            target="remediated",
            records=[Record(k) for k in NEEDED["remediated"]],
        )

    def test_prior_evidence_conflict_blocks(self):
        r = records_for("remediated")
        self.deny(
            s=Incident(stage="contained"),
            target="remediated",
            records=r
            + [Record("restriction_verified", status="failed")],
        )

    def test_restrict_new_generation(self):
        s = restrict(Incident(stage="normal_service"), now=110)
        self.assertEqual(
            (s.stage, s.generation, s.entered), ("restricted", 2, 110)
        )

    def test_restrict_invalidates_old(self):
        self.deny(s=restrict(Incident(), now=110), now=111)

    def test_restrict_fresh_eligible(self):
        s = restrict(Incident(), now=110)
        self.assertTrue(
            self.check(
                s=s,
                records=records_for(
                    "contained", generation=2, observed=111
                ),
                approval=Review(generation=2, issued=111),
                now=112,
            ).eligible
        )

    def test_restrict_clock_regression(self):
        with self.assertRaises(ValueError):
            restrict(Incident(), now=99)

    def test_invalid_state(self):
        with self.assertRaises(ValueError):
            self.check(s=Incident(stage="invented"))

    def test_monitoring_required(self):
        r = [
            x
            for x in records_for("limited_service")
            if x.kind != "monitoring_verified"
        ]
        self.deny(
            s=Incident(stage="restored_isolated"),
            target="limited_service",
            records=r,
        )

    def test_tenant_required(self):
        r = [
            x
            for x in records_for("limited_service")
            if x.kind != "tenant_boundaries"
        ]
        self.deny(
            s=Incident(stage="restored_isolated"),
            target="limited_service",
            records=r,
        )

    def test_no_normal_without_limited_verification(self):
        r = [
            x
            for x in records_for("normal_service")
            if x.kind != "limited_service_verified"
        ]
        self.deny(
            s=Incident(stage="limited_service"),
            target="normal_service",
            records=r,
        )

    def test_same_instant_evidence_denied(self):
        self.deny(records=records_for("contained", observed=100))

    def test_preissued_review_denied(self):
        self.deny(approval=Review(issued=100))

    def test_limited_service_observation_bound(self):
        s = Incident(stage="limited_service", entered=100)
        self.deny(
            s=s,
            target="normal_service",
            records=records_for("normal_service", observed=101),
            approval=Review(target="normal_service", issued=101),
            now=104,
        )
        self.deny(
            s=s,
            target="normal_service",
            records=records_for("normal_service", observed=101),
            approval=Review(target="normal_service", issued=105),
            now=105,
        )
        self.assertTrue(
            self.check(
                s=s,
                target="normal_service",
                records=records_for("normal_service", observed=105),
                approval=Review(target="normal_service", issued=105),
                now=105,
            ).eligible
        )

    def test_approval_precedes_new_evidence(self):
        s = Incident(stage="limited_service", entered=100)
        records = records_for("normal_service", observed=105)
        self.deny(
            s=s,
            target="normal_service",
            records=records,
            approval=Review(target="normal_service", issued=101),
            now=105,
        )
        self.assertTrue(
            self.check(
                s=s,
                target="normal_service",
                records=records,
                approval=Review(target="normal_service", issued=105),
                now=105,
            ).eligible
        )
        self.deny(
            s=s,
            target="normal_service",
            records=records_for("normal_service", observed=106),
            approval=Review(target="normal_service", issued=105),
            now=106,
        )


if __name__ == "__main__":
    unittest.main(verbosity=2)
