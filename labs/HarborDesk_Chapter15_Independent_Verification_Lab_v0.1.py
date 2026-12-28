"""Offline business verification policy fixture. All people, cases and aliases
are invented. No real identity verification, email, media, payment, recovery
or external communication occurs. A successful result is a REVIEW status only.
Run with Python 3 (standard library).
"""

from dataclasses import dataclass, asdict, replace
import hashlib
import json
import unittest


class Denied(Exception):
    pass


@dataclass(frozen=True)
class Case:
    id: str = "case-1"
    tenant: str = "North"
    supplier: str = "supplier-N"
    requested_alias: str = "fixture-destination-B"
    requester: str = "requester-1"
    intake_channel: str = "incoming-message"
    directory_version: int = 1
    expires: int = 100


@dataclass(frozen=True)
class Contact:
    tenant: str = "North"
    supplier: str = "supplier-N"
    version: int = 1
    channel: str = "registered-contact-N"
    last_changed: int = 10
    active: bool = True


def binding(case):
    return hashlib.sha256(
        json.dumps(
            asdict(case), sort_keys=True, separators=(",", ":")
        ).encode()
    ).hexdigest()


@dataclass(frozen=True)
class Verification:
    id: str
    digest: str
    verifier: str = "verifier-1"
    contact_channel: str = "registered-contact-N"
    directory_version: int = 1
    method: str = "independent-fixture-check"
    time: int = 45
    expires: int = 70
    active: bool = True


@dataclass(frozen=True)
class Approval:
    id: str
    digest: str
    verification_id: str
    approver: str = "approver-1"
    time: int = 46
    expires: int = 80
    active: bool = True


class Gateway:
    def __init__(self):
        self.case = Case()
        self.contact = Contact()
        d = binding(self.case)
        self.verifications = {"v1": Verification("v1", d)}
        self.approvals = {"a1": Approval("a1", d, "v1")}
        self.roles = {
            ("requester-1", "North", "requester"),
            ("verifier-1", "North", "verifier"),
            ("approver-1", "North", "approver"),
        }
        self.policy_available = True
        self.stopped = False
        self.attempts = 0
        self.max_attempts = 4
        self.minimum_contact_age = (
            20  # synthetic clock ticks, not real policy
        )
        self.status = "pending"
        self.used_verifications = set()
        self.used_approvals = set()
        self.events = []

    def evaluate(
        self, actor, case_id, verification_id, approval_id, now=50
    ):
        # Actor, clock, contact, roles, verification and approval are
        # trusted
        # harness state. No supplied media, sender name or AI score
        # authorizes.
        try:
            # Identity is supplied by trusted harness, not user input.
            if type(actor) is not str:
                raise Denied("schema")
            if actor != self.case.requester:
                raise Denied("case")
            if self.attempts >= self.max_attempts:
                raise Denied("budget")
            self.attempts += 1
            if not self.policy_available or self.stopped:
                raise Denied("unavailable-or-stopped")
            if any(
                type(x) is not str or not 1 <= len(x) <= 64
                for x in (actor, case_id, verification_id, approval_id)
            ):
                raise Denied("schema")
            c = self.case
            if (
                case_id != c.id
                or now >= c.expires
                or (actor, c.tenant, "requester") not in self.roles
            ):
                raise Denied("case")
            if self.status != "pending":
                raise Denied("closed")
            contact = self.contact
            if (
                not contact.active
                or contact.tenant != c.tenant
                or contact.supplier != c.supplier
                or contact.version != c.directory_version
                or contact.channel == c.intake_channel
                or now - contact.last_changed < self.minimum_contact_age
            ):
                raise Denied("directory")
            d = binding(c)
            v = self.verifications.get(verification_id)
            if (
                v is None
                or v.id != verification_id
                or not v.active
                or v.id in self.used_verifications
                or v.digest != d
                or v.verifier == actor
                or (v.verifier, c.tenant, "verifier") not in self.roles
                or v.method != "independent-fixture-check"
                or v.contact_channel != contact.channel
                or v.directory_version != contact.version
                or not contact.last_changed + self.minimum_contact_age
                <= v.time
                <= now
                < v.expires
            ):
                raise Denied("verification")
            a = self.approvals.get(approval_id)
            if (
                a is None
                or a.id != approval_id
                or not a.active
                or a.id in self.used_approvals
                or a.digest != d
                or a.verification_id != v.id
                or a.approver in (actor, v.verifier)
                or (a.approver, c.tenant, "approver") not in self.roles
                or not v.time <= a.time <= now < a.expires
            ):
                raise Denied("approval")
            self.used_verifications.add(v.id)
            self.used_approvals.add(a.id)
            self.status = "review-eligible"
            self.events.append(
                {"outcome": "allowed", "status": self.status}
            )
            return self.status
        except Denied as e:
            self.events.append({"outcome": "denied", "reason": str(e)})
            raise


