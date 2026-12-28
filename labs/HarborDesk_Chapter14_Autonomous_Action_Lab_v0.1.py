"""Synthetic local SQLite action/approval fixture; no external calls or real
business state. Only an internal fixture label can change. Python 3 standard
library. Authenticated actor and time are trusted test harness inputs.
"""

from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from dataclasses import dataclass, asdict, replace
import hashlib
import json
import re
from pathlib import Path
import sqlite3
import tempfile
import threading
import unittest


class Denied(Exception):
    pass


@dataclass(frozen=True)
class Proposal:
    task: str = "task-1"
    tenant: str = "North"
    resource: str = "N1"
    operation: str = "set-fixture-label"
    version: int = 1
    label: str = "reviewed"


def fingerprint(p):
    return hashlib.sha256(
        json.dumps(
            asdict(p), sort_keys=True, separators=(",", ":")
        ).encode()
    ).hexdigest()


class Gateway:
    def __init__(self, path):
        self.path = path
        with closing(self.connect()) as c:
            c.executescript(
                """
            CREATE TABLE control(id INTEGER PRIMARY KEY CHECK(id=1),
                stopped INTEGER, available INTEGER, attempts INTEGER,
                max_attempts INTEGER, effects INTEGER, max_effects INTEGER);
            INSERT INTO control VALUES(1,0,1,0,8,0,2);
            CREATE TABLE task(id TEXT PRIMARY KEY, actor TEXT, tenant TEXT,
                resource TEXT, expires INTEGER, active INTEGER);
            INSERT INTO task VALUES('task-1','agent-1','North','N1',100,1);
            CREATE TABLE task_attempt(task TEXT PRIMARY KEY, used INTEGER);
            CREATE TABLE membership(actor TEXT, tenant TEXT, PRIMARY KEY(actor,tenant));
            INSERT INTO membership VALUES('agent-1','North');
            CREATE TABLE ticket(id TEXT PRIMARY KEY, tenant TEXT, version INTEGER, label TEXT);
            INSERT INTO ticket VALUES('N1','North',1,'new'),('N2','North',1,'new'),('S1','South',1,'new');
            CREATE TABLE approval(id TEXT PRIMARY KEY, actor TEXT, task TEXT, digest TEXT,
                reviewer TEXT, expires INTEGER, active INTEGER, consumed INTEGER);
            CREATE TABLE receipt(actor TEXT, task TEXT, request_id TEXT, digest TEXT,
                approval_id TEXT, outcome TEXT, PRIMARY KEY(actor,task,request_id));
            CREATE TABLE event(id INTEGER PRIMARY KEY, outcome TEXT, reason TEXT);
            """
            )
            c.execute(
                "INSERT INTO approval VALUES(?,?,?,?,?,?,?,?)",
                (
                    "a1",
                    "agent-1",
                    "task-1",
                    fingerprint(Proposal()),
                    "reviewer-1",
                    80,
                    1,
                    0,
                ),
            )

    def connect(self):
        # File-backed SQLite; each call opens its own connection.
        return sqlite3.connect(
            self.path, timeout=5, isolation_level=None
        )

    def admin(self, sql, params=()):
        # Trusted harness ONLY; not part of agent authority.
        with closing(self.connect()) as c:
            c.execute(sql, params)

    def read(self, sql, params=()):
        with closing(self.connect()) as c:
            return c.execute(sql, params).fetchall()

    def execute(
        self,
        actor,
        p,
        approval_id,
        request_id,
        now=50,
        fail_after_update=False,
        *,
        trusted_task="task-1"
    ):
        c = self.connect()
        try:
            c.execute("BEGIN IMMEDIATE")
            try:
                (
                    stopped,
                    available,
                    attempts,
                    max_attempts,
                    effects,
                    max_effects,
                ) = c.execute(
                    "SELECT "
                    "stopped,available,attempts,max_attempts,"
                    "effects,max_effects "
                    "FROM control"
                ).fetchone()
                # trusted_task is assigned by the authenticated harness,
                # never by the proposal. Check authority before charging.
                if (
                    type(actor) is not str
                    or type(trusted_task) is not str
                ):
                    raise Denied("task")
                auth = c.execute(
                    "SELECT actor,tenant,resource,expires,active FROM task "
                    "WHERE id=?",
                    (trusted_task,),
                ).fetchone()
                if (
                    auth is None
                    or auth[0] != actor
                    or now >= auth[3]
                    or auth[4] != 1
                    or c.execute(
                        "SELECT 1 FROM membership WHERE actor=? AND "
                        "tenant=?",
                        (actor, auth[1]),
                    ).fetchone()
                    is None
                ):
                    raise Denied("task")
                used = c.execute(
                    "SELECT used FROM task_attempt WHERE task=?",
                    (trusted_task,),
                ).fetchone()
                if used is not None and used[0] >= max_attempts:
                    raise Denied("attempt-budget")
                if attempts >= 10000:
                    raise Denied("infrastructure-budget")
                c.execute(
                    "INSERT INTO task_attempt VALUES(?,1) "
                    "ON CONFLICT(task) DO UPDATE SET used=used+1",
                    (trusted_task,),
                )
                c.execute("UPDATE control SET attempts=attempts+1")
                if stopped or not available:
                    raise Denied("stopped-or-unavailable")
                if (
                    type(p) is not Proposal
                    or type(request_id) is not str
                    or re.fullmatch(r"[A-Za-z0-9_-]{1,64}", request_id)
                    is None
                    or type(approval_id) is not str
                    or re.fullmatch(r"[A-Za-z0-9_-]{1,64}", approval_id)
                    is None
                    or any(
                        type(v) is not str
                        or re.fullmatch(r"[A-Za-z0-9_-]{1,64}", v)
                        is None
                        for v in (
                            p.task,
                            p.tenant,
                            p.resource,
                            p.operation,
                            p.label,
                        )
                    )
                    or type(p.version) is not int
                    or p.version < 1
                ):
                    raise Denied("schema")
                task = c.execute(
                    "SELECT actor,tenant,resource,expires,active FROM "
                    "task WHERE id=?",
                    (p.task,),
                ).fetchone()
                if (
                    p.task != trusted_task
                    or task is None
                    or task[:3] != (actor, p.tenant, p.resource)
                    or now >= task[3]
                    or not task[4]
                    or c.execute(
                        "SELECT 1 FROM membership WHERE actor=? AND "
                        "tenant=?",
                        (actor, p.tenant),
                    ).fetchone()
                    is None
                ):
                    raise Denied("task")
                if (
                    p.operation != "set-fixture-label"
                    or p.label not in ("reviewed", "closed-fixture")
                ):
                    raise Denied("capability")
                item = c.execute(
                    "SELECT tenant,version FROM ticket WHERE id=?",
                    (p.resource,),
                ).fetchone()
                if item is None or item[0] != p.tenant:
                    raise Denied("resource")
                d = fingerprint(p)
                old = c.execute(
                    "SELECT digest,approval_id,outcome FROM receipt WHERE "
                    "actor=? AND task=? AND request_id=?",
                    (actor, p.task, request_id),
                ).fetchone()
                if old is not None:
                    if old[:2] != (d, approval_id):
                        raise Denied("request-conflict")
                    c.execute(
                        "INSERT INTO event(outcome,reason) "
                        "VALUES('replay','same-receipt')"
                    )
                    c.commit()
                    # Receipt is a fixed status, not protected record
                    # content.
                    return old[2]
                if item[1] != p.version:
                    raise Denied("version")
                a = c.execute(
                    "SELECT "
                    "actor,task,digest,reviewer,expires,active,consumed "
                    "FROM approval WHERE id=?",
                    (approval_id,),
                ).fetchone()
                if (
                    a is None
                    or a[:3] != (actor, p.task, d)
                    or a[3] != "reviewer-1"
                    or a[3] == actor
                    or now >= a[4]
                    or not a[5]
                    or a[6]
                ):
                    raise Denied("approval")
                if effects >= max_effects:
                    raise Denied("effect-budget")
                c.execute(
                    "UPDATE approval SET consumed=1 WHERE id=?",
                    (approval_id,),
                )
                c.execute(
                    "UPDATE ticket SET label=?,version=version+1 WHERE "
                    "id=?",
                    (p.label, p.resource),
                )
                if fail_after_update:
                    raise RuntimeError("synthetic transaction failure")
                c.execute("UPDATE control SET effects=effects+1")
                c.execute(
                    "INSERT INTO receipt VALUES(?,?,?,?,?,?)",
                    (
                        actor,
                        p.task,
                        request_id,
                        d,
                        approval_id,
                        "committed",
                    ),
                )
                c.execute(
                    "INSERT INTO event(outcome,reason) "
                    "VALUES('allowed','committed')"
                )
                c.commit()
                return "committed"
            except Denied as e:
                # All policy denials occur before effect mutation.
                c.execute(
                    "INSERT INTO event(outcome,reason) VALUES('denied',?)",
                    (str(e),),
                )
                c.commit()
                raise
        finally:
            if c.in_transaction:
                c.rollback()
            c.close()


