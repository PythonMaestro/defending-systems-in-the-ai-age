"""Offline synthetic detection exercise; no production connectivity or response."""

from dataclasses import dataclass, asdict, replace
import hashlib
import hmac
import json
import re
import unittest

MAX_EVENTS = 1000
WINDOW = 60
THRESHOLD = 3
SOURCES = {
    "identity": {"auth_denied", "heartbeat"},
    "gateway": {"policy_denied", "heartbeat"},
    "egress": {"egress_denied", "heartbeat"},
    "agent": {"tool_denied", "heartbeat"},
    "control": {"canary_touched", "config_changed", "heartbeat"},
}
TENANTS = {"north", "south"}
TOKEN = re.compile(r"[a-z0-9_-]{1,48}", re.ASCII)
KEY = b"fictional-lab-key-not-for-production"
GENESIS = "0" * 64


@dataclass(frozen=True)
class Event:
    source: str
    eid: str
    seq: int
    time: int
    tenant: str
    actor: str
    kind: str


def normalized(raw):
    """Accept only this small schema; producer identity is assumed authenticated."""
    if type(raw) is not dict or set(raw) != set(
        Event.__dataclass_fields__
    ):
        raise ValueError("schema")
    for field in ("source", "eid", "tenant", "actor", "kind"):
        if type(raw[field]) is not str or not TOKEN.fullmatch(
            raw[field]
        ):
            raise ValueError("identifier")
    for field in ("seq", "time"):
        if (
            type(raw[field]) is not int
            or not 0 <= raw[field] <= 1_000_000
        ):
            raise ValueError("integer")
    if raw["seq"] == 0 or raw["tenant"] not in TENANTS:
        raise ValueError("scope")
    if raw["kind"] not in SOURCES.get(raw["source"], set()):
        raise ValueError("source-kind")
    return Event(**raw)


def event(
    source="identity",
    eid="e1",
    seq=1,
    time=10,
    tenant="north",
    actor="a1",
    kind="auth_denied",
):
    return asdict(Event(source, eid, seq, time, tenant, actor, kind))


@dataclass(frozen=True)
class Alert:
    rule: str
    scope: tuple
    evidence: tuple


def detect(batch, *, now, expected_sources=()):
    (
        "One bounded, complete offline batch; no streaming or durable "
        "state."
    )
    if type(batch) is not list or len(batch) > MAX_EVENTS:
        raise ValueError("batch limit")
    if type(now) is not int or not 0 <= now <= 1_000_000:
        raise ValueError("clock")
    if not set(expected_sources) <= SOURCES.keys():
        raise ValueError("inventory")
    by_id = {}
    by_seq = {}
    rejected = {}
    conflicts = {}

    def reject(source):
        rejected[source] = rejected.get(source, 0) + 1

    for raw in batch:
        try:
            e = normalized(raw)
        except ValueError:
            reject("unknown")
            continue
        if e.time > now:
            reject(e.source)
            continue
        by_id.setdefault((e.source, e.eid), set()).add(e)
        by_seq.setdefault((e.source, e.seq), set()).add(e)
    quarantine = set()
    for variants in list(by_id.values()) + list(by_seq.values()):
        if len(variants) > 1:
            quarantine.update(variants)
    for e in quarantine:
        reject(e.source)
        conflicts.setdefault(e.source, set()).add((e.source, e.eid))
    retained = set().union(*by_id.values()) - quarantine
    alerts = [
        Alert(
            "ingestion_rejected",
            (source, count),
            tuple(sorted(conflicts.get(source, ()))),
        )
        for source, count in sorted(rejected.items())
    ]
    alerts += [
        Alert("source_integrity", (source,), tuple(sorted(ids)))
        for source, ids in sorted(conflicts.items())
    ]
    per_source = {}
    windows = {}
    emitted = set()
    for e in sorted(retained, key=lambda x: (x.time, x.source, x.seq)):
        per_source.setdefault(e.source, []).append(e)
        if e.kind in {
            "auth_denied",
            "policy_denied",
            "egress_denied",
            "tool_denied",
        }:
            scope = (e.tenant, e.actor, e.kind)
            w = windows.setdefault(scope, [])
            w[:] = [v for v in w if e.time - v.time <= WINDOW]
            w.append(e)
            if len(w) >= THRESHOLD and scope not in emitted:
                emitted.add(scope)
                alerts.append(
                    Alert(
                        "repeated_denial",
                        scope,
                        tuple((v.source, v.eid) for v in w),
                    )
                )
        elif e.kind in {"canary_touched", "config_changed"}:
            alerts.append(
                Alert(e.kind, (e.tenant, e.actor), ((e.source, e.eid),))
            )
    for source in sorted(per_source):
        entries = sorted(per_source[source], key=lambda e: e.seq)
        for a, b in zip(entries, entries[1:]):
            if b.seq != a.seq + 1:
                alerts.append(
                    Alert(
                        "sequence_gap",
                        (source,),
                        ((source, a.eid), (source, b.eid)),
                    )
                )
            if b.time < a.time:
                alerts.append(
                    Alert(
                        "clock_regression",
                        (source,),
                        ((source, a.eid), (source, b.eid)),
                    )
                )
    for source in sorted(set(expected_sources)):
        heartbeats = [
            e
            for e in per_source.get(source, [])
            if e.kind == "heartbeat"
        ]
        if (
            not heartbeats
            or now - max(e.time for e in heartbeats) > WINDOW
        ):
            alerts.append(Alert("heartbeat_missing", (source,), ()))
    return tuple(alerts)


