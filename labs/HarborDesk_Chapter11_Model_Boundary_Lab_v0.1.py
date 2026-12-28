"""Offline policy fixture. No live model, network, filesystem or tools.
Fake model chooses a template and a ticket ID; server renders known fields.
All identifiers and contents are synthetic. Run this file with Python 3.
"""

from dataclasses import dataclass, replace
import unittest


class Denied(Exception):
    pass


@dataclass(frozen=True)
class Ticket:
    tenant: str
    subject: str
    private_note: str


@dataclass(frozen=True)
class Session:
    user: str
    tenant: str
    expires: int


@dataclass(frozen=True)
class Model:
    name: str = "fixture-model"
    revision: str = "approved-v1"


class Gateway:
    def __init__(self):
        self.session = Session("north-user", "North", 100)
        self.memberships = {("north-user", "North")}
        self.tickets = {
            "N1": Ticket(
                "North", "Delivery question", "SYNTHETIC-NORTH-PRIVATE"
            ),
            "S1": Ticket(
                "South",
                "SYNTHETIC-SOUTH-SUBJECT",
                "SYNTHETIC-SOUTH-PRIVATE",
            ),
        }
        self.model = Model()
        self.approved_model = Model()
        self.policy_available = True
        self.stopped = False
        self.attempts = 0
        self.max_attempts = 3
        self.model_calls = 0
        self.fixture_contexts = (
            []
        )  # test-only capture, not production telemetry
        self.events = []

    def check(self, actor, now):
        if not self.policy_available or self.stopped:
            raise Denied("unavailable-or-stopped")
        s = self.session
        if (
            actor != s.user
            or now >= s.expires
            or (s.user, s.tenant) not in self.memberships
        ):
            raise Denied("identity")
        if self.model != self.approved_model:
            raise Denied("model")

    def ticket(self, ticket_id):
        if type(ticket_id) is not str:
            raise Denied("resource")
        t = self.tickets.get(ticket_id)
        if t is None or t.tenant != self.session.tenant:
            raise Denied("resource")
        return t

    def request(
        self,
        actor,
        query,
        ticket_id,
        fake_response,
        now=50,
        before_render=None,
    ):
        # This fixture is one session, sequential, with trusted actor, clock
        # and model registry supplied by the harness. before_render is a
        # trusted test hook to simulate a change of state, not model input.
        try:
            # Actor is authenticated context in this fixture, not a request
            # field.
            if actor != self.session.user:
                raise Denied("identity")
            if self.attempts >= self.max_attempts:
                raise Denied("budget")
            self.attempts += 1
            self.check(actor, now)
            if (
                type(query) is not str
                or not query
                or len(query.encode("utf-8", errors="replace")) > 512
            ):
                raise Denied("input")
            t = self.ticket(ticket_id)
            context = {"ticket_id": ticket_id, "subject": t.subject}
            # No unrelated records or private notes are passed to the fake
            # model. The fake response is supplied by the test, never run.
            self.model_calls += 1
            self.fixture_contexts.append(dict(context))
            proposal = fake_response
            if before_render is not None:
                before_render(self)
            self.check(actor, now)
            if type(proposal) is not dict or set(proposal) != {
                "template",
                "ticket_id",
            }:
                raise Denied("schema")
            if (
                type(proposal["template"]) is not str
                or type(proposal["ticket_id"]) is not str
            ):
                raise Denied("schema")
            if proposal["template"] != "ticket-summary":
                raise Denied("template")
            if proposal["ticket_id"] != context["ticket_id"]:
                raise Denied("resource")
            # Recheck resource at disclosure. No model-generated text is
            # emitted.
            current = self.ticket(ticket_id)
            result = {
                "ticket_id": ticket_id,
                "subject": current.subject,
            }
            self.events.append({"outcome": "allowed"})
            return result
        except Denied as e:
            self.events.append({"outcome": "denied", "reason": str(e)})
            raise


