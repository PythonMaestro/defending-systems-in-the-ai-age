"""Offline teaching model for composed policy checks; not an authentication,
database, cryptographic, network or production audit system.

All state, identity handles, data, and recipient identifiers are synthetic.
Only the local unittest suite is executed; the broker is modeled as a list.
"""
from dataclasses import dataclass, replace
import unittest

class Denied(Exception):
    pass

@dataclass(frozen=True)
class Principal:
    user: str
    tenant: str
    active: bool

@dataclass(frozen=True)
class Ticket:
    tenant: str
    id: str
    summary: str
    restricted: str

@dataclass(frozen=True)
class Proposal:
    tenant: str
    ticket_id: str
    operation: str
    destination: str
    fields: tuple[str, ...]

class Service:
    """Each call models a fresh policy check; no datastore concurrency."""
    def __init__(self):
        self.sessions = {
            "north-user": Principal("alice", "North", True),
            "south-user": Principal("sam", "South", True),
        }
        self.memberships = {("alice", "North"), ("sam", "South")}
        self.tickets = {
            ("North", "7"): Ticket("North", "7", "North summary", "N-private"),
            ("South", "7"): Ticket("South", "7", "South summary", "S-private"),
        }
        self.recipients = {"North": "approved-north", "South": "approved-south"}
        self.policy_available = True
        self.broker_available = True
        self.sends = []
        self.events = []

    def summarize(self, session_handle, workload, proposal):
        # Test harness supplies the workload from a stand-in for trusted context;
        # an actual system must authenticate workloads independently.
        try:
            if not self.policy_available:
                raise Denied("policy-unavailable")
            if (type(session_handle) is not str or type(workload) is not str
                or type(proposal) is not Proposal or type(proposal.ticket_id) is not str):
                raise Denied("schema")
            p = self.sessions.get(session_handle)
            if p is None or not p.active or (p.user, p.tenant) not in self.memberships:
                raise Denied("identity")
            if workload != "summary-worker":
                raise Denied("workload")
            if proposal.tenant != p.tenant or proposal.operation != "summarize":
                raise Denied("scope-operation")
            # Only this fixed operation's server-defined schema is allowed.
            if proposal.fields != ("summary",):
                raise Denied("projection")
            ticket = self.tickets.get((p.tenant, proposal.ticket_id))
            if ticket is None or ticket.tenant != p.tenant:
                raise Denied("resource-scope")
            # No caller/model-supplied classification is used. The summary is
            # safe only because the synthetic fixture defines that field so.
            projection = {"summary": ticket.summary}
            if not self.broker_available:
                raise Denied("broker-unavailable")
            dest = self.recipients.get(p.tenant)
            if dest is None or dest != proposal.destination:
                raise Denied("destination")
            # Local observable stand-in for an authorized outbound transfer.
            self.sends.append((dest, dict(projection)))
            self.events.append({"operation": "summarize", "outcome": "allowed"})
            return projection
        except Denied as error:
            self.events.append({"operation": "summarize", "outcome": "denied", "reason":str(error)})
            raise Denied() from None

