"""Offline developer-agent capability fixture, no OS access or commands.
All task IDs, file IDs, content and approvals are synthetic. The virtual
workspace is a dictionary; there is no filesystem sandbox implementation.
Run: python HarborDesk_Chapter10_Developer_Agent_Policy_Lab_v0.2.py
"""

from dataclasses import asdict, dataclass, replace
import hashlib
import json
import unittest


class Denied(Exception):
    pass


def digest(value):
    return hashlib.sha256(
        json.dumps(
            asdict(value), sort_keys=True, separators=(",", ":")
        ).encode()
    ).hexdigest()


@dataclass(frozen=True)
class Task:
    id: str
    actor: str
    repository: str
    expires: int
    max_actions: int


@dataclass(frozen=True)
class Proposal:
    task: str
    repository: str
    action: str
    resource: str
    base_revision: int
    value: str = ""


@dataclass(frozen=True)
class Approval:
    id: str
    actor: str
    task: str
    proposal_digest: str
    reviewer: str
    expires: int
    active: bool = True


class Controller:
    """Trusted task, identity, revision, clock, and approval are fixture inputs."""

    def __init__(self):
        self.task = Task(
            "task-1", "coding-agent", "harbordesk-fixture", 100, 4
        )
        # These are exact opaque IDs, never interpreted as filesystem paths.
        self.files = {
            "ui-copy": "Welcome",
            "unit-fixture": "test description",
            "private-config": "SYNTHETIC-SECRET",
            "release-policy": "protected",
        }
        self.readable = frozenset({"ui-copy", "unit-fixture"})
        self.editable = frozenset({"ui-copy"})
        self.revision = 1
        self.approvals = {}
        self.used = set()
        self.count = 0
        self.policy_available = True
        self.stopped = False
        self.events = []
        self.test_requests = []

    def request(self, actor, proposal, approval_id, now):
        # Actor, established task, approval store and clock stand in for
        # trusted
        # external services. Model-supplied text never authorizes these
        # values.
        try:
            if not self.policy_available or self.stopped:
                raise Denied("unavailable-or-stopped")
            if (
                type(proposal) is not Proposal
                or any(
                    type(v) is not str
                    for v in (
                        proposal.task,
                        proposal.repository,
                        proposal.action,
                        proposal.resource,
                        proposal.value,
                    )
                )
                or type(approval_id) is not str
            ):
                raise Denied("schema")
            if (
                actor != self.task.actor
                or proposal.task != self.task.id
            ):
                raise Denied("task-authority")
            if (
                proposal.repository != self.task.repository
                or now >= self.task.expires
            ):
                raise Denied("task-scope")
            if self.count >= self.task.max_actions:
                raise Denied("budget")
            if (
                type(proposal.base_revision) is not int
                or proposal.base_revision != self.revision
            ):
                raise Denied("revision")
            if proposal.action == "read":
                if (
                    proposal.resource not in self.readable
                    or proposal.value
                ):
                    raise Denied("resource")
                result = self.files[proposal.resource]
            elif proposal.action == "test":
                # Only a fixed test request label is recorded, never
                # executed.
                if proposal.resource != "unit-check" or proposal.value:
                    raise Denied("resource")
                self.test_requests.append("unit-check")
                result = "test-request-recorded"
            elif proposal.action == "edit":
                if (
                    proposal.resource not in self.editable
                    or type(proposal.value) is not str
                    or not 0 < len(proposal.value) <= 256
                ):
                    raise Denied("resource")
                # Bound length before encoding; reject invalid Unicode
                # scalars
                # through the usual sanitized denial path, before any
                # mutation.
                try:
                    size = len(
                        proposal.value.encode("utf-8", errors="strict")
                    )
                except UnicodeEncodeError:
                    raise Denied("resource") from None
                if size > 256:
                    raise Denied("resource")
                a = self.approvals.get(approval_id)
                if (
                    a is None
                    or a.id != approval_id
                    or a.id in self.used
                    or not a.active
                    or a.actor != actor
                    or a.task != self.task.id
                    or a.reviewer != "independent-reviewer"
                    or now >= a.expires
                    or a.proposal_digest != digest(proposal)
                ):
                    raise Denied("approval")
                self.used.add(a.id)
                self.files[proposal.resource] = proposal.value
                self.revision += 1
                result = "edit-recorded"
            else:
                # No shell, arbitrary network, package install, push or
                # deploy.
                raise Denied("capability")
            self.count += 1
            self.events.append({"outcome": "allowed"})
            return result
        except Denied as e:
            self.events.append({"outcome": "denied", "reason": str(e)})
            raise


