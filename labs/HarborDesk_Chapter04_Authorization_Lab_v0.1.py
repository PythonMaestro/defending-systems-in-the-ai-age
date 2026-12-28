"""Chapter 4: in-memory, synthetic authorization demonstration.

Not an identity provider, HTTP service, production session store, or database
isolation test. Fixture session handles and timestamps are not credentials.
Run with: python HarborDesk_Chapter04_Authorization_Lab_v0.1.py
"""
from dataclasses import dataclass
from threading import RLock
import unittest

@dataclass(frozen=True)
class Session:
    user: str
    expires_at: int

@dataclass(frozen=True)
class Ticket:
    tenant: str
    text: str

class AccessDenied(Exception):
    """Uniform public-facing denial in this model."""

class AuthorityUnavailable(Exception):
    """Internal dependency failure; no protected data is returned."""

class TicketService:
    ROLE_ACTIONS = {
        "reader": frozenset({"ticket:read"}),
        "support": frozenset({"ticket:read"}),
    }

    def __init__(self):
        self._lock = RLock()
        self._sessions = {
            "fixture-north": Session("alice", 100),
            "fixture-both": Session("sam", 100),
            "fixture-viewer": Session("viewer", 100),
        }
        self._memberships = {
            ("alice", "north"): "support",
            ("sam", "north"): "support",
            ("sam", "south"): "reader",
            ("viewer", "north"): "billing",
        }
        self._tickets = {
            "n-1": Ticket("north", "North synthetic ticket"),
            "s-1": Ticket("south", "South synthetic ticket"),
        }
        self._available = True

    def revoke_membership(self, user: str, tenant: str) -> None:
        # Administrative fixture operation; never expose as an unprotected API.
        with self._lock:
            self._memberships.pop((user, tenant), None)

    def revoke_session(self, handle: str) -> None:
        with self._lock:
            self._sessions.pop(handle, None)

    def set_authority_available(self, available: bool) -> None:
        with self._lock:
            self._available = available

    def read_ticket(self, session_handle: str, selected_tenant: str,
                    ticket_id: str, now: int) -> str:
        # In a real service, identity verification and time come from
        # trusted
        # server-side mechanisms, not caller-supplied claims or timestamps.
        # The lock models a single-process consistent check and read.
        with self._lock:
            if not self._available:
                raise AuthorityUnavailable()
            session = self._sessions.get(session_handle)
            if session is None or now >= session.expires_at:
                raise AccessDenied()
            role = self._memberships.get((session.user, selected_tenant))
            if "ticket:read" not in self.ROLE_ACTIONS.get(
                role, frozenset()
            ):
                raise AccessDenied()
            ticket = self._tickets.get(ticket_id)
            if ticket is None or ticket.tenant != selected_tenant:
                raise AccessDenied()
            return ticket.text

class AuthorizationTests(unittest.TestCase):
    def setUp(self):
        self.service = TicketService()

    def read(self, session="fixture-north", tenant="north",
             ticket="n-1", now=10):
        return self.service.read_ticket(session, tenant, ticket, now)

    def test_AUTH_001_authorized_north_read(self):
        self.assertEqual(self.read(), "North synthetic ticket")

    def test_AUTH_001_cross_tenant_ticket_denied(self):
        with self.assertRaises(AccessDenied):
            self.read(ticket="s-1")

    def test_AUTH_001_unentitled_tenant_denied(self):
        with self.assertRaises(AccessDenied):
            self.read(tenant="south", ticket="s-1")

    def test_AUTH_001_multi_membership_selects_south(self):
        self.assertEqual(self.read("fixture-both", "south", "s-1"),
                         "South synthetic ticket")

    def test_AUTH_001_multi_membership_still_scoped_to_selection(self):
        with self.assertRaises(AccessDenied):
            self.read("fixture-both", "south", "n-1")

    def test_AUTH_001_no_read_role_denied(self):
        with self.assertRaises(AccessDenied):
            self.read("fixture-viewer")

    def test_AUTH_001_missing_ticket_denied(self):
        with self.assertRaises(AccessDenied):
            self.read(ticket="missing")

    def test_AUTH_002_revoked_membership_denied(self):
        self.assertEqual(self.read(), "North synthetic ticket")
        self.service.revoke_membership("alice", "north")
        with self.assertRaises(AccessDenied):
            self.read()

    def test_AUTH_002_other_membership_survives_revocation(self):
        self.service.revoke_membership("sam", "north")
        with self.assertRaises(AccessDenied):
            self.read("fixture-both", "north", "n-1")
        self.assertEqual(self.read("fixture-both", "south", "s-1"),
                         "South synthetic ticket")

    def test_SESSION_001_expiry_boundary(self):
        self.assertEqual(self.read(now=99), "North synthetic ticket")
        with self.assertRaises(AccessDenied):
            self.read(now=100)

    def test_SESSION_001_unknown_handle_denied(self):
        with self.assertRaises(AccessDenied):
            self.read("unknown-fixture")

    def test_SESSION_001_revoked_handle_denied(self):
        self.service.revoke_session("fixture-north")
        with self.assertRaises(AccessDenied):
            self.read()

    def test_AUTH_003_unavailable_authority_denied(self):
        self.service.set_authority_available(False)
        with self.assertRaises(AuthorityUnavailable):
            self.read()

if __name__ == "__main__":
    unittest.main(verbosity=2)
