"""Chapter 7 defensive lab. Synthetic data only; no network or cloud calls.
Tested with Python 3 and cryptography 50.0.0.
Run: python Chapter_07_Data_Secrets_Encryption_Lab.py
"""

import json
import os
import re
import unittest
from dataclasses import dataclass, replace
from cryptography.exceptions import InvalidKey, InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.argon2 import Argon2id


@dataclass(frozen=True)
class Scope:
    tenant: str
    record: str
    purpose: str


@dataclass(frozen=True)
class Envelope:
    version: int
    nonce: bytes
    ciphertext: bytes  # includes authentication tag


def aad(scope: Scope, version: int) -> bytes:
    return json.dumps(
        [
            "field-v1",
            scope.tenant,
            scope.record,
            scope.purpose,
            version,
        ],
        separators=(",", ":"),
        ensure_ascii=True,
    ).encode("ascii")


from threading import Lock


class Keyring:
    """Lab only: real key custody must be external to the app."""

    def __init__(self, cap=3):
        if type(cap) is not int or cap < 1:
            raise ValueError("invalid cap")
        self.keys = {1: AESGCM.generate_key(bit_length=256)}
        self.active = 1
        self.cap = cap
        self.counts = {1: 0}
        self.lock = Lock()

    def rotate(self):
        with self.lock:
            version = self.active + 1
            self.keys[version] = AESGCM.generate_key(bit_length=256)
            self.counts[version] = 0
            self.active = version

    def encrypt(self, scope: Scope, plaintext: bytes) -> Envelope:
        with self.lock:
            version = self.active
            if self.counts[version] >= self.cap:
                raise PermissionError("key-budget")
            # Reserve before encryption; failed writes are not refunded.
            self.counts[version] += 1
        nonce = os.urandom(12)
        ciphertext = AESGCM(self.keys[version]).encrypt(
            nonce, plaintext, aad(scope, version)
        )
        return Envelope(version, nonce, ciphertext)

    def decrypt(self, scope: Scope, envelope: Envelope) -> bytes:
        key = self.keys[
            envelope.version
        ]  # unknown version fails closed
        return AESGCM(key).decrypt(
            envelope.nonce,
            envelope.ciphertext,
            aad(scope, envelope.version),
        )


def read_field(keys, actor_tenant, permitted, trusted_scope, envelope):
    # actor_tenant and permitted represent upstream authorization
    # check, not values accepted from HTTP request bodies.
    if permitted is not True or actor_tenant != trusted_scope.tenant:
        raise PermissionError("access denied")
    return keys.decrypt(trusted_scope, envelope)


def password_hash(password: bytes) -> str:
    # OWASP minimum baseline; benchmark and tune for actual deployment.
    return Argon2id(
        salt=os.urandom(16),
        length=32,
        iterations=2,
        lanes=1,
        memory_cost=19456,
    ).derive_phc_encoded(password)


def password_matches(password: bytes, stored_phc: str) -> bool:
    # Only a trusted credential-store value; not supplied by a login caller.
    # Deliberately fixed teaching profile: reject malformed or unreviewed
    # parameters before allocating memory. Production needs bounded migration profiles.
    if (
        type(stored_phc) is not str
        or len(stored_phc) > 256
        or re.fullmatch(
            r"\$argon2id\$v=19\$m=19456,t=2,p=1\$[A-Za-z0-9+/]{22}\$[A-Za-z0-9+/]{43}",
            stored_phc,
        )
        is None
    ):
        return False
    try:
        Argon2id.verify_phc_encoded(password, stored_phc)
        return True
    except (InvalidKey, ValueError):
        return False


@dataclass(frozen=True)
class AuditEvent:
    event: str
    tenant: str
    record: str
    outcome: str


def project_audit(event: AuditEvent) -> str:
    # Callers must use non-secret, opaque identifiers and fixed vocabulary.
    if event.event not in {"field_read", "field_write"}:
        raise ValueError("unknown event")
    if event.outcome not in {"allowed", "denied", "error"}:
        raise ValueError("unknown outcome")
    return json.dumps(
        {
            "event": event.event,
            "tenant": event.tenant,
            "record": event.record,
            "outcome": event.outcome,
        },
        separators=(",", ":"),
    )