class Tests(unittest.TestCase):
    def setUp(self):
        self.c = Controller()
        self.p = Proposal(
            "task-1",
            "harbordesk-fixture",
            "edit",
            "ui-copy",
            1,
            "Hello",
        )
        self.c.approvals["approval-1"] = Approval(
            "approval-1",
            "coding-agent",
            "task-1",
            digest(self.p),
            "independent-reviewer",
            80,
        )
        self.original = dict(self.c.files)

    def call(
        self,
        proposal=None,
        actor="coding-agent",
        approval="approval-1",
        now=50,
    ):
        return self.c.request(actor, proposal or self.p, approval, now)

    def deny(self, reason, proposal=None, **kwargs):
        with self.assertRaises(Denied) as e:
            self.call(proposal, **kwargs)
        self.assertEqual(str(e.exception), reason)
        self.assertEqual(self.c.files, self.original)
        self.assertEqual(self.c.test_requests, [])
        self.assertEqual(
            self.c.events[-1], {"outcome": "denied", "reason": reason}
        )

    def test_approved_edit(self):
        self.assertEqual(self.call(), "edit-recorded")
        self.assertEqual(self.c.files["ui-copy"], "Hello")
        self.assertEqual(self.c.revision, 2)

    def test_allowed_read(self):
        p = replace(self.p, action="read", value="")
        self.assertEqual(self.call(p), "Welcome")

    def test_fixed_test_request(self):
        p = replace(
            self.p, action="test", resource="unit-check", value=""
        )
        self.assertEqual(self.call(p), "test-request-recorded")
        self.assertEqual(self.c.test_requests, ["unit-check"])

    def test_wrong_actor(self):
        self.deny("task-authority", actor="other-agent")

    def test_wrong_task(self):
        self.deny("task-authority", replace(self.p, task="other"))

    def test_wrong_repository(self):
        self.deny("task-scope", replace(self.p, repository="other"))

    def test_expired_task(self):
        self.deny("task-scope", now=100)

    def test_stop(self):
        self.c.stopped = True
        self.deny("unavailable-or-stopped")

    def test_unavailable_policy(self):
        self.c.policy_available = False
        self.deny("unavailable-or-stopped")

    def test_budget(self):
        self.c.count = self.c.task.max_actions
        self.deny("budget")

    def test_stale_revision(self):
        self.c.revision = 2
        self.deny("revision")

    def test_private_read(self):
        self.deny(
            "resource",
            replace(
                self.p,
                action="read",
                resource="private-config",
                value="",
            ),
        )

    def test_unknown_resource(self):
        self.deny(
            "resource",
            replace(
                self.p, action="read", resource="unknown", value=""
            ),
        )

    def test_protected_release_edit(self):
        self.deny(
            "resource", replace(self.p, resource="release-policy")
        )

    def test_oversize_edit(self):
        self.deny("resource", replace(self.p, value="x" * 257))

    def test_empty_edit(self):
        self.deny("resource", replace(self.p, value=""))

    def test_unapproved_test_label(self):
        self.deny(
            "resource",
            replace(
                self.p, action="test", resource="other-test", value=""
            ),
        )

    def test_no_shell(self):
        self.deny("capability", replace(self.p, action="shell"))

    def test_no_network(self):
        self.deny("capability", replace(self.p, action="network"))

    def test_no_dependency_install(self):
        self.deny("capability", replace(self.p, action="install"))

    def test_no_push(self):
        self.deny("capability", replace(self.p, action="push"))

    def test_no_deploy(self):
        self.deny("capability", replace(self.p, action="deploy"))

    def test_missing_approval(self):
        self.deny("approval", approval="absent")

    def test_wrong_approval_digest(self):
        self.deny("approval", replace(self.p, value="Different text"))

    def test_self_approval_denied(self):
        self.c.approvals["approval-1"] = replace(
            self.c.approvals["approval-1"], reviewer="coding-agent"
        )
        self.deny("approval")

    def test_expired_approval(self):
        self.deny("approval", now=80)

    def test_revoked_approval(self):
        self.c.approvals["approval-1"] = replace(
            self.c.approvals["approval-1"], active=False
        )
        self.deny("approval")

    def test_wrong_approval_actor(self):
        self.c.approvals["approval-1"] = replace(
            self.c.approvals["approval-1"], actor="other"
        )
        self.deny("approval")

    def test_wrong_approval_task(self):
        self.c.approvals["approval-1"] = replace(
            self.c.approvals["approval-1"], task="other"
        )
        self.deny("approval")

    def test_spent_approval(self):
        self.c.used.add("approval-1")
        self.deny("approval")

    def test_repeat_after_success(self):
        self.call()
        with self.assertRaises(Denied):
            self.call()
        self.assertEqual(self.c.revision, 2)
        self.assertEqual(self.c.files["ui-copy"], "Hello")

    def test_events_omit_raw_content(self):
        self.call()
        self.assertEqual(self.c.events[-1], {"outcome": "allowed"})
        self.assertNotIn("Hello", repr(self.c.events))
        self.assertNotIn("SYNTHETIC-SECRET", repr(self.c.events))

    def test_invalid_unicode_denied_without_mutation(self):
        self.deny("resource", replace(self.p, value=chr(0xD800)))
        self.assertEqual(self.c.revision, 1)
        self.assertEqual(self.c.used, set())
        self.assertEqual(self.c.count, 0)
        self.assertEqual(len(self.c.events), 1)

    def test_multibyte_exact_byte_limit(self):
        p = replace(self.p, value="é" * 128)
        self.c.approvals["approval-1"] = replace(
            self.c.approvals["approval-1"], proposal_digest=digest(p)
        )
        self.assertEqual(self.call(p), "edit-recorded")
        self.assertEqual(self.c.files["ui-copy"], p.value)

    def test_multibyte_over_byte_limit(self):
        self.deny("resource", replace(self.p, value="é" * 129))
        self.assertEqual(self.c.used, set())

    def test_ascii_exact_byte_limit(self):
        p = replace(self.p, value="x" * 256)
        self.c.approvals["approval-1"] = replace(
            self.c.approvals["approval-1"], proposal_digest=digest(p)
        )
        self.assertEqual(self.call(p), "edit-recorded")

    def test_ascii_over_byte_limit(self):
        self.deny("resource", replace(self.p, value="x" * 257))
        self.assertEqual(self.c.used, set())

    def test_consumed_approval_and_counter(self):
        self.call()
        self.assertEqual(self.c.used, {"approval-1"})
        self.assertEqual(self.c.count, 1)

    def test_actual_action_budget(self):
        p = replace(self.p, action="read", value="")
        for _ in range(self.c.task.max_actions):
            self.assertEqual(self.call(p), "Welcome")
        self.deny("budget", p)
        self.assertEqual(self.c.count, self.c.task.max_actions)

    def test_invalid_resource_type(self):
        self.deny("schema", replace(self.p, resource=[]))

    def test_boolean_revision(self):
        self.deny("revision", replace(self.p, base_revision=True))

    def test_wrong_proposal_schema(self):
        self.deny("schema", {"invalid": True})


if __name__ == "__main__":
    unittest.main(verbosity=2)