class Tests(unittest.TestCase):
    def setUp(self):
        self.s = Service()
        self.p = Proposal("North", "7", "summarize", "approved-north", ("summary",))

    def request(self, p=None, handle="north-user", workload="summary-worker"):
        return self.s.summarize(handle, workload, p or self.p)

    def denied(self, p=None, reason=None, **kwargs):
        with self.assertRaises(Denied):
            self.request(p, **kwargs)
        self.assertEqual(self.s.sends, [])
        self.assertEqual(self.s.events[-1]["outcome"],"denied")
        if reason is not None:
            self.assertEqual(self.s.events[-1]["reason"],reason)

    def test_north_allowed(self):
        self.assertEqual(self.request(), {"summary":"North summary"})
        self.assertEqual(self.s.sends, [("approved-north", {"summary":"North summary"})])

    def test_south_allowed(self):
        p = replace(self.p, tenant="South", destination="approved-south")
        self.assertEqual(self.request(p, handle="south-user"), {"summary":"South summary"})

    def test_unknown_session(self):
        self.denied(handle="unknown")

    def test_revoked_session(self):
        self.s.sessions["north-user"] = replace(self.s.sessions["north-user"], active=False)
        self.denied()

    def test_revoked_membership(self):
        self.s.memberships.clear()
        self.denied()

    def test_wrong_workload(self):
        self.denied(workload="import-worker")

    def test_cross_tenant_claim(self):
        self.denied(replace(self.p, tenant="South", destination="approved-south"))

    def test_unsupported_operation(self):
        self.denied(replace(self.p, operation="export"))

    def test_forbidden_projection(self):
        self.denied(replace(self.p, fields=("summary","restricted")))

    def test_wrong_shape(self):
        self.denied(replace(self.p, fields=("summary","summary")))

    def test_missing_record(self):
        self.denied(replace(self.p, ticket_id="missing"))

    def test_wrong_stored_owner(self):
        self.s.tickets[("North", "7")] = self.s.tickets[("South", "7")]
        self.denied()

    def test_destination_mismatch(self):
        self.denied(replace(self.p, destination="approved-south"))

    def test_destination_revoked(self):
        self.s.recipients.pop("North")
        self.denied()

    def test_unavailable_policy(self):
        self.s.policy_available = False
        self.denied()

    def test_unavailable_broker(self):
        self.s.broker_available = False
        self.denied()

    def test_no_restricted_field_in_output(self):
        result = self.request()
        self.assertEqual(set(result), {"summary"})
        self.assertNotIn("N-private", repr(self.s.sends))
        self.assertNotIn("N-private", repr(self.s.events))

    def test_denied_event_has_no_raw_proposal(self):
        self.denied(replace(self.p, destination="synthetic-unapproved"))
        self.assertNotIn("synthetic-unapproved", repr(self.s.events))

    def test_count_effects(self):
        self.request()
        self.assertEqual(len(self.s.sends), 1)
        self.assertEqual(len(self.s.events), 1)
        self.assertEqual(self.s.events[-1]["outcome"], "allowed")

    def test_revocation_after_success(self):
        self.request()
        self.s.memberships.remove(("alice", "North"))
        with self.assertRaises(Denied):
            self.request()
        self.assertEqual(len(self.s.sends), 1)
        self.assertEqual(self.s.events[-1]["outcome"], "denied")

    def test_combined_unavailable_policy_and_broker(self):
        self.s.policy_available = False
        self.s.broker_available = False
        self.denied(reason="policy-unavailable")
        self.s.policy_available = True
        self.denied(reason="broker-unavailable")
        self.s.broker_available = True
        self.assertEqual(self.request(), {"summary":"North summary"})
        self.assertEqual(len(self.s.sends), 1)

    def test_combined_membership_and_destination_revocation(self):
        self.s.memberships.clear()
        self.s.recipients.pop("North")
        self.denied(reason="identity")
        self.s.memberships.add(("alice","North"))
        self.denied(reason="destination")

    def test_combined_projection_and_stored_owner_failure(self):
        original = self.s.tickets[("North","7")]
        self.s.tickets[("North","7")] = self.s.tickets[("South","7")]
        self.denied(replace(self.p, fields=("summary","restricted")), reason="projection")
        self.denied(reason="resource-scope")
        self.s.tickets[("North","7")] = original
        self.assertEqual(self.request(), {"summary":"North summary"})

    def test_combined_workload_and_destination_restriction(self):
        self.s.recipients.pop("North")
        self.denied(workload="import-worker",reason="workload")
        self.denied(reason="destination")
        self.s.recipients["North"] = "approved-north"
        self.assertEqual(self.request(), {"summary":"North summary"})

    def test_malformed_ticket_id_audited(self):
        self.denied(replace(self.p,ticket_id=[]),reason="schema")

if __name__ == "__main__":
    unittest.main(verbosity=2)
