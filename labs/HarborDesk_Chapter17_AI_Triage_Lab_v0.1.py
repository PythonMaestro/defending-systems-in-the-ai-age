"""Offline deterministic security triage fixture, not an LLM or response executor."""

from dataclasses import dataclass, replace
import re
import unittest

IDENT = re.compile(r"[a-z0-9_-]{1,40}", re.ASCII)
KINDS = {
    "denied_access",
    "unexpected_change",
    "missing_heartbeat",
    "egress_denied",
}
CLAIMS = {
    "review_access": "denied_access",
    "review_change": "unexpected_change",
    "review_visibility": "missing_heartbeat",
    "review_egress": "egress_denied",
}
MAX_RECORDS = 64
MAX_CITES = 8
MAX_AGE = 120


@dataclass(frozen=True)
class Evidence:
    eid: str
    tenant: str
    case: str
    kind: str
    observed: int
    revision: int


@dataclass(frozen=True)
class Context:
    tenant: str
    case: str
    revision: int
    now: int
    reviewer_active: bool


@dataclass(frozen=True)
class Result:
    status: str
    claim: str | None = None
    references: tuple = ()


def identifier(v):
    return type(v) is str and IDENT.fullmatch(v) is not None


def integer(v):
    return type(v) is int and 0 <= v <= 1_000_000


def context_ok(ctx):
    return (
        type(ctx) is Context
        and ctx.tenant in ("north", "south")
        and identifier(ctx.case)
        and integer(ctx.revision)
        and integer(ctx.now)
        and ctx.reviewer_active is True
    )


def eligible(e, ctx):
    return (
        type(e) is Evidence
        and identifier(e.eid)
        and e.tenant == ctx.tenant
        and e.case == ctx.case
        and type(e.kind) is str
        and e.kind in KINDS
        and integer(e.observed)
        and integer(e.revision)
        and e.revision == ctx.revision
        and 0 <= ctx.now - e.observed <= MAX_AGE
    )


def select_evidence(records, ctx):
    """Authenticated, authorized case context and evidence provenance are assumptions."""
    if not context_ok(ctx):
        raise ValueError("context")
    if type(records) is not list or len(records) > MAX_RECORDS:
        raise ValueError("record bound")
    selected = {}
    for e in records:
        if not eligible(e, ctx):
            continue
        if e.eid in selected and selected[e.eid] != e:
            raise ValueError("conflicting evidence")
        selected[e.eid] = e
    return selected


def project_for_model(records, ctx):
    selected = select_evidence(records, ctx)
    # No arbitrary text, identities, customer payload or raw log body.
    return tuple(
        (e.eid, e.kind)
        for e in sorted(selected.values(), key=lambda x: x.eid)
    )


def review(proposal, records, ctx):
    (
        "Only a structured recommendation; no execution, approval or "
        "case closure."
    )
    try:
        selected = select_evidence(records, ctx)
    except ValueError:
        return Result("manual_review_required")
    if type(proposal) is not dict or set(proposal) != {
        "claim",
        "references",
    }:
        return Result("manual_review_required")
    claim, refs = proposal["claim"], proposal["references"]
    if type(claim) is not str:
        return Result("manual_review_required")
    if claim == "abstain" and type(refs) is list and not refs:
        return Result("manual_review_required")
    if (
        claim not in CLAIMS
        or type(refs) is not list
        or not 1 <= len(refs) <= MAX_CITES
    ):
        return Result("manual_review_required")
    if not all(identifier(r) for r in refs) or len(set(refs)) != len(
        refs
    ):
        return Result("manual_review_required")
    if not all(
        r in selected and selected[r].kind == CLAIMS[claim]
        for r in refs
    ):
        return Result("manual_review_required")
    return Result(
        "recommendation_for_review", claim, tuple(sorted(refs))
    )


def evidence(**kwargs):
    return replace(
        Evidence("e1", "north", "c1", "denied_access", 90, 1), **kwargs
    )


def context(**kwargs):
    return replace(Context("north", "c1", 1, 100, True), **kwargs)


def proposal(claim="review_access", references=None):
    return {
        "claim": claim,
        "references": ["e1"] if references is None else references,
    }


