"""Offline continuous-assurance fixture. No live discovery, telemetry or deployment."""

from dataclasses import dataclass, replace
import unittest
import re

ID = re.compile(r"[a-z0-9_-]{1,40}", re.ASCII)
REQUIRED = {
    "identity": 30,
    "tenant": 30,
    "evidence": 10,
    "recovery": 60,
}
MAX_ASSETS = 32
MAX_RECORDS = 256


@dataclass(frozen=True)
class Asset:
    name: str
    revision: int
    owner: str
    dependencies: tuple = ()


@dataclass(frozen=True)
class Observation:
    asset: str
    revision: int
    control: str
    observed: int
    status: str = "verified"
    dependency_snapshot: (
        tuple
    ) = ()  # sorted (dependency name, revision) pairs


@dataclass(frozen=True)
class Assessment:
    asset: str
    eligible: bool
    blockers: tuple


def identifier(v):
    return type(v) is str and ID.fullmatch(v) is not None


def number(v):
    return type(v) is int and 0 <= v <= 1_000_000


def assess(inventory, observations, *, now):
    (
        "Assumes a complete authoritative inventory and trusted "
        "observation records."
    )
    if (
        not number(now)
        or type(inventory) is not list
        or not 1 <= len(inventory) <= MAX_ASSETS
    ):
        raise ValueError("invalid inventory or clock")
    if (
        type(observations) is not list
        or len(observations) > MAX_RECORDS
    ):
        raise ValueError("invalid evidence manifest")
    assets = {}
    for a in inventory:
        if (
            type(a) is not Asset
            or not identifier(a.name)
            or not number(a.revision)
            or not identifier(a.owner)
            or type(a.dependencies) is not tuple
            or not all(identifier(d) for d in a.dependencies)
            or len(set(a.dependencies)) != len(a.dependencies)
            or a.name in assets
        ):
            raise ValueError("invalid or duplicate asset")
        assets[a.name] = a
    # Inventory dependency references must be complete; cycles rejected
    # in this model.
    visiting, visited = set(), set()

    def visit(name):
        if name in visiting:
            raise ValueError("dependency cycle")
        if name in visited:
            return
        visiting.add(name)
        for d in assets[name].dependencies:
            if d not in assets:
                raise ValueError("unknown dependency")
            visit(d)
        visiting.remove(name)
        visited.add(name)

    for name in assets:
        visit(name)
    # Conservative: each assertion is tied to all transitive dependency
    # revisions.
    snapshots = dependency_snapshots(assets)
    issues = {name: set() for name in assets}
    seen = {}
    for e in observations:
        if (
            type(e) is not Observation
            or not identifier(e.asset)
            or e.asset not in assets
            or type(e.control) is not str
            or e.control not in REQUIRED
        ):
            raise ValueError("unknown or invalid observation")
        k = (e.asset, e.control)
        p = issues[e.asset]
        if k in seen and seen[k] != e:
            p.add("conflict:" + e.control)
        seen[k] = e
        if (
            not number(e.revision)
            or e.revision != assets[e.asset].revision
        ):
            p.add("revision:" + e.control)
        if (
            not number(e.observed)
            or not 0 <= now - e.observed <= REQUIRED[e.control]
        ):
            p.add("freshness:" + e.control)
        if (
            type(e.dependency_snapshot) is not tuple
            or any(
                type(pair) is not tuple
                or len(pair) != 2
                or not identifier(pair[0])
                or not number(pair[1])
                for pair in e.dependency_snapshot
            )
            or e.dependency_snapshot != snapshots[e.asset]
        ):
            p.add("dependency-revision:" + e.control)
        if e.status != "verified":
            p.add("unverified:" + e.control)
    for name in assets:
        for control in REQUIRED:
            if (name, control) not in seen:
                issues[name].add("missing:" + control)
    results = {}

    def result(name):
        if name in results:
            return results[name]
        for d in assets[name].dependencies:
            if not result(d).eligible:
                issues[name].add("dependency:" + d)
        x = Assessment(
            name, not issues[name], tuple(sorted(issues[name]))
        )
        results[name] = x
        return x

    return tuple(result(n) for n in sorted(assets))


def dependency_snapshots(assets):
    """Graph must already be validated as an acyclic complete inventory."""
    cache = {}

    def collect(name):
        if name not in cache:
            deps = set()
            for d in assets[name].dependencies:
                deps.add((d, assets[d].revision))
                deps.update(collect(d))
            cache[name] = tuple(sorted(deps))
        return cache[name]

    return {name: collect(name) for name in assets}


