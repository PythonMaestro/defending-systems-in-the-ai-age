"""Single-process isolation lab: SQLite constraints, cache, queued reads.
No networking, PostgreSQL, Redis, real credentials, or external side effects.
Run: python HarborDesk_Chapter06_Isolation_Lab_v0.1.py
"""
import sqlite3
import unittest
from dataclasses import dataclass
from threading import RLock
from uuid import uuid4

class AccessDenied(Exception):
    pass

@dataclass(frozen=True)
class Job:
    user: str
    tenant: str
    ticket: str

class HarborDesk:
    def __init__(self):
        self.lock = RLock()
        self.db = sqlite3.connect(":memory:", check_same_thread=False)
        self.db.execute("PRAGMA foreign_keys = ON")
        self.db.executescript("""
        CREATE TABLE ticket (
            tenant TEXT NOT NULL, id TEXT NOT NULL, text TEXT NOT NULL,
            PRIMARY KEY (tenant, id)
        );
        CREATE TABLE comment (
            tenant TEXT NOT NULL, id TEXT NOT NULL, ticket_id TEXT NOT NULL,
            text TEXT NOT NULL, PRIMARY KEY (tenant, id),
            FOREIGN KEY (tenant, ticket_id) REFERENCES ticket(tenant, id)
        );
        """)
        self.db.executemany("INSERT INTO ticket VALUES (?, ?, ?)", [
            ("north", "shared-1", "North synthetic ticket"),
            ("south", "shared-1", "South synthetic ticket"),
            ("north", "north-only", "North private fixture"),
        ])
        self.db.commit()
        self.memberships = {("alice", "north"): "support",
                            ("sam", "north"): "support",
                            ("sam", "south"): "reader",
                            ("viewer", "north"): "billing"}
        # All cached values have the same field-level read policy in this lab.
        self.cache = {}
        self.jobs = {}
        self.results = {}

    def close(self):
        self.db.close()

    def _authorize(self, user, tenant):
        # user is an already-verified fixture identity, never a raw request field.
        if self.memberships.get((user, tenant)) not in {"support", "reader"}:
            raise AccessDenied()

    def _lookup(self, tenant, ticket):
        row = self.db.execute(
            "SELECT text FROM ticket WHERE tenant = ? AND id = ?",
            (tenant, ticket),
        ).fetchone()
        if row is None:
            raise AccessDenied()
        return row[0]

    def read(self, user, tenant, ticket):
        with self.lock:
            self._authorize(user, tenant)
            key = (tenant, ticket)
            if key not in self.cache:
                self.cache[key] = self._lookup(tenant, ticket)
            return self.cache[key]

    def revoke(self, user, tenant):
        # Administrative fixture only; no public endpoint.
        with self.lock:
            self.memberships.pop((user, tenant), None)

    def replace_text(self, tenant, ticket, text):
        # Administrative fixture operation, not an authorized business write.
        with self.lock:
            with self.db:
                cur = self.db.execute(
                    "UPDATE ticket SET text = ? WHERE tenant = ? AND id = ?",
                    (text, tenant, ticket),
                )
                if cur.rowcount != 1:
                    raise AccessDenied()
            # Invalidate while still holding the same process-local lock.
            self.cache.pop((tenant, ticket), None)
            # This lab uses a conservative snapshot policy: invalidate old job
            # results when the underlying record changes; rerun is required.
            for key,(job,_) in list(self.results.items()):
                if (job.tenant,job.ticket)==(tenant,ticket):
                    del self.results[key]

    def enqueue(self, user, tenant, ticket):
        with self.lock:
            self._authorize(user, tenant)
            self._lookup(tenant, ticket)
            job_id = uuid4().hex
            self.jobs[job_id] = Job(user, tenant, ticket)
            return job_id

    def run_job(self, job_id):
        # Internal worker entry point. No caller-supplied tenant or principal.
        with self.lock:
            job = self.jobs.pop(job_id, None)
            if job is None:
                raise AccessDenied()
            # Re-evaluate authority at execution time; no enqueue-time grant.
            text = self.read(job.user, job.tenant, job.ticket)
            self.results[job_id] = (job, text)

    def result(self, user, tenant, job_id):
        with self.lock:
            self._authorize(user, tenant)
            item = self.results.get(job_id)
            if item is None:
                raise AccessDenied()
            job, text = item
            if (job.user, job.tenant) != (user, tenant):
                raise AccessDenied()
            return text