class Tests(unittest.TestCase):
    def check(self, p=None, records=None, ctx=None):
        return review(
            proposal() if p is None else p,
            [evidence()] if records is None else records,
            context() if ctx is None else ctx,
        )

    def reject(self, **kwargs):
        self.assertEqual(
            self.check(**kwargs), Result("manual_review_required")
        )

    def test_valid(self):
        self.assertEqual(
            self.check(),
            Result(
                "recommendation_for_review", "review_access", ("e1",)
            ),
        )

    def test_projection(self):
        self.assertEqual(
            project_for_model([evidence()], context()),
            (("e1", "denied_access"),),
        )

    def test_empty(self):
        self.reject(records=[])

    def test_unknown_reference(self):
        self.reject(p=proposal(references=["missing"]))

    def test_cross_tenant(self):
        self.reject(records=[evidence(tenant="south")])

    def test_cross_case(self):
        self.reject(records=[evidence(case="c2")])

    def test_old_revision(self):
        self.reject(records=[evidence(revision=0)])

    def test_stale_record(self):
        self.reject(ctx=context(now=211))

    def test_age_inclusive(self):
        self.assertEqual(
            self.check(ctx=context(now=210)).status,
            "recommendation_for_review",
        )

    def test_future_record(self):
        self.reject(records=[evidence(observed=101)])

    def test_inactive_reviewer(self):
        self.reject(ctx=context(reviewer_active=False))

    def test_unknown_tenant(self):
        self.reject(ctx=context(tenant="alien"))

    def test_boolean_clock(self):
        self.reject(ctx=context(now=True))

    def test_boolean_revision(self):
        self.reject(records=[evidence(revision=True)])

    def test_boolean_reviewer(self):
        self.reject(ctx=context(reviewer_active=1))

    def test_unknown_claim(self):
        self.reject(p=proposal("confirmed_breach"))

    def test_block(self):
        self.reject(p=proposal("block_account"))

    def test_close_case(self):
        self.reject(p=proposal("close_case"))

    def test_extra_action(self):
        self.reject(p=dict(proposal(), action="block"))

    def test_extra_text(self):
        self.reject(
            p=dict(proposal(), narrative="synthetic instruction")
        )

    def test_missing_field(self):
        self.reject(p={"claim": "review_access"})

    def test_wrong_claim_type(self):
        self.reject(p=proposal(["review_access"]))

    def test_nonlist_refs(self):
        self.reject(p=proposal(references=("e1",)))

    def test_empty_refs(self):
        self.reject(p=proposal(references=[]))

    def test_too_many_refs(self):
        self.reject(p=proposal(references=["e1"] * 9))

    def test_duplicate_refs(self):
        self.reject(p=proposal(references=["e1", "e1"]))

    def test_bad_id(self):
        self.reject(p=proposal(references=["e1\n"]))

    def test_unhashable_id(self):
        self.reject(p=proposal(references=[{}]))

    def test_wrong_evidence_kind(self):
        self.reject(records=[evidence(kind="egress_denied")])

    def test_abstain(self):
        self.reject(p=proposal("abstain", []))

    def test_abstain_with_refs(self):
        self.reject(p=proposal("abstain"))

    def test_conflict(self):
        self.reject(records=[evidence(), evidence(observed=91)])

    def test_exact_duplicate(self):
        self.assertEqual(
            self.check(records=[evidence(), evidence()]), self.check()
        )

    def test_record_bound(self):
        self.reject(records=[evidence()] * 65)

    def test_record_wrong_type(self):
        self.reject(records=(evidence(),))

    def test_projection_scope(self):
        r = [
            evidence(),
            evidence(eid="e2", tenant="south"),
            evidence(eid="e3", case="c2"),
        ]
        self.assertEqual(
            project_for_model(r, context()), (("e1", "denied_access"),)
        )

    def test_projection_bad_context(self):
        with self.assertRaises(ValueError):
            project_for_model(
                [evidence()], context(reviewer_active=False)
            )

    def test_multiple_refs(self):
        r = [evidence(), evidence(eid="e2")]
        self.assertEqual(
            self.check(
                p=proposal(references=["e2", "e1"]), records=r
            ).references,
            ("e1", "e2"),
        )

    def test_mixed_claim_refs(self):
        self.reject(
            p=proposal(references=["e2", "e1"]),
            records=[
                evidence(),
                evidence(eid="e2", kind="egress_denied"),
            ],
        )

    def test_change(self):
        self.assertEqual(
            self.check(
                p=proposal("review_change"),
                records=[evidence(kind="unexpected_change")],
            ).claim,
            "review_change",
        )

    def test_heartbeat(self):
        self.assertEqual(
            self.check(
                p=proposal("review_visibility"),
                records=[evidence(kind="missing_heartbeat")],
            ).claim,
            "review_visibility",
        )

    def test_egress(self):
        self.assertEqual(
            self.check(
                p=proposal("review_egress"),
                records=[evidence(kind="egress_denied")],
            ).claim,
            "review_egress",
        )

    def test_malformed_record_filtered(self):
        self.reject(records=[{"eid": "e1", "kind": "denied_access"}])

    def test_unknown_kind(self):
        self.reject(records=[evidence(kind="other")])

    def test_revocation_recheck(self):
        self.assertEqual(
            self.check().status, "recommendation_for_review"
        )
        self.reject(ctx=context(reviewer_active=False))

    def test_revised_case_recheck(self):
        self.assertEqual(
            self.check().status, "recommendation_for_review"
        )
        self.reject(ctx=context(revision=2))


if __name__ == "__main__":
    unittest.main(verbosity=2)