def inventory():
    return [
        Asset("orders", 1, "app-team", ("identity",)),
        Asset("identity", 1, "id-team"),
    ]


def records(assets=None, **kwargs):
    assets = inventory() if assets is None else assets
    snapshots = dependency_snapshots({a.name: a for a in assets})
    return [
        replace(
            Observation(
                a.name,
                a.revision,
                c,
                95,
                dependency_snapshot=snapshots[a.name],
            ),
            **kwargs,
        )
        for a in assets
        for c in REQUIRED
    ]


def by_name(results):
    return {r.asset: r for r in results}


class Tests(unittest.TestCase):
    def check(self, inv=None, obs=None, now=100):
        return by_name(
            assess(
                inventory() if inv is None else inv,
                records() if obs is None else obs,
                now=now,
            )
        )

    def changed(self, **kwargs):
        r = records()
        r[0] = replace(r[0], **kwargs)
        return r

    def test_all_eligible(self):
        self.assertTrue(all(x.eligible for x in self.check().values()))

    def test_empty_records(self):
        self.assertFalse(
            any(x.eligible for x in self.check(obs=[]).values())
        )

    def test_missing_orders(self):
        x = self.check(obs=records()[1:])
        self.assertIn("missing:identity", x["orders"].blockers)
        self.assertTrue(x["identity"].eligible)

    def test_missing_dependency_evidence(self):
        x = self.check(obs=records()[:-1])
        self.assertFalse(x["identity"].eligible)
        self.assertIn("dependency:identity", x["orders"].blockers)

    def test_failed(self):
        self.assertFalse(
            self.check(obs=self.changed(status="failed"))[
                "orders"
            ].eligible
        )

    def test_unknown(self):
        self.assertFalse(
            self.check(obs=self.changed(status="unknown"))[
                "orders"
            ].eligible
        )

    def test_waiver_not_pass(self):
        self.assertFalse(
            self.check(obs=self.changed(status="waived"))[
                "orders"
            ].eligible
        )

    def test_revision(self):
        self.assertIn(
            "revision:identity",
            self.check(obs=self.changed(revision=2))["orders"].blockers,
        )

    def test_change_invalidates(self):
        inv = inventory()
        inv[0] = replace(inv[0], revision=2)
        self.assertFalse(self.check(inv=inv)["orders"].eligible)

    def test_change_reverified(self):
        inv = inventory()
        inv[0] = replace(inv[0], revision=2)
        self.assertTrue(
            self.check(inv=inv, obs=records(inv))["orders"].eligible
        )

    def test_boolean_revision(self):
        self.assertFalse(
            self.check(obs=self.changed(revision=True))[
                "orders"
            ].eligible
        )

    def test_stale(self):
        self.assertIn(
            "freshness:identity",
            self.check(obs=self.changed(observed=69))[
                "orders"
            ].blockers,
        )

    def test_bound(self):
        self.assertTrue(
            self.check(obs=self.changed(observed=70))["orders"].eligible
        )

    def test_future(self):
        self.assertFalse(
            self.check(obs=self.changed(observed=101))[
                "orders"
            ].eligible
        )

    def test_clock(self):
        self.assertFalse(
            self.check(obs=self.changed(observed=True))[
                "orders"
            ].eligible
        )

    def test_evidence_shorter_freshness(self):
        r = records()
        r[2] = replace(r[2], observed=89)
        self.assertIn(
            "freshness:evidence", self.check(obs=r)["orders"].blockers
        )

    def test_conflict(self):
        r = records()
        self.assertIn(
            "conflict:identity",
            self.check(obs=r + [replace(r[0], observed=96)])[
                "orders"
            ].blockers,
        )

    def test_conflict_in_reverse(self):
        r = records()
        self.assertFalse(
            self.check(obs=[replace(r[0], status="failed")] + r)[
                "orders"
            ].eligible
        )

    def test_exact_duplicate(self):
        r = records()
        self.assertTrue(self.check(obs=r + r)["orders"].eligible)

    def test_unknown_asset(self):
        with self.assertRaises(ValueError):
            self.check(obs=self.changed(asset="other"))

    def test_unknown_control(self):
        with self.assertRaises(ValueError):
            self.check(obs=self.changed(control="other"))

    def test_bad_record(self):
        with self.assertRaises(ValueError):
            self.check(obs=records() + [{}])

    def test_bad_manifest(self):
        with self.assertRaises(ValueError):
            self.check(obs=tuple(records()))

    def test_record_limit(self):
        with self.assertRaises(ValueError):
            self.check(obs=records() * 33)

    def test_bad_now(self):
        with self.assertRaises(ValueError):
            self.check(now=True)

    def test_empty_inventory(self):
        with self.assertRaises(ValueError):
            self.check(inv=[])

    def test_duplicate_inventory(self):
        with self.assertRaises(ValueError):
            self.check(inv=inventory() * 2)

    def test_invalid_owner(self):
        inv = inventory()
        inv[0] = replace(inv[0], owner="")
        with self.assertRaises(ValueError):
            self.check(inv=inv)

    def test_invalid_revision(self):
        inv = inventory()
        inv[0] = replace(inv[0], revision=True)
        with self.assertRaises(ValueError):
            self.check(inv=inv)

    def test_undeclared_dependency(self):
        inv = inventory()
        inv[0] = replace(inv[0], dependencies=("missing",))
        with self.assertRaises(ValueError):
            self.check(inv=inv)

    def test_self_cycle(self):
        inv = inventory()
        inv[0] = replace(inv[0], dependencies=("orders",))
        with self.assertRaises(ValueError):
            self.check(inv=inv)

    def test_two_cycle(self):
        inv = inventory()
        inv[1] = replace(inv[1], dependencies=("orders",))
        with self.assertRaises(ValueError):
            self.check(inv=inv)

    def test_duplicate_dependency(self):
        inv = inventory()
        inv[0] = replace(inv[0], dependencies=("identity", "identity"))
        with self.assertRaises(ValueError):
            self.check(inv=inv)

    def test_inventory_limit(self):
        with self.assertRaises(ValueError):
            self.check(
                inv=[Asset("a" + str(i), 1, "team") for i in range(33)]
            )

    def test_new_asset_missing_evidence(self):
        inv = inventory() + [Asset("search", 1, "search-team")]
        self.assertFalse(self.check(inv=inv)["search"].eligible)

    def test_transitive(self):
        inv = inventory() + [Asset("api", 1, "api-team", ("orders",))]
        r = records(inv)
        r[4] = replace(r[4], status="failed")
        x = self.check(inv=inv, obs=r)
        self.assertFalse(x["api"].eligible)
        self.assertIn("dependency:orders", x["api"].blockers)

    def test_independent_asset(self):
        inv = inventory() + [Asset("search", 1, "search-team")]
        r = records(inv)
        r[4] = replace(r[4], status="failed")
        self.assertTrue(self.check(inv=inv, obs=r)["search"].eligible)

    def test_reordered_manifest(self):
        self.assertEqual(
            self.check(),
            self.check(inv=inventory()[::-1], obs=records()[::-1]),
        )

    def test_later_expiration(self):
        self.assertFalse(self.check(now=106)["identity"].eligible)

    def test_labels_not_authoritative_proof(self):
        # No real observation sources are queried; the assertions are assumed trusted.
        self.assertTrue(self.check()["orders"].eligible)

    def test_dependency_revision_reverified_but_consumer_stale(self):
        inv = inventory()
        inv[1] = replace(inv[1], revision=2)
        updated = [r for r in records(inv) if r.asset == "identity"]
        old = [r for r in records() if r.asset == "orders"]
        x = self.check(inv=inv, obs=old + updated)
        self.assertTrue(x["identity"].eligible)
        self.assertIn(
            "dependency-revision:identity", x["orders"].blockers
        )

    def test_dependency_revision_consumer_reverified(self):
        inv = inventory()
        inv[1] = replace(inv[1], revision=2)
        self.assertTrue(
            self.check(inv=inv, obs=records(inv))["orders"].eligible
        )

    def test_transitive_revision_invalidates(self):
        inv = inventory() + [Asset("api", 1, "api-team", ("orders",))]
        new = [
            replace(a, revision=2) if a.name == "identity" else a
            for a in inv
        ]
        obs = [r for r in records(new) if r.asset != "api"] + [
            r for r in records(inv) if r.asset == "api"
        ]
        x = self.check(inv=new, obs=obs)
        self.assertTrue(x["orders"].eligible)
        self.assertFalse(x["api"].eligible)

    def test_missing_dependency_binding(self):
        self.assertIn(
            "dependency-revision:identity",
            self.check(obs=self.changed(dependency_snapshot=()))[
                "orders"
            ].blockers,
        )

    def test_bool_dependency_revision(self):
        self.assertFalse(
            self.check(
                obs=self.changed(
                    dependency_snapshot=(("identity", True),)
                )
            )["orders"].eligible
        )

    def test_dependency_removed(self):
        inv = inventory()
        inv[0] = replace(inv[0], dependencies=())
        self.assertFalse(self.check(inv=inv)["orders"].eligible)


if __name__ == "__main__":
    unittest.main(verbosity=2)
