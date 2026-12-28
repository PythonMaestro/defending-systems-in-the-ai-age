"""Offline requestState integrity and one-time continuation fixture.
Trusted identity, request fingerprint and clock come from the harness.
No network, protocol implementation, credential entry or business effect.
"""

import hashlib
import hmac
import json
import secrets
import threading
import unittest


class Denied(Exception):
    pass


class Continuations:
    def __init__(self):
        self.key = secrets.token_bytes(32)
        self.pending = {}
        self.lock = threading.Lock()

    def _tag(self, handle, binding):
        body = json.dumps([handle, *binding], separators=(",", ":"))
        return hmac.new(
            self.key, body.encode(), hashlib.sha256
        ).hexdigest()

    def issue(self, principal, request_digest, now):
        # The server creates state from trusted context, never client claims.
        with self.lock:
            for handle, binding in list(self.pending.items()):
                if now >= binding[2]:
                    del self.pending[handle]
            if len(self.pending) >= 64:
                raise Denied("capacity")
            handle = secrets.token_hex(16)
            binding = (principal, request_digest, now + 10)
            self.pending[handle] = binding
            return handle + "." + self._tag(handle, binding)

    def consume(self, token, principal, request_digest, now):
        if type(token) is not str or len(token) != 97:
            raise Denied("state")
        handle, sep, tag = token.partition(".")
        if (
            not sep
            or len(handle) != 32
            or len(tag) != 64
            or not tag.isascii()
            or not handle.isascii()
        ):
            raise Denied("state")
        with self.lock:
            binding = self.pending.get(handle)
            if binding is None:
                raise Denied("state")
            if not hmac.compare_digest(tag, self._tag(handle, binding)):
                raise Denied("integrity")
            if (
                binding[:2] != (principal, request_digest)
                or now >= binding[2]
            ):
                raise Denied("binding-or-expiry")
            del self.pending[handle]
            return "continuation-accepted"


class Tests(unittest.TestCase):
    def setUp(self):
        self.store = Continuations()
        self.token = self.store.issue("north-user", "request-a", 100)

    def test_valid_continuation(self):
        self.assertEqual(
            self.store.consume(
                self.token, "north-user", "request-a", 109
            ),
            "continuation-accepted",
        )

    def test_modified_tag(self):
        tag = "a" if self.token[-1] != "a" else "b"
        with self.assertRaises(Denied):
            self.store.consume(
                self.token[:-1] + tag, "north-user", "request-a", 101
            )

    def test_wrong_principal(self):
        with self.assertRaises(Denied):
            self.store.consume(
                self.token, "south-user", "request-a", 101
            )

    def test_wrong_request(self):
        with self.assertRaises(Denied):
            self.store.consume(
                self.token, "north-user", "request-b", 101
            )

    def test_expiry_boundary(self):
        with self.assertRaises(Denied):
            self.store.consume(
                self.token, "north-user", "request-a", 110
            )

    def test_single_use(self):
        self.store.consume(self.token, "north-user", "request-a", 101)
        with self.assertRaises(Denied):
            self.store.consume(
                self.token, "north-user", "request-a", 102
            )

    def test_concurrent_single_use(self):
        from concurrent.futures import ThreadPoolExecutor

        def consume(_):
            try:
                return self.store.consume(
                    self.token, "north-user", "request-a", 101
                )
            except Denied:
                return None

        with ThreadPoolExecutor(max_workers=4) as pool:
            results = list(pool.map(consume, range(4)))
        self.assertEqual(results.count("continuation-accepted"), 1)

    def test_invalid_state_shape(self):
        for value in (None, "", "x" * 98, "x" * 97):
            with self.assertRaises(Denied):
                self.store.consume(
                    value, "north-user", "request-a", 101
                )

    def test_capacity_and_expiry_cleanup(self):
        for i in range(63):
            self.store.issue("north-user", str(i), 100)
        with self.assertRaises(Denied):
            self.store.issue("north-user", "extra", 100)
        self.store.issue("north-user", "extra", 110)
        self.assertEqual(len(self.store.pending), 1)


if __name__ == "__main__":
    unittest.main(verbosity=2)
