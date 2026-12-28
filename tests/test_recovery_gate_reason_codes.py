"""Reason-code regression tests for the Chapter 19 recovery gate.

Why this file exists
--------------------
A historical targeted mutation campaign ran 39 probes against the shipped
teaching fixtures. Thirty-eight were detected; probe ``CR-09-review``
survived. That probe relaxes the review-issuance lower bound in
``labs/HarborDesk_Chapter19_Recovery_Gate_Lab_v0.1.py``::

    -    or not s.entered <  approval.issued <= now
    +    or not s.entered <= approval.issued <= now

so a review issued at the exact instant the incident entered its current
stage is accepted instead of rejected.

The lab's own ``Tests.deny`` helper asserts only that the gate denied and
that the incident state was not advanced. It never asserts *why* the gate
denied. At the boundary ``approval.issued == s.entered`` a second,
independent rule also fires, so the denial is over-determined and the
weakened bound is invisible to an eligibility-only assertion.

The mutation therefore cannot change the gate's security decision -- it is
equivalent with respect to ``Decision.eligible`` -- but it does change the
``Decision.reasons`` tuple, which is operator-facing output used for triage.
These tests assert the reason codes directly and fail against the mutant.

The shipped lab is a verified teaching fixture and is preserved byte for
byte; it is imported here, never edited. Its SHA-256 is pinned against the
repository manifest so these assertions cannot drift away from the artifact
they describe.
"""

from __future__ import annotations

import hashlib
import importlib.util
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LAB_PATH = ROOT / "labs" / "HarborDesk_Chapter19_Recovery_Gate_Lab_v0.1.py"
MANIFEST = ROOT / "evidence" / "V4G12_Source_SHA256SUMS.txt"
LAB_KEY = "labs/HarborDesk_Chapter19_Recovery_Gate_Lab_v0.1.py"


def _load_lab():
    """Import the preserved fixture by path without executing its test run."""
    spec = importlib.util.spec_from_file_location("_ch19_recovery_gate", LAB_PATH)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


lab = _load_lab()


class FixtureIntegrity(unittest.TestCase):
    """The assertions below describe one exact artifact. Pin it."""

    def test_lab_matches_the_recorded_manifest_hash(self):
        expected = None
        for line in MANIFEST.read_text().splitlines():
            digest, _, path = line.partition("  ")
            if path == LAB_KEY:
                expected = digest
                break
        self.assertIsNotNone(expected, f"{LAB_KEY} absent from {MANIFEST.name}")
        actual = hashlib.sha256(LAB_PATH.read_bytes()).hexdigest()
        self.assertEqual(expected, actual, "preserved fixture has changed")


class ReviewIssuanceLowerBound(unittest.TestCase):
    """Regression cover for the surviving CR-09-review probe."""

    ENTERED = 100

    def gate(self, *, issued, observed, now=110, target="contained"):
        state = lab.Incident(stage="restricted", entered=self.ENTERED)
        records = [
            lab.Record(kind, observed=observed) for kind in sorted(lab.NEEDED[target])
        ]
        approval = lab.Review(target=target, issued=issued, expires=self.ENTERED + 50)
        return lab.advance(state, target, records, approval, now=now)

    def test_review_issued_at_stage_entry_is_rejected_by_name(self):
        """The reason the gate denies must be the review rule itself.

        The lab's own ``test_preissued_review_denied`` asserts only
        ``eligible is False``, which the mutant also satisfies. Naming the
        reason is what kills it.
        """
        decision = self.gate(issued=self.ENTERED, observed=self.ENTERED + 5)
        self.assertFalse(decision.eligible)
        self.assertIn("review_required", decision.reasons)

    def test_review_issued_one_tick_after_stage_entry_is_accepted(self):
        """The bound is strict, not off-by-one in the other direction."""
        decision = self.gate(issued=self.ENTERED + 1, observed=self.ENTERED + 5)
        self.assertNotIn("review_required", decision.reasons)

    def test_isolated_boundary_reason_set_is_exact(self):
        """A witness where the review rule is the only differing reason.

        Evidence observed before stage entry already trips the prestage rule,
        so ``review_precedes_evidence`` cannot mask the review rule here. The
        original yields exactly these three reasons; the mutant drops
        ``review_required`` and yields two.
        """
        decision = self.gate(issued=self.ENTERED, observed=self.ENTERED - 1, now=self.ENTERED)
        self.assertFalse(decision.eligible)
        self.assertEqual(
            decision.reasons,
            (
                "prestage:evidence_preserved",
                "prestage:restriction_verified",
                "review_required",
            ),
        )

    def test_denial_at_the_boundary_is_over_determined(self):
        """Document the masking that let the probe survive.

        With evidence observed after stage entry and a review issued at stage
        entry, two independent rules fire. An eligibility-only assertion
        cannot tell which one did the work.
        """
        decision = self.gate(issued=self.ENTERED, observed=self.ENTERED + 5)
        self.assertFalse(decision.eligible)
        self.assertIn("review_required", decision.reasons)
        self.assertIn("review_precedes_evidence", decision.reasons)

    def test_state_is_never_advanced_on_denial(self):
        """Preserve the original probe's assertion alongside the new one."""
        decision = self.gate(issued=self.ENTERED, observed=self.ENTERED + 5)
        self.assertEqual(decision.state.stage, "restricted")
        self.assertEqual(decision.state.entered, self.ENTERED)


class NeighbouringBoundsStayCovered(unittest.TestCase):
    """The sibling probes were detected; keep them named rather than implicit."""

    ENTERED = 100

    def gate(self, **kw):
        return ReviewIssuanceLowerBound.gate(
            ReviewIssuanceLowerBound(), **kw
        )

    def test_review_issued_after_now_is_rejected(self):
        decision = self.gate(issued=self.ENTERED + 20, observed=self.ENTERED + 5, now=110)
        self.assertFalse(decision.eligible)
        self.assertIn("review_required", decision.reasons)

    def test_expired_review_is_rejected(self):
        state = lab.Incident(stage="restricted", entered=self.ENTERED)
        records = [
            lab.Record(k, observed=self.ENTERED + 5)
            for k in sorted(lab.NEEDED["contained"])
        ]
        approval = lab.Review(target="contained", issued=self.ENTERED + 1, expires=105)
        decision = lab.advance(state, "contained", records, approval, now=110)
        self.assertFalse(decision.eligible)
        self.assertIn("review_required", decision.reasons)

    def test_evidence_at_stage_entry_is_rejected(self):
        decision = self.gate(issued=self.ENTERED + 1, observed=self.ENTERED)
        self.assertFalse(decision.eligible)
        self.assertIn("prestage:evidence_preserved", decision.reasons)


if __name__ == "__main__":
    unittest.main(verbosity=2)
