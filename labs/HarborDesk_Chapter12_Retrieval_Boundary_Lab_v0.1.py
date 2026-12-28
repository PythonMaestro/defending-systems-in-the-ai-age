"""Offline, sequential retrieval policy fixture. No real vector DB, model,
network, credentials or customer data. The index is a list of references;
the cache stores references, never generated answers. Run with Python 3.
"""

from dataclasses import dataclass, replace
import unittest


class Denied(Exception):
    pass


@dataclass(frozen=True)
class Document:
    tenant: str
    version: int
    subject: str
    private_note: str = "SYNTHETIC-PRIVATE"
    state: str = "published"
    source: str = "approved-fixture"
    purpose: str = "support"
    readers: frozenset = frozenset({"north-user"})
    expires: int = 100
    owner: str = ""  # when nonempty, this is personal memory


@dataclass(frozen=True)
class Ref:
    id: str
    version: int


class Gateway:
    def __init__(self):
        self.memberships = {
            ("north-user", "North"),
            ("north-peer", "North"),
            ("south-user", "South"),
        }
        self.docs = {
            "N1": Document("North", 1, "Delivery policy"),
            "N2": Document(
                "North",
                1,
                "Other North policy",
                readers=frozenset({"north-peer"}),
            ),
            "S1": Document(
                "South",
                1,
                "SYNTHETIC-SOUTH",
                readers=frozenset({"south-user"}),
            ),
            "M1": Document(
                "North",
                1,
                "Preferred reply language",
                readers=frozenset({"north-user", "north-peer"}),
                owner="north-user",
            ),
            "Q1": Document(
                "North", 1, "SYNTHETIC-QUARANTINED", state="quarantined"
            ),
        }
        self.index = {
            "delivery": [
                Ref("N1", 1),
                Ref("S1", 1),
                Ref("N2", 1),
                Ref("Q1", 1),
                Ref("M1", 1),
            ]
        }
        self.cache = {}
        self.cache_time = {}
        self.cache_ttl = (
            5  # synthetic ticks; not a production recommendation
        )
        self.tombstones = set()
        self.policy_available = True
        self.events = []
        self.index_reads = 0
        self.max_candidates = 8
        self.max_results = 3

    def identity(self, actor, tenant, purpose):
        if not self.policy_available:
            raise Denied("policy-unavailable")
        if (
            type(actor) is not str
            or type(tenant) is not str
            or type(purpose) is not str
            or (actor, tenant) not in self.memberships
            or purpose != "support"
        ):
            raise Denied("scope")

    def eligible(self, actor, tenant, purpose, ref, now):
        if (
            type(ref) is not Ref
            or type(ref.id) is not str
            or type(ref.version) is not int
        ):
            return None
        d = self.docs.get(ref.id)
        if (
            d is None
            or ref.id in self.tombstones
            or d.version != ref.version
            or d.tenant != tenant
            or d.state != "published"
            or d.source != "approved-fixture"
            or d.purpose != purpose
            or actor not in d.readers
            or now >= d.expires
            or (d.owner and d.owner != actor)
        ):
            return None
        return d

    def retrieve(
        self, actor, tenant, purpose, query, now=50, before_project=None
    ):
        # Trusted actor and time are harness inputs; before_project is a
        # test
        # hook, not a model-controlled action. The index is deliberately
        # contaminated with out-of-scope references to test the final gate.
        try:
            self.identity(actor, tenant, purpose)
            if (
                type(query) is not str
                or not query
                or len(query.encode("utf-8", errors="replace")) > 256
            ):
                raise Denied("query")
            key = (actor, tenant, purpose, query)
            hit = (
                key in self.cache
                and key in self.cache_time
                and 0 <= now - self.cache_time[key] < self.cache_ttl
            )
            if hit:
                refs = self.cache[key]
            else:
                self.index_reads += 1
                refs = tuple(self.index.get(query, []))
            if len(refs) > self.max_candidates:
                raise Denied("candidate-budget")
            # Only eligible candidate references are retained. No fields are
            # copied from untrusted index metadata.
            chosen = []
            for ref in refs:
                if (
                    self.eligible(actor, tenant, purpose, ref, now)
                    is not None
                    and ref not in chosen
                ):
                    chosen.append(ref)
                if len(chosen) == self.max_results:
                    break
            if before_project is not None:
                before_project(self)
            self.identity(actor, tenant, purpose)
            result = []
            final_refs = []
            for ref in chosen:
                d = self.eligible(actor, tenant, purpose, ref, now)
                if d is not None:
                    final_refs.append(ref)
                    result.append(
                        {
                            "id": ref.id,
                            "version": ref.version,
                            "subject": d.subject,
                        }
                    )
            if not hit:
                self.cache[key] = tuple(final_refs)
                self.cache_time[key] = now
            self.events.append(
                {"outcome": "allowed", "returned": len(result)}
            )
            return result
        except Denied as e:
            self.events.append({"outcome": "denied", "reason": str(e)})
            raise