def tag(key, prev, index, e):
    payload = json.dumps(
        [prev, index, asdict(e)], sort_keys=True, separators=(",", ":")
    ).encode()
    return hmac.new(key, payload, hashlib.sha256).hexdigest()


def context_tag(key, stream, generation):
    if (
        type(stream) is not str
        or not TOKEN.fullmatch(stream)
        or type(generation) is not int
        or generation < 1
    ):
        raise ValueError("invalid stream identity")
    body = json.dumps(
        ["stream-v2", stream, generation], separators=(",", ":")
    ).encode()
    return hmac.new(key, body, hashlib.sha256).hexdigest()


def seal(events, key=KEY, *, stream="fixture", generation=1):
    """Return immutable records and a checkpoint to be retained independently."""
    prev = context_tag(key, stream, generation)
    records = []
    for i, raw in enumerate(events, 1):
        e = normalized(raw)
        prev = tag(key, prev, i, e)
        records.append((e, prev))
    return tuple(records), (len(records), prev)


def verify(records, checkpoint, key, *, stream, generation):
    # Checkpoint has a strict (count, lowercase SHA-256 hex tag) format.
    # Schema validity is not proof of checkpoint provenance or integrity.
    if (
        type(records) is not tuple
        or type(checkpoint) is not tuple
        or len(checkpoint) != 2
        or type(checkpoint[0]) is not int
        or checkpoint[0] < 0
        or type(checkpoint[1]) is not str
        or re.fullmatch(r"[0-9a-f]{64}", checkpoint[1]) is None
        or checkpoint[0] != len(records)
    ):
        return False
    try:
        prev = context_tag(key, stream, generation)
    except ValueError:
        return False
    for i, record in enumerate(records, 1):
        if (
            type(record) is not tuple
            or len(record) != 2
            or type(record[0]) is not Event
            or type(record[1]) is not str
            or re.fullmatch(r"[0-9a-f]{64}", record[1]) is None
        ):
            return False
        e, actual = record
        try:
            normalized(asdict(e))
        except ValueError:
            return False
        expected = tag(key, prev, i, e)
        if not hmac.compare_digest(expected, actual):
            return False
        prev = actual
    return len(records) == checkpoint[0] and hmac.compare_digest(
        prev, checkpoint[1]
    )


