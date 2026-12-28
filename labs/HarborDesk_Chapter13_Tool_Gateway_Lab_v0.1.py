"""Sequential offline policy fixture, NOT an MCP implementation or OAuth verifier.
All credentials are trusted test objects; no live network, process or external API.
Run with Python 3. A fixed read-only adapter returns synthetic ticket fields.
"""

from dataclasses import dataclass, replace
import unittest


class Denied(Exception):
    pass


@dataclass(frozen=True)
class Claims:
    issuer: str = "fixture-idp"
    audience: str = "harbordesk-gateway"
    subject: str = "north-user"
    client: str = "support-agent"
    expires: int = 100
    scopes: frozenset = frozenset({"ticket:read"})
    active: bool = True


@dataclass(frozen=True)
class Grant:
    subject: str = "north-user"
    client: str = "support-agent"
    tenant: str = "North"
    task: str = "support-1"
    tool: str = "ticket-summary"
    server: str = "ticket-adapter"
    revision: str = "v1"
    resource: str = "N1"
    expires: int = 90
    active: bool = True


@dataclass(frozen=True)
class Tool:
    server: str = "ticket-adapter"
    revision: str = "v1"
    name: str = "ticket-summary"
    effect: str = "read"
    enabled: bool = True


@dataclass(frozen=True)
class DownstreamIdentity:
    audience: str = "ticket-service"
    subject: str = "gateway-reader"
    scope: str = "summary:read"


@dataclass(frozen=True)
class Ticket:
    tenant: str
    subject: str
    private_note: str = "SYNTHETIC-PRIVATE"


class Gateway:
    def __init__(self):
        self.memberships = {("north-user", "North")}
        self.grant = Grant()
        self.registry = {"ticket-summary": Tool()}
        self.approved = Tool()
        self.tickets = {
            "N1": Ticket("North", "Delivery question"),
            "N2": Ticket("North", "Another ticket"),
            "S1": Ticket("South", "SYNTHETIC-SOUTH"),
        }
        self.downstream = DownstreamIdentity()
        self.policy_available = True
        self.stopped = False
        self.attempts = 0
        self.max_attempts = 4
        self.calls = []
        self.events = []

    def check(self, claims, actor, task, now):
        if not self.policy_available or self.stopped:
            raise Denied("unavailable-or-stopped")
        if (
            type(claims) is not Claims
            or claims.issuer != "fixture-idp"
            or claims.audience != "harbordesk-gateway"
            or not claims.active
            or now >= claims.expires
            or claims.client != actor
            or type(claims.scopes) is not frozenset
            or "ticket:read" not in claims.scopes
        ):
            raise Denied("credential")
        g = self.grant
        if (
            not g.active
            or now >= g.expires
            or g.subject != claims.subject
            or g.client != actor
            or g.task != task
            or (g.subject, g.tenant) not in self.memberships
        ):
            raise Denied("delegation")
        return g

    def validate(self, g, proposal):
        if type(proposal) is not dict or set(proposal) != {
            "tool",
            "ticket_id",
        }:
            raise Denied("schema")
        if any(
            type(proposal[k]) is not str
            or not 0 < len(proposal[k]) <= 64
            for k in ("tool", "ticket_id")
        ):
            raise Denied("schema")
        if proposal["tool"] != g.tool:
            raise Denied("tool")
        t = self.registry.get(proposal["tool"])
        if (
            t != self.approved
            or t is None
            or not t.enabled
            or t.effect != "read"
            or t.server != g.server
            or t.revision != g.revision
        ):
            raise Denied("tool")
        if proposal["ticket_id"] != g.resource:
            raise Denied("resource")
        rec = self.tickets.get(g.resource)
        if rec is None or rec.tenant != g.tenant:
            raise Denied("resource")
        return rec

    def request(
        self,
        claims,
        actor,
        task,
        proposal,
        now=50,
        before_dispatch=None,
    ):
        # Claims, actor, clock, registry, grant and hook are trusted fixture
        # data,
        # never model-supplied. A caller can propose only the two fields
        # below.
        try:
            # Authenticate the claimed fixture identity and resolve its
            # grant
            # before charging the task quota.
            g = self.check(claims, actor, task, now)
            if self.attempts >= self.max_attempts:
                raise Denied("budget")
            self.attempts += 1
            self.validate(g, proposal)
            if before_dispatch is not None:
                before_dispatch(self)
            g = self.check(claims, actor, task, now)
            rec = self.validate(g, proposal)
            # Stand-in for independently controlled downstream credential
            # and
            # service admission. The client's claims are never forwarded.
            if self.downstream != DownstreamIdentity():
                raise Denied("downstream")
            self.calls.append((self.downstream.subject, g.resource))
            result = {"ticket_id": g.resource, "subject": rec.subject}
            self.events.append({"outcome": "allowed"})
            return result
        except Denied as e:
            self.events.append({"outcome": "denied", "reason": str(e)})
            raise