class Tests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.g = Gateway(str(Path(self.tmp.name) / "fixture.sqlite"))
        self.p = Proposal()

    def call(self, **kw):
        args = dict(
            actor="agent-1",
            p=self.p,
            approval_id="a1",
            request_id="r1",
            now=50,
        )
        args.update(kw)
        return self.g.execute(**args)

    def state(self):
        return self.g.read(
            "SELECT version,label FROM ticket WHERE id='N1'"
        )[0]

    def count(self):
        return self.g.read("SELECT effects FROM control")[0][0]

    def deny(self, reason, **kw):
        prior = (
            self.state(),
            self.count(),
            self.g.read("SELECT * FROM receipt"),
            self.g.read("SELECT id,consumed FROM approval"),
        )
        with self.assertRaises(Denied) as e:
            self.call(**kw)
        self.assertEqual(str(e.exception), reason)
        self.assertEqual(
            prior,
            (
                self.state(),
                self.count(),
                self.g.read("SELECT * FROM receipt"),
                self.g.read("SELECT id,consumed FROM approval"),
            ),
        )
        self.assertEqual(
            self.g.read(
                "SELECT outcome,reason FROM event ORDER BY id DESC LIMIT 1"
            ),
            [("denied", reason)],
        )

    def test_commit(self):
        self.assertEqual(self.call(), "committed")
        self.assertEqual(self.state(), (2, "reviewed"))
        self.assertEqual(self.count(), 1)
        self.assertEqual(
            self.g.read("SELECT consumed FROM approval"), [(1,)]
        )

    def test_wrong_actor(self):
        self.deny("task", actor="other")

    def test_wrong_task(self):
        self.deny("task", p=replace(self.p, task="other"))

    def test_wrong_tenant(self):
        self.deny("task", p=replace(self.p, tenant="South"))

    def test_other_ticket(self):
        self.deny("task", p=replace(self.p, resource="N2"))

    def test_cross_tenant(self):
        self.deny("task", p=replace(self.p, resource="S1"))

    def test_revoked_membership(self):
        self.g.admin("DELETE FROM membership")
        self.deny("task")

    def test_task_expiry(self):
        self.deny("task", now=100)

    def test_revoked_task(self):
        self.g.admin("UPDATE task SET active=0")
        self.deny("task")

    def test_stopped(self):
        self.g.admin("UPDATE control SET stopped=1")
        self.deny("stopped-or-unavailable")

    def test_policy_unavailable(self):
        self.g.admin("UPDATE control SET available=0")
        self.deny("stopped-or-unavailable")

    def test_wrong_proposal_type(self):
        self.deny("schema", p={})

    def test_wrong_version_type(self):
        self.deny("schema", p=replace(self.p, version=True))

    def test_empty_request_id(self):
        self.deny("schema", request_id="")

    def test_large_request_id(self):
        self.deny("schema", request_id="x" * 65)

    def test_empty_approval_id(self):
        self.deny("schema", approval_id="")

    def test_unsupported_operation(self):
        self.deny("capability", p=replace(self.p, operation="refund"))

    def test_unsupported_label(self):
        self.deny("capability", p=replace(self.p, label="other"))

    def test_changed_label(self):
        self.deny("approval", p=replace(self.p, label="closed-fixture"))

    def test_stale_version(self):
        self.deny("version", p=replace(self.p, version=2))

    def test_resource_tenant_change(self):
        self.g.admin("UPDATE ticket SET tenant='South' WHERE id='N1'")
        self.deny("resource")

    def test_missing_approval(self):
        self.deny("approval", approval_id="absent")

    def test_expired_approval(self):
        self.deny("approval", now=80)

    def test_revoked_approval(self):
        self.g.admin("UPDATE approval SET active=0")
        self.deny("approval")

    def test_self_approval(self):
        self.g.admin("UPDATE approval SET reviewer='agent-1'")
        self.deny("approval")

    def test_wrong_reviewer(self):
        self.g.admin("UPDATE approval SET reviewer='other'")
        self.deny("approval")

    def test_wrong_approval_actor(self):
        self.g.admin("UPDATE approval SET actor='other'")
        self.deny("approval")

    def test_wrong_approval_task(self):
        self.g.admin("UPDATE approval SET task='other'")
        self.deny("approval")

    def test_consumed_approval(self):
        self.g.admin("UPDATE approval SET consumed=1")
        self.deny("approval")

    def test_retry_same_request(self):
        self.call()
        self.assertEqual(self.call(), "committed")
        self.assertEqual(self.count(), 1)
        self.assertEqual(self.state(), (2, "reviewed"))

    def test_retry_changed_payload(self):
        self.call()
        self.deny(
            "request-conflict",
            p=replace(self.p, label="closed-fixture"),
        )

    def test_retry_changed_approval(self):
        self.call()
        self.deny("request-conflict", approval_id="other")

    def test_replay_new_key(self):
        self.call()
        self.deny("version", request_id="r2")

    def test_receipt_after_stop(self):
        self.call()
        self.g.admin("UPDATE control SET stopped=1")
        self.deny("stopped-or-unavailable")

    def test_receipt_after_membership_revoke(self):
        self.call()
        self.g.admin("DELETE FROM membership")
        self.deny("task")

    def test_attempt_budget_includes_denials(self):
        self.g.admin("UPDATE control SET max_attempts=2")
        self.deny("schema", p={})
        self.deny("schema", p={})
        self.deny("attempt-budget")

    def test_effect_budget(self):
        self.g.admin("UPDATE control SET max_effects=0")
        self.deny("effect-budget")

    def test_second_approved_revision(self):
        self.call()
        p2 = replace(self.p, version=2, label="closed-fixture")
        self.g.admin(
            "INSERT INTO approval VALUES(?,?,?,?,?,?,?,?)",
            (
                "a2",
                "agent-1",
                "task-1",
                fingerprint(p2),
                "reviewer-1",
                80,
                1,
                0,
            ),
        )
        self.call(p=p2, approval_id="a2", request_id="r2")
        self.assertEqual(self.count(), 2)
        self.assertEqual(self.state(), (3, "closed-fixture"))

    def test_effect_budget_after_commit(self):
        self.g.admin("UPDATE control SET max_effects=1")
        self.call()
        p2 = replace(self.p, version=2, label="closed-fixture")
        self.g.admin(
            "INSERT INTO approval VALUES(?,?,?,?,?,?,?,?)",
            (
                "a2",
                "agent-1",
                "task-1",
                fingerprint(p2),
                "reviewer-1",
                80,
                1,
                0,
            ),
        )
        self.deny(
            "effect-budget", p=p2, approval_id="a2", request_id="r2"
        )
        self.assertEqual(self.count(), 1)

    def test_rollback_and_retry(self):
        with self.assertRaisesRegex(RuntimeError, "synthetic"):
            self.call(fail_after_update=True)
        self.assertEqual(self.state(), (1, "new"))
        self.assertEqual(self.count(), 0)
        self.assertEqual(
            self.g.read("SELECT consumed FROM approval"), [(0,)]
        )
        self.assertEqual(self.g.read("SELECT * FROM receipt"), [])
        self.assertEqual(self.call(), "committed")

    def race(self, ids):
        barrier = threading.Barrier(2)

        def worker(key):
            barrier.wait(timeout=5)
            try:
                return self.call(request_id=key)
            except Denied as e:
                return str(e)

        with ThreadPoolExecutor(max_workers=2) as pool:
            return list(pool.map(worker, ids))

    def test_concurrent_same_request(self):
        self.assertEqual(
            self.race(["r1", "r1"]), ["committed", "committed"]
        )
        self.assertEqual(self.count(), 1)
        self.assertEqual(len(self.g.read("SELECT * FROM receipt")), 1)

    def test_concurrent_different_requests_same_approval(self):
        self.assertCountEqual(
            self.race(["r1", "r2"]), ["committed", "version"]
        )
        self.assertEqual(self.count(), 1)
        self.assertEqual(len(self.g.read("SELECT * FROM receipt")), 1)

    def test_events_no_proposal_payload(self):
        self.deny(
            "capability", p=replace(self.p, label="SYNTHETIC-PRIVATE")
        )
        self.assertNotIn(
            "SYNTHETIC-PRIVATE",
            repr(self.g.read("SELECT * FROM event")),
        )

    def test_invalid_text_is_counted_and_audited(self):
        invalid = chr(0xD800)
        fixtures = [dict(request_id=invalid), dict(approval_id=invalid)]
        fixtures.extend(
            dict(p=replace(self.p, **{field: invalid}))
            for field in (
                "task",
                "tenant",
                "resource",
                "operation",
                "label",
            )
        )
        for i, kw in enumerate(fixtures, 1):
            self.deny("schema", **kw)
            self.assertEqual(
                self.g.read("SELECT attempts FROM control"), [(i,)]
            )
            self.assertEqual(len(self.g.read("SELECT * FROM event")), i)

    def test_unknown_actor_does_not_charge_task(self):
        for _ in range(16):
            self.deny("task", actor="other")
        self.assertEqual(
            self.g.read("SELECT attempts FROM control"), [(0,)]
        )
        self.assertEqual(self.call(), "committed")

    def test_replay_commits_observable_evidence(self):
        self.assertEqual(self.call(), "committed")
        self.assertEqual(self.call(), "committed")
        self.assertEqual(
            self.g.read("SELECT attempts FROM control"), [(2,)]
        )
        self.assertEqual(
            self.g.read("SELECT outcome,reason FROM event ORDER BY id"),
            [("allowed", "committed"), ("replay", "same-receipt")],
        )
        self.assertEqual(self.count(), 1)

    def test_proposal_and_approval_length_limits(self):
        for field in (
            "task",
            "tenant",
            "resource",
            "operation",
            "label",
        ):
            with self.subTest(field=field):
                self.deny(
                    "schema", p=replace(self.p, **{field: "x" * 65})
                )
        self.deny("schema", approval_id="x" * 65)
        self.assertEqual(self.call(), "committed")

    def test_text_limit_independent(self):
        self.deny("schema", request_id="x" * 65)
        self.assertEqual(self.call(request_id="x" * 64), "committed")

    def test_cross_tenant_quota_independent(self):
        self.g.admin(
            "INSERT INTO task VALUES(?,?,?,?,?,?)",
            ("task-2", "agent-2", "South", "S1", 100, 1),
        )
        self.g.admin(
            "INSERT INTO membership VALUES(?,?)", ("agent-2", "South")
        )
        for _ in range(8):
            self.deny(
                "schema", actor="agent-2", trusted_task="task-2", p={}
            )
        self.deny(
            "attempt-budget", actor="agent-2", trusted_task="task-2"
        )
        try:
            result = self.call()
        except Denied as e:
            self.fail("independent task denied: " + str(e))
        self.assertEqual(result, "committed")
        self.assertEqual(
            self.g.read("SELECT * FROM task_attempt ORDER BY task"),
            [("task-1", 1), ("task-2", 8)],
        )

    def test_invalid_other_tasks_not_charged(self):
        for expiry, active, member in [
            (49, 1, 1),
            (100, 0, 1),
            (100, 1, 0),
        ]:
            with self.subTest(
                expiry=expiry, active=active, member=member
            ):
                self.g.admin("DELETE FROM task WHERE id='task-2'")
                self.g.admin(
                    "DELETE FROM membership WHERE actor='agent-2'"
                )
                self.g.admin(
                    "INSERT INTO task VALUES(?,?,?,?,?,?)",
                    (
                        "task-2",
                        "agent-2",
                        "South",
                        "S1",
                        expiry,
                        active,
                    ),
                )
                if member:
                    self.g.admin(
                        "INSERT INTO membership VALUES(?,?)",
                        ("agent-2", "South"),
                    )
                self.deny(
                    "task", actor="agent-2", trusted_task="task-2"
                )
        self.assertEqual(self.g.read("SELECT * FROM task_attempt"), [])
        self.assertEqual(self.call(), "committed")

    def test_proposal_cannot_choose_other_task_quota(self):
        self.deny("task", p=replace(self.p, task="task-2"))
        self.assertEqual(
            self.g.read("SELECT * FROM task_attempt"), [("task-1", 1)]
        )


if __name__ == "__main__":
    unittest.main(verbosity=2)
