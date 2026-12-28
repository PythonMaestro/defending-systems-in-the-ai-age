"""Offline verification and release-evidence exercise. No network or real data."""

from dataclasses import dataclass, replace
import itertools
import unittest
import re

REQUIREMENTS = {
    "tenant_isolation": ("policy_matrix", "integration"),
    "current_authority": ("policy_matrix", "integration"),
    "approval_boundary": ("policy_matrix", "integration"),
    "evidence_health": ("policy_matrix", "integration"),
}
BUILD = "fixture-build-v1"
ENV = "synthetic-staging"
NOW = 100
AGE = 25
HEX = re.compile(r"[a-f0-9]{64}", re.ASCII)


@dataclass(frozen=True)
class Request:
    actor_tenant: str = "north"
    resource_tenant: str = "north"
    active: bool = True
    allowed_role: bool = True
    approved: bool = True
    evidence_healthy: bool = True
    autonomous: bool = False


def permit(r):
    """Illustrative conservative sensitive-write policy; no actual write."""
    return (
        r.actor_tenant in ("north", "south")
        and r.resource_tenant == r.actor_tenant
        and r.active is True
        and r.allowed_role is True
        and r.approved is True
        and r.evidence_healthy is True
        and r.autonomous is False
    )


def expected_matrix():
    """Explicit expected allow cases: only two out of the finite 128 combinations."""
    allowed = {
        Request("north", "north", True, True, True, True, False),
        Request("south", "south", True, True, True, True, False),
    }
    for a, b, *flags in itertools.product(
        ("north", "south"), ("north", "south"), *[(False, True)] * 5
    ):
        r = Request(a, b, *flags)
        yield r, r in allowed


def evaluate(policy):
    return tuple(
        r
        for r, expected in expected_matrix()
        if policy(r) is not expected
    )


@dataclass(frozen=True)
class Evidence:
    requirement: str
    kind: str
    build: str
    environment: str
    observed: int
    status: str
    reviewer: str
    digest: str


def fixture(requirement, kind, **kwargs):
    return replace(
        Evidence(
            requirement,
            kind,
            BUILD,
            ENV,
            90,
            "pass",
            "reviewer-a",
            "a" * 64,
        ),
        **kwargs
    )


def complete_fixture():
    return [
        fixture(req, kind)
        for req, kinds in REQUIREMENTS.items()
        for kind in kinds
    ]


@dataclass(frozen=True)
class Gate:
    eligible: bool
    blockers: tuple


def release_gate(records, *, build=BUILD, environment=ENV, now=NOW):
    (
        "Checks a trusted synthetic evidence manifest, not underlying "
        "artifact truth."
    )
    if (
        type(now) is not int
        or now < 0
        or type(records) is not list
        or len(records) > 64
    ):
        return Gate(False, ("invalid_manifest",))
    if (
        type(build) is not str
        or not build
        or type(environment) is not str
        or not environment
    ):
        return Gate(False, ("invalid_context",))
    found = {}
    problems = set()
    for e in records:
        if type(e) is not Evidence:
            problems.add("invalid_record")
            continue
        if type(e.requirement) is not str or type(e.kind) is not str:
            problems.add("invalid_record")
            continue
        if (
            e.requirement not in REQUIREMENTS
            or e.kind not in REQUIREMENTS[e.requirement]
        ):
            problems.add("unexpected_record")
            continue
        k = e.requirement + ":" + e.kind
        if k in found and found[k] != e:
            problems.add("conflict:" + k)
        found[k] = e
        if e.build != build or e.environment != environment:
            problems.add("scope:" + k)
        if (
            type(e.observed) is not int
            or not 0 <= now - e.observed <= AGE
        ):
            problems.add("freshness:" + k)
        if e.status != "pass":
            problems.add("nonpass:" + k)
        if type(e.reviewer) is not str or not e.reviewer.strip():
            problems.add("reviewer:" + k)
        if type(e.digest) is not str or HEX.fullmatch(e.digest) is None:
            problems.add("digest:" + k)
    for req, kinds in REQUIREMENTS.items():
        for kind in kinds:
            k = req + ":" + kind
            if k not in found:
                problems.add("missing:" + k)
    return Gate(not problems, tuple(sorted(problems)))