class Tests(unittest.TestCase):
    def setUp(self):
        self.g = Gateway()

    def call(self, **kwargs):
        args = dict(
            actor="north-user",
            tenant="North",
            purpose="support",
            query="delivery",
            now=50,
        )
        args.update(kwargs)
        return self.g.retrieve(**args)

    def ids(self, **kwargs):
        return [r["id"] for r in self.call(**kwargs)]

    def deny(self, reason, **kwargs):
        with self.assertRaises(Denied) as e:
            self.call(**kwargs)
        self.assertEqual(str(e.exception), reason)
        self.assertEqual(
            self.g.events[-1], {"outcome": "denied", "reason": reason}
        )

    def test_allowed_projection(self):
        self.assertEqual(
            self.call(),
            [
                {
                    "id": "N1",
                    "version": 1,
                    "subject": "Delivery policy",
                },
                {
                    "id": "M1",
                    "version": 1,
                    "subject": "Preferred reply language",
                },
            ],
        )

    def test_cross_tenant(self):
        self.assertNotIn("S1", self.ids())

    def test_same_tenant_document_acl(self):
        self.assertNotIn("N2", self.ids())

    def test_quarantine(self):
        self.assertNotIn("Q1", self.ids())

    def test_personal_memory_owner(self):
        self.assertEqual(self.ids(actor="north-peer"), ["N2"])

    def test_south_scope(self):
        self.assertEqual(
            self.ids(actor="south-user", tenant="South"), ["S1"]
        )

    def test_wrong_tenant(self):
        self.deny("scope", tenant="South")

    def test_unknown_actor(self):
        self.deny("scope", actor="unknown")

    def test_wrong_purpose(self):
        self.deny("scope", purpose="export")

    def test_policy_unavailable(self):
        self.g.policy_available = False
        self.deny("policy-unavailable")
        self.assertEqual(self.g.index_reads, 0)

    def test_membership_revoked(self):
        self.g.memberships.remove(("north-user", "North"))
        self.deny("scope")

    def test_expired_documents(self):
        self.assertEqual(self.ids(now=100), [])

    def test_unknown_ref(self):
        self.g.index["delivery"] = [Ref("missing", 1)]
        self.assertEqual(self.ids(), [])

    def test_invalid_ref_type(self):
        self.g.index["delivery"] = ["N1"]
        self.assertEqual(self.ids(), [])

    def test_invalid_ref_version_type(self):
        self.g.index["delivery"] = [Ref("N1", True)]
        self.assertEqual(self.ids(), [])

    def test_stale_version(self):
        self.g.docs["N1"] = replace(self.g.docs["N1"], version=2)
        self.assertNotIn("N1", self.ids())

    def test_unapproved_source(self):
        self.g.docs["N1"] = replace(
            self.g.docs["N1"], source="unapproved"
        )
        self.assertNotIn("N1", self.ids())

    def test_document_purpose(self):
        self.g.docs["N1"] = replace(
            self.g.docs["N1"], purpose="internal"
        )
        self.assertNotIn("N1", self.ids())

    def test_tombstone(self):
        self.g.tombstones.add("N1")
        self.assertNotIn("N1", self.ids())

    def test_duplicate_refs(self):
        self.g.index["delivery"] = [Ref("N1", 1), Ref("N1", 1)]
        self.assertEqual(self.ids(), ["N1"])

    def test_result_budget(self):
        for i in range(4):
            self.g.docs[f"D{i}"] = Document("North", 1, "Synthetic")
        self.g.index["delivery"] = [Ref(f"D{i}", 1) for i in range(4)]
        self.assertEqual(len(self.call()), 3)

    def test_candidate_budget(self):
        self.g.index["delivery"] = [Ref("N1", 1)] * 9
        self.deny("candidate-budget")

    def test_query_empty(self):
        self.deny("query", query="")

    def test_query_type(self):
        self.deny("query", query=42)

    def test_query_bytes(self):
        self.deny("query", query="é" * 129)

    def test_cache_hit(self):
        self.ids()
        self.ids()
        self.assertEqual(self.g.index_reads, 1)

    def test_cache_tenant_scope(self):
        self.ids()
        self.assertEqual(
            self.ids(actor="south-user", tenant="South"), ["S1"]
        )
        self.assertEqual(self.g.index_reads, 2)

    def test_cache_user_scope(self):
        self.ids()
        self.assertEqual(self.ids(actor="north-peer"), ["N2"])

    def test_cache_rechecks_acl(self):
        self.ids()
        self.g.docs["N1"] = replace(
            self.g.docs["N1"], readers=frozenset()
        )
        self.assertNotIn("N1", self.ids())

    def test_cache_rechecks_version(self):
        self.ids()
        self.g.docs["N1"] = replace(self.g.docs["N1"], version=2)
        self.assertNotIn("N1", self.ids())

    def test_cache_rechecks_deletion(self):
        self.ids()
        self.g.tombstones.add("N1")
        self.assertNotIn("N1", self.ids())

    def test_cache_rechecks_expiry(self):
        self.ids()
        self.assertEqual(self.ids(now=100), [])

    def test_cache_rechecks_membership(self):
        self.ids()
        self.g.memberships.clear()
        self.deny("scope")

    def test_cache_poison_ref_denied(self):
        self.g.cache[("north-user", "North", "support", "delivery")] = (
            Ref("S1", 1),
        )
        self.g.cache_time[
            ("north-user", "North", "support", "delivery")
        ] = 50
        self.assertEqual(self.ids(), [])

    def test_revocation_before_projection(self):
        self.deny(
            "scope", before_project=lambda g: g.memberships.clear()
        )

    def test_delete_before_projection(self):
        self.assertNotIn(
            "N1",
            self.ids(before_project=lambda g: g.tombstones.add("N1")),
        )

    def test_version_change_before_projection(self):
        def change(g):
            g.docs["N1"] = replace(g.docs["N1"], version=2)

        self.assertNotIn("N1", self.ids(before_project=change))

    def test_policy_failure_before_projection(self):
        self.deny(
            "policy-unavailable",
            before_project=lambda g: setattr(
                g, "policy_available", False
            ),
        )

    def test_acl_change_before_projection(self):
        def change(g):
            g.docs["N1"] = replace(g.docs["N1"], readers=frozenset())

        self.assertNotIn("N1", self.ids(before_project=change))

    def test_no_private_or_query_in_events(self):
        self.call()
        self.call(query="SYNTHETIC-QUERY")
        evidence = repr(self.g.events)
        for marker in (
            "SYNTHETIC-PRIVATE",
            "SYNTHETIC-SOUTH",
            "SYNTHETIC-QUARANTINED",
            "SYNTHETIC-QUERY",
        ):
            self.assertNotIn(marker, evidence)

    def test_cache_stores_refs_only(self):
        self.ids()
        self.assertEqual(
            self.g.cache[
                ("north-user", "North", "support", "delivery")
            ],
            (Ref("N1", 1), Ref("M1", 1)),
        )

    def test_tenant_check_independent_of_reader_acl(self):
        self.g.docs["S1"] = replace(
            self.g.docs["S1"], readers=frozenset({"north-user"})
        )
        self.assertNotIn("S1", self.ids())

    def test_malformed_actor_denied(self):
        self.deny("scope", actor=[])

    def test_reinstated_document_after_cache_refresh(self):
        self.g.docs["N1"] = replace(
            self.g.docs["N1"], state="quarantined"
        )
        self.assertNotIn("N1", self.ids(now=50))
        self.g.docs["N1"] = replace(
            self.g.docs["N1"], state="published"
        )
        self.assertIn("N1", self.ids(now=55))


if __name__ == "__main__":
    unittest.main(verbosity=2)