class LabTests(unittest.TestCase):
    def setUp(self):
        self.k = Keyring()
        self.s = Scope("tenant-a", "record-7", "contact")
        self.p = b"fictional-private-value"
        self.e = self.k.encrypt(self.s, self.p)

    def test_round_trip(self):
        self.assertEqual(self.k.decrypt(self.s, self.e), self.p)

    def test_nonce_and_ciphertext_differ(self):
        other = self.k.encrypt(self.s, self.p)
        # A small smoke test, not a statistical proof of uniqueness.
        self.assertNotEqual(other.nonce, self.e.nonce)
        self.assertNotEqual(other.ciphertext, self.e.ciphertext)

    def test_ciphertext_tamper(self):
        c = self.e.ciphertext
        altered = replace(self.e, ciphertext=bytes([c[0] ^ 1]) + c[1:])
        with self.assertRaises(InvalidTag):
            self.k.decrypt(self.s, altered)

    def test_nonce_tamper(self):
        n = self.e.nonce
        with self.assertRaises(InvalidTag):
            self.k.decrypt(
                self.s, replace(self.e, nonce=bytes([n[0] ^ 1]) + n[1:])
            )

    def test_wrong_tenant(self):
        with self.assertRaises(InvalidTag):
            self.k.decrypt(replace(self.s, tenant="tenant-b"), self.e)

    def test_wrong_record(self):
        with self.assertRaises(InvalidTag):
            self.k.decrypt(replace(self.s, record="record-8"), self.e)

    def test_wrong_purpose(self):
        with self.assertRaises(InvalidTag):
            self.k.decrypt(replace(self.s, purpose="payment"), self.e)

    def test_authorized_read(self):
        self.assertEqual(
            read_field(self.k, "tenant-a", True, self.s, self.e), self.p
        )

    def test_cross_tenant_authorization(self):
        with self.assertRaises(PermissionError):
            read_field(self.k, "tenant-b", True, self.s, self.e)

    def test_denied_same_tenant(self):
        with self.assertRaises(PermissionError):
            read_field(self.k, "tenant-a", False, self.s, self.e)

    def test_rotation_reads_both_versions(self):
        self.k.rotate()
        new = self.k.encrypt(self.s, self.p)
        self.assertEqual(new.version, 2)
        self.assertEqual(self.k.decrypt(self.s, self.e), self.p)
        self.assertEqual(self.k.decrypt(self.s, new), self.p)

    def test_wrong_existing_version(self):
        self.k.rotate()
        with self.assertRaises(InvalidTag):
            self.k.decrypt(self.s, replace(self.e, version=2))

    def test_missing_version(self):
        with self.assertRaises(KeyError):
            self.k.decrypt(self.s, replace(self.e, version=99))

    def test_migration(self):
        self.k.rotate()
        migrated = self.k.encrypt(
            self.s, self.k.decrypt(self.s, self.e)
        )
        self.assertEqual(migrated.version, 2)
        self.assertEqual(self.k.decrypt(self.s, migrated), self.p)

    def test_password_correct_and_wrong(self):
        phc = password_hash(b"synthetic-password")
        self.assertTrue(password_matches(b"synthetic-password", phc))
        self.assertFalse(password_matches(b"wrong-password", phc))

    def test_password_salts(self):
        a = password_hash(b"synthetic-password")
        b = password_hash(b"synthetic-password")
        self.assertTrue(a.startswith("$argon2id$v=19$"))
        self.assertNotEqual(a, b)

    def test_audit_projection(self):
        source = {
            "event": "field_read",
            "tenant": "tenant-a",
            "record": "record-7",
            "outcome": "allowed",
            "plaintext": self.p.decode(),
            "token": "synthetic-token",
        }
        audit = project_audit(
            AuditEvent(
                source["event"],
                source["tenant"],
                source["record"],
                source["outcome"],
            )
        )
        self.assertEqual(
            set(json.loads(audit)),
            {"event", "tenant", "record", "outcome"},
        )
        self.assertNotIn(source["plaintext"], audit)
        self.assertNotIn(source["token"], audit)

    def test_audit_rejects_free_text_outcome(self):
        with self.assertRaises(ValueError):
            project_audit(
                AuditEvent(
                    "field_read", "tenant-a", "record-7", "unexpected"
                )
            )

    def test_truthy_permission_denied(self):
        with self.assertRaises(PermissionError):
            read_field(self.k, "tenant-a", "false", self.s, self.e)

    def test_unreviewed_password_parameters_denied_before_kdf(self):
        from unittest.mock import patch

        phc = password_hash(b"synthetic")
        with patch.dict(
            password_matches.__globals__, {"Argon2id": None}
        ):
            self.assertFalse(
                password_matches(
                    b"synthetic", phc.replace("m=19456", "m=999999999")
                )
            )
            self.assertFalse(
                password_matches(b"synthetic", "malformed")
            )

    def test_budget_rotation_and_old_reads(self):
        key = Keyring(cap=3)
        envelopes = [key.encrypt(self.s, self.p) for _ in range(3)]
        with self.assertRaises(PermissionError):
            key.encrypt(self.s, self.p)
        key.rotate()
        new = key.encrypt(self.s, self.p)
        self.assertEqual(new.version, 2)
        for old in envelopes:
            self.assertEqual(key.decrypt(self.s, old), self.p)
        self.assertEqual(key.decrypt(self.s, new), self.p)

    def test_budget_concurrent_reservations(self):
        from concurrent.futures import ThreadPoolExecutor

        key = Keyring(cap=3)

        def attempt(_):
            try:
                return key.encrypt(self.s, self.p)
            except PermissionError:
                return None

        with ThreadPoolExecutor(max_workers=6) as pool:
            results = list(pool.map(attempt, range(8)))
        self.assertEqual(sum(x is not None for x in results), 3)


if __name__ == "__main__":
    unittest.main(verbosity=2)