class VerificationTests(unittest.TestCase):
    def test_matrix_count(self):
        self.assertEqual(len(list(expected_matrix())), 128)

    def test_positive_count(self):
        self.assertEqual(sum(x for _, x in expected_matrix()), 2)

    def test_policy_matrix(self):
        self.assertEqual(evaluate(permit), ())

    def test_tenant_mismatch(self):
        self.assertFalse(permit(Request(resource_tenant="south")))

    def test_unknown_tenant(self):
        self.assertFalse(
            permit(
                Request(
                    actor_tenant="unknown", resource_tenant="unknown"
                )
            )
        )

    def test_inactive(self):
        self.assertFalse(permit(Request(active=False)))

    def test_role(self):
        self.assertFalse(permit(Request(allowed_role=False)))

    def test_approval(self):
        self.assertFalse(permit(Request(approved=False)))

    def test_evidence_outage(self):
        self.assertFalse(permit(Request(evidence_healthy=False)))

    def test_autonomy(self):
        self.assertFalse(permit(Request(autonomous=True)))

    def test_truthy_not_authority(self):
        self.assertFalse(permit(Request(active=1)))

    def test_falsey_not_explicit(self):
        self.assertFalse(permit(Request(autonomous=0)))

    def test_fault_tenant(self):
        self.assertTrue(
            evaluate(
                lambda r: permit(
                    replace(r, resource_tenant=r.actor_tenant)
                )
            )
        )

    def test_fault_authority(self):
        self.assertTrue(
            evaluate(lambda r: permit(replace(r, active=True)))
        )

    def test_fault_role(self):
        self.assertTrue(
            evaluate(lambda r: permit(replace(r, allowed_role=True)))
        )

    def test_fault_approval(self):
        self.assertTrue(
            evaluate(lambda r: permit(replace(r, approved=True)))
        )

    def test_fault_evidence(self):
        self.assertTrue(
            evaluate(
                lambda r: permit(replace(r, evidence_healthy=True))
            )
        )

    def test_fault_autonomy(self):
        self.assertTrue(
            evaluate(lambda r: permit(replace(r, autonomous=False)))
        )

    def test_fault_all_denied(self):
        self.assertTrue(evaluate(lambda r: False))

    def test_fault_all_allowed(self):
        self.assertTrue(evaluate(lambda r: True))

    def test_complete(self):
        self.assertEqual(
            release_gate(complete_fixture()), Gate(True, ())
        )

    def test_missing_all(self):
        self.assertEqual(len(release_gate([]).blockers), 8)

    def test_missing_one(self):
        self.assertFalse(release_gate(complete_fixture()[:-1]).eligible)

    def test_unit_only(self):
        self.assertFalse(
            release_gate(
                [
                    e
                    for e in complete_fixture()
                    if e.kind == "policy_matrix"
                ]
            ).eligible
        )

    def change(self, **kwargs):
        r = complete_fixture()
        r[0] = replace(r[0], **kwargs)
        return release_gate(r)

    def test_failed(self):
        self.assertFalse(self.change(status="fail").eligible)

    def test_skipped(self):
        self.assertFalse(self.change(status="skipped").eligible)

    def test_unknown(self):
        self.assertFalse(self.change(status="unknown").eligible)

    def test_waived(self):
        self.assertFalse(self.change(status="waived").eligible)

    def test_wrong_build(self):
        self.assertFalse(self.change(build="previous").eligible)

    def test_wrong_environment(self):
        self.assertFalse(self.change(environment="local").eligible)

    def test_stale(self):
        self.assertFalse(self.change(observed=74).eligible)

    def test_fresh_boundary(self):
        self.assertTrue(self.change(observed=75).eligible)

    def test_future(self):
        self.assertFalse(self.change(observed=101).eligible)

    def test_bad_timestamp(self):
        self.assertFalse(self.change(observed=True).eligible)

    def test_no_reviewer(self):
        self.assertFalse(self.change(reviewer=" ").eligible)

    def test_digest_syntax(self):
        self.assertFalse(self.change(digest="not-a-digest").eligible)

    def test_unknown_requirement(self):
        self.assertFalse(self.change(requirement="invented").eligible)

    def test_unknown_kind(self):
        self.assertFalse(self.change(kind="other").eligible)

    def test_duplicate(self):
        r = complete_fixture()
        self.assertTrue(release_gate(r + [r[0]]).eligible)

    def test_conflict_both_orders(self):
        r = complete_fixture()
        bad = replace(r[0], status="fail")
        self.assertFalse(release_gate(r + [bad]).eligible)
        self.assertFalse(release_gate([bad] + r).eligible)

    def test_different_pass_conflict(self):
        r = complete_fixture()
        self.assertFalse(
            release_gate(r + [replace(r[0], reviewer="b")]).eligible
        )

    def test_bad_record(self):
        self.assertFalse(
            release_gate(complete_fixture() + [{}]).eligible
        )

    def test_bad_record_bound(self):
        self.assertFalse(release_gate(complete_fixture() * 9).eligible)

    def test_bad_manifest(self):
        self.assertFalse(
            release_gate(tuple(complete_fixture())).eligible
        )

    def test_bad_clock(self):
        self.assertFalse(
            release_gate(complete_fixture(), now=True).eligible
        )

    def test_empty_context(self):
        self.assertFalse(
            release_gate(complete_fixture(), build="").eligible
        )

    def test_context_changes(self):
        self.assertFalse(
            release_gate(complete_fixture(), build="v2").eligible
        )

    def test_digest_is_not_proof(self):
        # This gate checks metadata only; a syntactically valid placeholder is not verified.
        self.assertTrue(self.change(digest="b" * 64).eligible)


if __name__ == "__main__":
    unittest.main(verbosity=2)