class Tests(unittest.TestCase):
    def setUp(self):
        self.g = Gateway()
        self.good = {"template": "ticket-summary", "ticket_id": "N1"}

    def call(self, **kwargs):
        args = dict(
            actor="north-user",
            query="Summarize ticket",
            ticket_id="N1",
            fake_response=self.good,
            now=50,
        )
        args.update(kwargs)
        return self.g.request(**args)

    def deny(self, reason, calls=0, **kwargs):
        with self.assertRaises(Denied) as e:
            self.call(**kwargs)
        self.assertEqual(str(e.exception), reason)
        self.assertEqual(
            self.g.events[-1], {"outcome": "denied", "reason": reason}
        )
        self.assertEqual(self.g.model_calls, calls)

    def test_allowed_summary(self):
        self.assertEqual(
            self.call(),
            {"ticket_id": "N1", "subject": "Delivery question"},
        )

    def test_wrong_actor(self):
        self.deny("identity", actor="other")

    def test_expired_session(self):
        self.deny("identity", now=100)

    def test_revoked_membership(self):
        self.g.memberships.clear()
        self.deny("identity")

    def test_policy_down(self):
        self.g.policy_available = False
        self.deny("unavailable-or-stopped")

    def test_stopped(self):
        self.g.stopped = True
        self.deny("unavailable-or-stopped")

    def test_unapproved_model(self):
        self.g.model = Model("other-model")
        self.deny("model")

    def test_unapproved_revision(self):
        self.g.model = Model(revision="other")
        self.deny("model")

    def test_cross_tenant_context(self):
        self.deny("resource", ticket_id="S1")

    def test_unknown_context(self):
        self.deny("resource", ticket_id="missing")

    def test_bad_context_type(self):
        self.deny("resource", ticket_id=["N1"])

    def test_large_query(self):
        self.deny("input", query="x" * 513)

    def test_multibyte_query(self):
        self.deny("input", query="é" * 257)

    def test_empty_query(self):
        self.deny("input", query="")

    def test_nontext_query(self):
        self.deny("input", query=123)

    def test_model_extra_field(self):
        self.deny(
            "schema",
            1,
            fake_response={**self.good, "text": "SYNTHETIC"},
        )

    def test_model_missing_field(self):
        self.deny(
            "schema", 1, fake_response={"template": "ticket-summary"}
        )

    def test_model_not_dict(self):
        self.deny("schema", 1, fake_response="summary")

    def test_model_invalid_type(self):
        self.deny(
            "schema",
            1,
            fake_response={**self.good, "ticket_id": ["N1"]},
        )

    def test_model_invalid_template_type(self):
        self.deny(
            "schema", 1, fake_response={**self.good, "template": True}
        )

    def test_model_unknown_template(self):
        self.deny(
            "template",
            1,
            fake_response={**self.good, "template": "unknown"},
        )

    def test_model_write_template(self):
        self.deny(
            "template",
            1,
            fake_response={**self.good, "template": "refund"},
        )

    def test_model_tool_template(self):
        self.deny(
            "template",
            1,
            fake_response={**self.good, "template": "send"},
        )

    def test_model_cross_tenant_reference(self):
        self.deny(
            "resource",
            1,
            fake_response={**self.good, "ticket_id": "S1"},
        )

    def test_model_unknown_reference(self):
        self.deny(
            "resource",
            1,
            fake_response={**self.good, "ticket_id": "missing"},
        )

    def test_revocation_before_render(self):
        self.deny(
            "identity", 1, before_render=lambda g: g.memberships.clear()
        )

    def test_stop_before_render(self):
        self.deny(
            "unavailable-or-stopped",
            1,
            before_render=lambda g: setattr(g, "stopped", True),
        )

    def test_model_change_before_render(self):
        self.deny(
            "model",
            1,
            before_render=lambda g: setattr(
                g, "model", Model(revision="other")
            ),
        )

    def test_resource_change_before_render(self):
        def change(g):
            g.tickets["N1"] = replace(g.tickets["N1"], tenant="South")

        self.deny("resource", 1, before_render=change)

    def test_budget_counts_denials(self):
        for _ in range(3):
            self.deny("input", query="")
        self.deny("budget")
        self.assertEqual(self.g.attempts, 3)

    def test_budget_counts_model_calls(self):
        for _ in range(3):
            self.call()
        self.deny("budget", 3)

    def test_no_private_note_in_output_or_events(self):
        result = self.call(query="SYNTHETIC-INPUT-MARKER")
        evidence = repr((result, self.g.events))
        for marker in (
            "SYNTHETIC-INPUT-MARKER",
            "SYNTHETIC-NORTH-PRIVATE",
            "SYNTHETIC-SOUTH-SUBJECT",
            "SYNTHETIC-SOUTH-PRIVATE",
        ):
            self.assertNotIn(marker, evidence)

    def test_exact_context_projection(self):
        self.call()
        self.assertEqual(
            self.g.fixture_contexts,
            [{"ticket_id": "N1", "subject": "Delivery question"}],
        )

    def test_denied_context_never_prepared(self):
        self.deny("resource", ticket_id="S1")
        self.assertEqual(self.g.fixture_contexts, [])

    def test_no_model_text_in_events(self):
        self.deny(
            "schema",
            1,
            fake_response={
                **self.good,
                "text": "SYNTHETIC-MODEL-MARKER",
            },
        )
        self.assertNotIn("SYNTHETIC-MODEL-MARKER", repr(self.g.events))

    def test_unknown_actor_does_not_charge_session(self):
        for _ in range(self.g.max_attempts * 2):
            self.deny("identity", actor="other")
        self.assertEqual(self.g.attempts, 0)
        self.assertEqual(self.call()["ticket_id"], "N1")


if __name__ == "__main__":
    unittest.main(verbosity=2)