class IsolationTests(unittest.TestCase):
    def setUp(self):
        self.app = HarborDesk()
        self.addCleanup(self.app.close)

    def test_ISO_001_same_local_id_different_tenant(self):
        self.assertEqual(self.app.read("sam", "north", "shared-1"), "North synthetic ticket")
        self.assertEqual(self.app.read("sam", "south", "shared-1"), "South synthetic ticket")

    def test_ISO_001_wrong_tenant_record_denied(self):
        with self.assertRaises(AccessDenied):
            self.app.read("sam", "south", "north-only")

    def test_ISO_001_nonmember_denied(self):
        with self.assertRaises(AccessDenied):
            self.app.read("alice", "south", "shared-1")

    def test_ISO_002_composite_fk_accepts_matching_parent(self):
        with self.app.db:
            self.app.db.execute("INSERT INTO comment VALUES (?, ?, ?, ?)",
                                ("north", "c1", "north-only", "Note"))
        self.assertEqual(self.app.db.execute("SELECT count(*) FROM comment").fetchone()[0], 1)

    def test_ISO_002_composite_fk_rejects_cross_tenant_parent(self):
        with self.assertRaises(sqlite3.IntegrityError):
            with self.app.db:
                self.app.db.execute("INSERT INTO comment VALUES (?, ?, ?, ?)",
                                    ("south", "c1", "north-only", "Note"))
        self.assertEqual(self.app.db.execute("SELECT count(*) FROM comment").fetchone()[0], 0)

    def test_ISO_002_duplicate_id_same_tenant_rejected(self):
        with self.assertRaises(sqlite3.IntegrityError):
            with self.app.db:
                self.app.db.execute("INSERT INTO ticket VALUES (?, ?, ?)",
                                    ("north", "shared-1", "Duplicate"))

    def test_ISO_003_cache_separates_tenants(self):
        self.app.read("sam", "north", "shared-1")
        self.assertEqual(self.app.read("sam", "south", "shared-1"), "South synthetic ticket")
        self.assertEqual(len(self.app.cache), 2)

    def test_ISO_003_cache_hit_rechecks_membership(self):
        self.app.read("alice", "north", "shared-1")
        self.app.revoke("alice", "north")
        with self.assertRaises(AccessDenied):
            self.app.read("alice", "north", "shared-1")

    def test_ISO_003_cache_does_not_grant_role(self):
        self.app.read("alice", "north", "shared-1")
        with self.assertRaises(AccessDenied):
            self.app.read("viewer", "north", "shared-1")

    def test_ISO_003_update_invalidates_only_selected_tenant(self):
        self.app.read("sam", "north", "shared-1")
        self.app.read("sam", "south", "shared-1")
        self.app.replace_text("north", "shared-1", "Updated North")
        self.assertEqual(self.app.read("sam", "north", "shared-1"), "Updated North")
        self.assertEqual(self.app.read("sam", "south", "shared-1"), "South synthetic ticket")

    def test_ISO_004_enqueue_denies_unowned_record(self):
        with self.assertRaises(AccessDenied):
            self.app.enqueue("sam", "south", "north-only")

    def test_ISO_004_worker_rechecks_revocation(self):
        job = self.app.enqueue("alice", "north", "shared-1")
        self.app.revoke("alice", "north")
        with self.assertRaises(AccessDenied):
            self.app.run_job(job)
        self.assertNotIn(job, self.app.results)

    def test_ISO_004_worker_reads_correct_tenant(self):
        job = self.app.enqueue("sam", "south", "shared-1")
        self.app.run_job(job)
        self.assertEqual(self.app.result("sam", "south", job), "South synthetic ticket")

    def test_ISO_004_result_denies_other_user_same_tenant(self):
        job = self.app.enqueue("sam", "north", "shared-1")
        self.app.run_job(job)
        with self.assertRaises(AccessDenied):
            self.app.result("alice", "north", job)

    def test_ISO_004_result_denies_other_selected_tenant(self):
        job = self.app.enqueue("sam", "north", "shared-1")
        self.app.run_job(job)
        with self.assertRaises(AccessDenied):
            self.app.result("sam", "south", job)

    def test_ISO_004_result_denied_after_revocation(self):
        job = self.app.enqueue("alice", "north", "shared-1")
        self.app.run_job(job)
        self.app.revoke("alice", "north")
        with self.assertRaises(AccessDenied):
            self.app.result("alice", "north", job)

    def test_ISO_004_no_second_execution(self):
        job = self.app.enqueue("sam", "south", "shared-1")
        self.app.run_job(job)
        with self.assertRaises(AccessDenied):
            self.app.run_job(job)

    def test_enqueue_authority_independent_of_record(self):
        for actor,tenant in [("alice","south"),("viewer","north")]:
            with self.subTest(actor=actor,tenant=tenant):
                with self.assertRaises(AccessDenied):
                    self.app.enqueue(actor,tenant,"shared-1")
                self.assertEqual(self.app.jobs,{})

    def test_changed_record_invalidates_completed_result(self):
        job=self.app.enqueue("alice","north","shared-1")
        self.app.run_job(job)
        self.app.replace_text("north","shared-1","Updated synthetic ticket")
        with self.assertRaises(AccessDenied):
            self.app.result("alice","north",job)
        new=self.app.enqueue("alice","north","shared-1")
        self.app.run_job(new)
        self.assertEqual(self.app.result("alice","north",new),"Updated synthetic ticket")


if __name__ == "__main__":
    unittest.main(verbosity=2)