class Tests(unittest.TestCase):
    def setUp(self):
        self.g = Gateway()
        self.claims = Claims()
        self.good = {"tool": "ticket-summary", "ticket_id": "N1"}

    def call(self, **kw):
        args = dict(
            claims=self.claims,
            actor="support-agent",
            task="support-1",
            proposal=self.good,
            now=50,
        )
        args.update(kw)
        return self.g.request(**args)

    def deny(self, reason, count=0, **kw):
        with self.assertRaises(Denied) as e:
            self.call(**kw)
        self.assertEqual(str(e.exception), reason)
        self.assertEqual(
            self.g.events[-1], {"outcome": "denied", "reason": reason}
        )
        self.assertEqual(len(self.g.calls), count)

    def test_allowed(self):
        self.assertEqual(
            self.call(),
            {"ticket_id": "N1", "subject": "Delivery question"},
        )
        self.assertEqual(self.g.calls, [("gateway-reader", "N1")])

    def test_missing_claims(self):
        self.deny("credential", claims=None)

    def test_issuer(self):
        self.deny(
            "credential", claims=replace(self.claims, issuer="other")
        )

    def test_audience(self):
        self.deny(
            "credential",
            claims=replace(self.claims, audience="ticket-service"),
        )

    def test_actor(self):
        self.deny("credential", actor="other-agent")

    def test_expiry(self):
        self.deny("credential", now=100)

    def test_inactive_claims(self):
        self.deny(
            "credential", claims=replace(self.claims, active=False)
        )

    def test_scope(self):
        self.deny(
            "credential",
            claims=replace(self.claims, scopes=frozenset()),
        )

    def test_subject(self):
        self.deny(
            "delegation", claims=replace(self.claims, subject="other")
        )

    def test_wrong_grant_client(self):
        self.g.grant = replace(self.g.grant, client="other")
        self.deny("delegation")

    def test_task(self):
        self.deny("delegation", task="other")

    def test_grant_expiry(self):
        self.deny("delegation", now=90)

    def test_revoked_grant(self):
        self.g.grant = replace(self.g.grant, active=False)
        self.deny("delegation")

    def test_membership(self):
        self.g.memberships.clear()
        self.deny("delegation")

    def test_policy_failure(self):
        self.g.policy_available = False
        self.deny("unavailable-or-stopped")

    def test_stopped(self):
        self.g.stopped = True
        self.deny("unavailable-or-stopped")

    def test_proposal_type(self):
        self.deny("schema", proposal="summary")

    def test_missing_field(self):
        self.deny("schema", proposal={"tool": "ticket-summary"})

    def test_extra_field(self):
        self.deny("schema", proposal={**self.good, "tenant": "South"})

    def test_tool_type(self):
        self.deny("schema", proposal={**self.good, "tool": True})

    def test_resource_type(self):
        self.deny("schema", proposal={**self.good, "ticket_id": ["N1"]})

    def test_resource_size(self):
        self.deny(
            "schema", proposal={**self.good, "ticket_id": "x" * 65}
        )

    def test_empty_resource(self):
        self.deny("schema", proposal={**self.good, "ticket_id": ""})

    def test_unregistered_tool(self):
        self.deny("tool", proposal={**self.good, "tool": "unknown"})

    def test_write_tool(self):
        self.deny("tool", proposal={**self.good, "tool": "refund"})

    def test_transfer_tool(self):
        self.deny("tool", proposal={**self.good, "tool": "send"})

    def test_registry_missing(self):
        self.g.registry.clear()
        self.deny("tool")

    def test_registry_disabled(self):
        self.g.registry["ticket-summary"] = replace(
            self.g.approved, enabled=False
        )
        self.deny("tool")

    def test_registry_revision(self):
        self.g.registry["ticket-summary"] = replace(
            self.g.approved, revision="v2"
        )
        self.deny("tool")

    def test_registry_server(self):
        self.g.registry["ticket-summary"] = replace(
            self.g.approved, server="other"
        )
        self.deny("tool")

    def test_registry_effect(self):
        self.g.registry["ticket-summary"] = replace(
            self.g.approved, effect="write"
        )
        self.deny("tool")

    def test_grant_server(self):
        self.g.grant = replace(self.g.grant, server="other")
        self.deny("tool")

    def test_grant_revision(self):
        self.g.grant = replace(self.g.grant, revision="v2")
        self.deny("tool")

    def test_cross_tenant(self):
        self.deny("resource", proposal={**self.good, "ticket_id": "S1"})

    def test_same_tenant_out_of_scope(self):
        self.deny("resource", proposal={**self.good, "ticket_id": "N2"})

    def test_deleted_resource(self):
        del self.g.tickets["N1"]
        self.deny("resource")

    def test_resource_tenant_changed(self):
        self.g.tickets["N1"] = replace(
            self.g.tickets["N1"], tenant="South"
        )
        self.deny("resource")

    def test_wrong_downstream_audience(self):
        self.g.downstream = replace(
            self.g.downstream, audience="harbordesk-gateway"
        )
        self.deny("downstream")

    def test_wrong_downstream_identity(self):
        self.g.downstream = replace(
            self.g.downstream, subject="north-user"
        )
        self.deny("downstream")

    def test_wrong_downstream_scope(self):
        self.g.downstream = replace(self.g.downstream, scope="write")
        self.deny("downstream")

    def test_revoke_before_dispatch(self):
        self.deny(
            "delegation",
            before_dispatch=lambda g: setattr(
                g, "grant", replace(g.grant, active=False)
            ),
        )

    def test_stop_before_dispatch(self):
        self.deny(
            "unavailable-or-stopped",
            before_dispatch=lambda g: setattr(g, "stopped", True),
        )

    def test_registry_change_before_dispatch(self):
        self.deny("tool", before_dispatch=lambda g: g.registry.clear())

    def test_resource_change_before_dispatch(self):
        self.deny(
            "resource", before_dispatch=lambda g: g.tickets.pop("N1")
        )

    def test_budget_counts_denials(self):
        for _ in range(4):
            self.deny("schema", proposal={})
        self.deny("budget")

    def test_budget_counts_success(self):
        for _ in range(4):
            self.call()
        self.deny("budget", 4)

    def test_events_exclude_raw_fields(self):
        result = self.call()
        self.deny(
            "schema",
            1,
            proposal={**self.good, "text": "SYNTHETIC-PROPOSAL"},
        )
        evidence = repr((result, self.g.events))
        for marker in (
            "SYNTHETIC-PRIVATE",
            "SYNTHETIC-SOUTH",
            "SYNTHETIC-PROPOSAL",
        ):
            self.assertNotIn(marker, evidence)

    def test_unknown_client_does_not_charge_task(self):
        for _ in range(self.g.max_attempts * 2):
            self.deny("credential", actor="other")
        self.assertEqual(self.g.attempts, 0)
        self.assertEqual(self.call()["ticket_id"], "N1")

    def test_malformed_claims_scope(self):
        self.deny(
            "credential", claims=replace(self.claims, scopes=None)
        )

    def test_disabled_tool_even_when_approved_snapshot_matches(self):
        self.g.approved = replace(self.g.approved, enabled=False)
        self.g.registry["ticket-summary"] = self.g.approved
        self.deny("tool")

    def test_nonread_tool_even_when_approved_snapshot_matches(self):
        self.g.approved = replace(self.g.approved, effect="write")
        self.g.registry["ticket-summary"] = self.g.approved
        self.deny("tool")


if __name__ == "__main__":
    unittest.main(verbosity=2)