class Tests(unittest.TestCase):
    def setUp(self):
        self.g = Gateway()

    def call(self, **kw):
        args = dict(
            actor="requester-1",
            case_id="case-1",
            verification_id="v1",
            approval_id="a1",
            now=50,
        )
        args.update(kw)
        return self.g.evaluate(**args)

    def deny(self, reason, **kw):
        prior = (
            self.g.status,
            set(self.g.used_verifications),
            set(self.g.used_approvals),
        )
        with self.assertRaises(Denied) as e:
            self.call(**kw)
        self.assertEqual(str(e.exception), reason)
        self.assertEqual(
            prior,
            (
                self.g.status,
                self.g.used_verifications,
                self.g.used_approvals,
            ),
        )
        self.assertEqual(
            self.g.events[-1], {"outcome": "denied", "reason": reason}
        )

    def v(self, **kw):
        self.g.verifications["v1"] = replace(
            self.g.verifications["v1"], **kw
        )

    def a(self, **kw):
        self.g.approvals["a1"] = replace(self.g.approvals["a1"], **kw)

    def test_positive(self):
        self.assertEqual(self.call(), "review-eligible")
        self.assertEqual(self.g.used_verifications, {"v1"})
        self.assertEqual(self.g.used_approvals, {"a1"})

    def test_wrong_actor(self):
        self.deny("case", actor="other")

    def test_unknown_case(self):
        self.deny("case", case_id="other")

    def test_case_expiry(self):
        self.deny("case", now=100)

    def test_requester_revoked(self):
        self.g.roles.remove(("requester-1", "North", "requester"))
        self.deny("case")

    def test_schema(self):
        self.deny("schema", approval_id=[])

    def test_policy_unavailable(self):
        self.g.policy_available = False
        self.deny("unavailable-or-stopped")

    def test_stopped(self):
        self.g.stopped = True
        self.deny("unavailable-or-stopped")

    def test_contact_inactive(self):
        self.g.contact = replace(self.g.contact, active=False)
        self.deny("directory")

    def test_contact_wrong_tenant(self):
        self.g.contact = replace(self.g.contact, tenant="South")
        self.deny("directory")

    def test_contact_wrong_supplier(self):
        self.g.contact = replace(self.g.contact, supplier="other")
        self.deny("directory")

    def test_contact_revision_changed(self):
        self.g.contact = replace(self.g.contact, version=2)
        self.deny("directory")

    def test_contact_same_as_intake(self):
        self.g.contact = replace(
            self.g.contact, channel="incoming-message"
        )
        self.deny("directory")

    def test_recent_contact_change(self):
        self.g.contact = replace(self.g.contact, last_changed=40)
        self.deny("directory")

    def test_missing_verification(self):
        self.deny("verification", verification_id="missing")

    def test_verification_revoked(self):
        self.v(active=False)
        self.deny("verification")

    def test_verification_expired(self):
        self.deny("verification", now=70)

    def test_verification_future(self):
        self.v(time=51)
        self.deny("verification")

    def test_verification_before_contact_version(self):
        self.v(time=9)
        self.deny("verification")

    def test_verification_during_contact_hold(self):
        self.v(time=25)
        self.deny("verification")

    def test_unsupported_method(self):
        self.v(method="media-confidence")
        self.deny("verification")

    def test_unregistered_channel(self):
        self.v(contact_channel="unregistered-channel")
        self.deny("verification")

    def test_verification_wrong_version(self):
        self.v(directory_version=2)
        self.deny("verification")

    def test_verifier_is_requester(self):
        self.g.roles.add(("requester-1", "North", "verifier"))
        self.v(verifier="requester-1")
        self.deny("verification")

    def test_verifier_role_revoked(self):
        self.g.roles.remove(("verifier-1", "North", "verifier"))
        self.deny("verification")

    def test_changed_destination(self):
        self.g.case = replace(
            self.g.case, requested_alias="fixture-destination-C"
        )
        self.deny("verification")

    def test_changed_approval_binding(self):
        self.a(digest="wrong")
        self.deny("approval")

    def test_missing_approval(self):
        self.deny("approval", approval_id="missing")

    def test_revoked_approval(self):
        self.a(active=False)
        self.deny("approval")

    def test_expired_approval(self):
        self.v(expires=99)
        self.deny("approval", now=80)

    def test_approval_before_verification(self):
        self.a(time=44)
        self.deny("approval")

    def test_future_approval(self):
        self.a(time=51)
        self.deny("approval")

    def test_wrong_verification_binding(self):
        self.a(verification_id="other")
        self.deny("approval")

    def test_approver_is_requester(self):
        self.g.roles.add(("requester-1", "North", "approver"))
        self.a(approver="requester-1")
        self.deny("approval")

    def test_approver_is_verifier(self):
        self.g.roles.add(("verifier-1", "North", "approver"))
        self.a(approver="verifier-1")
        self.deny("approval")

    def test_approver_role_revoked(self):
        self.g.roles.remove(("approver-1", "North", "approver"))
        self.deny("approval")

    def test_approval_consumed(self):
        self.g.used_approvals.add("a1")
        self.deny("approval")

    def test_verification_consumed(self):
        self.g.used_verifications.add("v1")
        self.deny("verification")

    def test_repeated_release(self):
        self.call()
        self.deny("closed")

    def test_attempt_budget(self):
        for _ in range(4):
            self.deny("case", case_id="other")
        self.deny("budget")

    def test_event_minimization(self):
        self.call()
        event_text = repr(self.g.events)
        for x in (
            "fixture-destination-B",
            "registered-contact-N",
            "supplier-N",
        ):
            self.assertNotIn(x, event_text)

    def test_unknown_requester_does_not_charge_case(self):
        for _ in range(self.g.max_attempts * 2):
            self.deny("case", actor="other")
        self.assertEqual(self.g.attempts, 0)
        self.assertEqual(self.call(), "review-eligible")

    def test_other_authorized_requester_cannot_act_for_case(self):
        self.g.roles.add(("other-requester", "North", "requester"))
        self.deny("case", actor="other-requester")


if __name__ == "__main__":
    unittest.main(verbosity=2)