class DetectionTests(unittest.TestCase):
    def run_batch(self, batch, **kwargs):
        return detect(batch, now=kwargs.pop("now", 100), **kwargs)

    def repeated(self, **kwargs):
        return [
            event(eid=f"e{i}", seq=i, time=i * 10, **kwargs)
            for i in range(1, 4)
        ]

    def rules(self, batch, **kwargs):
        return [a.rule for a in self.run_batch(batch, **kwargs)]

    def test_empty(self):
        self.assertEqual(self.run_batch([]), ())

    def test_valid_event(self):
        self.assertEqual(normalized(event()).tenant, "north")

    def test_unknown_field(self):
        with self.assertRaises(ValueError):
            normalized(dict(event(), secret="synthetic"))

    def test_missing_field(self):
        e = event()
        del e["actor"]
        with self.assertRaises(ValueError):
            normalized(e)

    def test_invalid_identifier(self):
        with self.assertRaises(ValueError):
            normalized(event(actor="a\nb"))

    def test_unknown_source(self):
        with self.assertRaises(ValueError):
            normalized(event(source="other"))

    def test_source_kind_mismatch(self):
        with self.assertRaises(ValueError):
            normalized(event(kind="tool_denied"))

    def test_invalid_tenant(self):
        with self.assertRaises(ValueError):
            normalized(event(tenant="other"))

    def test_boolean_sequence(self):
        with self.assertRaises(ValueError):
            normalized(event(seq=True))

    def test_zero_sequence(self):
        with self.assertRaises(ValueError):
            normalized(event(seq=0))

    def test_negative_time(self):
        with self.assertRaises(ValueError):
            normalized(event(time=-1))

    def test_future(self):
        self.assertIn(
            "ingestion_rejected", self.rules([event(time=101)])
        )

    def test_max_batch(self):
        with self.assertRaises(ValueError):
            self.run_batch([event()] * (MAX_EVENTS + 1))

    def test_unknown_expected_source(self):
        with self.assertRaises(ValueError):
            self.run_batch([], expected_sources=["other"])

    def test_threshold(self):
        a = self.run_batch(self.repeated())
        self.assertEqual(
            a,
            (
                Alert(
                    "repeated_denial",
                    ("north", "a1", "auth_denied"),
                    (
                        ("identity", "e1"),
                        ("identity", "e2"),
                        ("identity", "e3"),
                    ),
                ),
            ),
        )

    def test_below_threshold(self):
        self.assertEqual(self.run_batch(self.repeated()[:2]), ())

    def test_exact_window(self):
        b = self.repeated()
        b[0]["time"] = 0
        b[2]["time"] = 60
        self.assertIn("repeated_denial", self.rules(b))

    def test_outside_window(self):
        b = self.repeated()
        b[0]["time"] = 0
        b[2]["time"] = 61
        self.assertNotIn("repeated_denial", self.rules(b))

    def test_tenant_isolation(self):
        b = self.repeated()
        b[-1]["tenant"] = "south"
        self.assertNotIn("repeated_denial", self.rules(b))

    def test_actor_isolation(self):
        b = self.repeated()
        b[-1]["actor"] = "a2"
        self.assertNotIn("repeated_denial", self.rules(b))

    def test_kind_isolation(self):
        b = self.repeated()
        b[-1] = event(
            source="agent", eid="t1", kind="tool_denied", time=30
        )
        self.assertNotIn("repeated_denial", self.rules(b))

    def test_duplicate_cannot_raise_count(self):
        b = self.repeated()[:2]
        self.assertEqual(self.run_batch(b + [b[0]]), ())

    def test_duplicate_normalizes(self):
        b = self.repeated()
        self.assertEqual(self.run_batch(b + b), self.run_batch(b))

    def test_conflicting_id(self):
        self.assertIn(
            "ingestion_rejected", self.rules([event(), event(seq=2)])
        )

    def test_conflicting_sequence(self):
        self.assertIn(
            "ingestion_rejected", self.rules([event(), event(eid="e2")])
        )

    def test_reordered_batch(self):
        b = self.repeated()
        self.assertEqual(self.run_batch(b), self.run_batch(b[::-1]))

    def test_single_alert_per_scope(self):
        b = self.repeated() + [event(eid="e4", seq=4, time=40)]
        self.assertEqual(self.rules(b).count("repeated_denial"), 1)

    def test_canary(self):
        self.assertEqual(
            self.rules(
                [event(source="control", kind="canary_touched")]
            ),
            ["canary_touched"],
        )

    def test_configuration(self):
        self.assertEqual(
            self.rules(
                [event(source="control", kind="config_changed")]
            ),
            ["config_changed"],
        )

    def test_egress(self):
        self.assertIn(
            "repeated_denial",
            self.rules(
                self.repeated(source="egress", kind="egress_denied")
            ),
        )

    def test_tool(self):
        self.assertIn(
            "repeated_denial",
            self.rules(
                self.repeated(source="agent", kind="tool_denied")
            ),
        )

    def test_sequence_gap(self):
        self.assertEqual(
            self.rules([event(), event(eid="e3", seq=3, time=20)]),
            ["sequence_gap"],
        )

    def test_clock_regression(self):
        self.assertIn(
            "clock_regression",
            self.rules([event(), event(eid="e2", seq=2, time=5)]),
        )

    def test_no_heartbeat(self):
        self.assertEqual(
            self.rules([], expected_sources=["identity"]),
            ["heartbeat_missing"],
        )

    def test_ordinary_event_not_heartbeat(self):
        self.assertIn(
            "heartbeat_missing",
            self.rules([event()], expected_sources=["identity"]),
        )

    def test_recent_heartbeat(self):
        self.assertEqual(
            self.rules(
                [event(kind="heartbeat", time=40)],
                expected_sources=["identity"],
            ),
            [],
        )

    def test_stale_heartbeat(self):
        self.assertIn(
            "heartbeat_missing",
            self.rules(
                [event(kind="heartbeat", time=39)],
                expected_sources=["identity"],
            ),
        )

    def test_integrity_valid(self):
        r, c = seal(self.repeated())
        self.assertTrue(
            verify(r, c, key=KEY, stream="fixture", generation=1)
        )

    def test_integrity_changed(self):
        r, c = seal(self.repeated())
        e, t = r[0]
        self.assertFalse(
            verify(
                ((replace(e, tenant="south"), t),) + r[1:],
                c,
                key=KEY,
                stream="fixture",
                generation=1,
            )
        )

    def test_integrity_reordered(self):
        r, c = seal(self.repeated())
        self.assertFalse(
            verify(r[::-1], c, key=KEY, stream="fixture", generation=1)
        )

    def test_integrity_suffix_removed(self):
        r, c = seal(self.repeated())
        self.assertFalse(
            verify(r[:-1], c, key=KEY, stream="fixture", generation=1)
        )

    def test_integrity_empty(self):
        r, c = seal([])
        self.assertTrue(
            verify(r, c, key=KEY, stream="fixture", generation=1)
        )

    def test_integrity_wrong_key(self):
        r, c = seal(self.repeated())
        self.assertFalse(
            verify(r, c, b"other", stream="fixture", generation=1)
        )

    def test_integrity_checkpoint_wrong(self):
        r, c = seal(self.repeated())
        self.assertFalse(
            verify(
                r,
                (c[0], GENESIS),
                key=KEY,
                stream="fixture",
                generation=1,
            )
        )

    def test_integrity_unanchored_prefix_is_not_proof(self):
        r, c = seal(self.repeated())
        self.assertTrue(
            verify(
                r[:-1],
                (2, r[1][1]),
                key=KEY,
                stream="fixture",
                generation=1,
            )
        )
        # A locally reconstructed checkpoint cannot establish completeness.

    def test_checkpoint_missing_fields(self):
        r, c = seal(self.repeated())
        for invalid in ((), (c[0],), (c[0], c[1], None), None):
            with self.subTest(checkpoint=invalid):
                self.assertFalse(
                    verify(
                        r,
                        invalid,
                        key=KEY,
                        stream="fixture",
                        generation=1,
                    )
                )

    def test_checkpoint_tag_type(self):
        r, c = seal(self.repeated())
        for invalid in (None, 0, b"x"):
            with self.subTest(tag=invalid):
                self.assertFalse(
                    verify(
                        r,
                        (c[0], invalid),
                        key=KEY,
                        stream="fixture",
                        generation=1,
                    )
                )

    def test_checkpoint_count_type(self):
        r, c = seal(self.repeated())
        for invalid in (True, -1, str(c[0]), float(c[0])):
            with self.subTest(count=invalid):
                self.assertFalse(
                    verify(
                        r,
                        (invalid, c[1]),
                        key=KEY,
                        stream="fixture",
                        generation=1,
                    )
                )

    def test_checkpoint_tag_format(self):
        r, c = seal(self.repeated())
        for invalid in ("g" * 64, "0" * 63, "0" * 65, "A" * 64):
            with self.subTest(tag=invalid):
                self.assertFalse(
                    verify(
                        r,
                        (c[0], invalid),
                        key=KEY,
                        stream="fixture",
                        generation=1,
                    )
                )

    def test_checkpoint_count_mismatch(self):
        r, c = seal(self.repeated())
        self.assertFalse(
            verify(
                r,
                (c[0] + 1, c[1]),
                key=KEY,
                stream="fixture",
                generation=1,
            )
        )

    def test_invalid_events_do_not_suppress_healthy_source(self):
        for raw in (
            {},
            event(source="gateway", kind="policy_denied", time=101),
            event(source="gateway", kind="auth_denied"),
        ):
            rules = self.rules(self.repeated() + [raw])
            self.assertIn("repeated_denial", rules)
            self.assertIn("ingestion_rejected", rules)

    def test_conflict_preserves_other_source_alert(self):
        other = event(source="gateway", kind="policy_denied")
        alerts = self.run_batch(
            self.repeated() + [other, dict(other, seq=2)]
        )
        self.assertIn("repeated_denial", [a.rule for a in alerts])
        self.assertIn(
            Alert(
                "ingestion_rejected",
                ("gateway", 2),
                (("gateway", "e1"),),
            ),
            alerts,
        )

    def test_invalid_record_shapes_return_false(self):
        r, c = seal(self.repeated())
        for bad in (None, (), (r[0][0], None), (r[0][0], "é" * 64)):
            candidate = (bad,) + r[1:]
            self.assertFalse(
                verify(
                    candidate,
                    c,
                    key=KEY,
                    stream="fixture",
                    generation=1,
                )
            )
        self.assertFalse(
            verify(None, c, key=KEY, stream="fixture", generation=1)
        )

    def test_checkpoint_wrong_generation_denied(self):
        r, c = seal(self.repeated(), generation=1)
        self.assertFalse(
            verify(r, c, generation=2, key=KEY, stream="fixture")
        )
        r, c = seal([], generation=1)
        self.assertFalse(
            verify(r, c, generation=2, key=KEY, stream="fixture")
        )

    def test_checkpoint_wrong_stream_denied(self):
        r, c = seal(self.repeated(), stream="north")
        self.assertTrue(
            verify(r, c, stream="north", key=KEY, generation=1)
        )
        self.assertFalse(
            verify(r, c, stream="south", key=KEY, generation=1)
        )

    def test_all_conflict_orders(self):
        from itertools import permutations

        b = self.repeated() + [event(eid="different", seq=1)]
        result = self.run_batch(b)
        for order in permutations(b):
            self.assertEqual(self.run_batch(list(order)), result)
        self.assertNotIn("repeated_denial", [a.rule for a in result])
        self.assertIn(
            Alert(
                "source_integrity",
                ("identity",),
                (("identity", "different"), ("identity", "e1")),
            ),
            result,
        )

    def test_invalid_context(self):
        for stream, generation in [
            (None, 1),
            ("", 1),
            ("fixture", True),
            ("fixture", 0),
            ("fixture", "1"),
        ]:
            with self.subTest(stream=stream, generation=generation):
                with self.assertRaises(ValueError):
                    context_tag(KEY, stream, generation)

    def test_context_mandatory(self):
        r, c = seal(self.repeated())
        with self.assertRaises(TypeError):
            verify(r, c, KEY)


if __name__ == "__main__":
    unittest.main(verbosity=2)
