"""Offline release-gate teaching fixture. Synthetic blobs only; no installs,
network, actual CI, cloud, production credentials or deployment actions.
Ed25519 verifies a signed local provenance object, NOT SLSA certification.
Test environment: Python 3.12.16, cryptography 50.0.0.
"""

from dataclasses import asdict, dataclass, replace
import hashlib
import json
import unittest
from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import (
    Ed25519PrivateKey,
)


def digest(blob: bytes) -> str:
    return hashlib.sha256(blob).hexdigest()


def encode(obj) -> bytes:
    return json.dumps(
        asdict(obj), sort_keys=True, separators=(",", ":")
    ).encode()


@dataclass(frozen=True)
class Dependency:
    name: str
    version: str
    origin: str
    sha256: str


@dataclass(frozen=True)
class Manifest:
    dependencies: tuple[Dependency, ...]


@dataclass(frozen=True)
class Provenance:
    format: str
    artifact: str
    manifest: str
    repository: str
    commit: str
    workflow: str
    builder: str
    sbom: str


@dataclass(frozen=True)
class Review:
    artifact: str
    provenance: str
    environment: str
    reviewer: str
    active: bool
    expires: int
    approval_id: str = "review-1"


@dataclass(frozen=True)
class Scan:
    artifact: str
    passed: bool
    expires: int


class Denied(Exception):
    pass


class Gate:
    """Trusted policy and review/scan fixture records are external inputs;
    a genuine service must authenticate/protect them and its clock."""

    def __init__(self, pubkey, locked, commit):
        self.pubkey = pubkey
        self.locked = locked
        self.commit = commit
        self.review = None
        self.scan = None
        self.available = True
        self.admitted = []
        self.consumed = set()
        self.events = []

    def admit(
        self,
        *,
        artifact,
        manifest,
        materials,
        sbom,
        provenance,
        signature,
        actor,
        environment,
        now
    ):
        try:
            if (
                not self.available
                or actor != "release-service"
                or environment != "prod-fixture"
            ):
                raise Denied("authority")
            if (
                type(artifact) is not bytes
                or type(manifest) is not Manifest
                or type(materials) is not dict
                or type(sbom) is not bytes
                or type(provenance) is not Provenance
                or type(now) is not int
                or type(actor) is not str
                or type(environment) is not str
                or any(type(v) is not bytes for v in materials.values())
            ):
                raise Denied("schema")
            if manifest != self.locked:
                raise Denied("manifest-policy")
            names = [d.name for d in manifest.dependencies]
            if len(names) != len(set(names)) or set(materials) != set(
                names
            ):
                raise Denied("material-set")
            for dependency in manifest.dependencies:
                if (
                    digest(materials[dependency.name])
                    != dependency.sha256
                ):
                    raise Denied("material-integrity")
            if type(signature) is not bytes:
                raise Denied("provenance-signature")
            body = encode(provenance)
            try:
                self.pubkey.verify(signature, body)
            except InvalidSignature:
                raise Denied("provenance-signature") from None
            actual = digest(artifact)
            expected = Provenance(
                "harbordesk-lab-v1",
                actual,
                digest(encode(manifest)),
                "harbordesk-fixture",
                self.commit,
                "protected-build-v1",
                "builder-fixture",
                digest(sbom),
            )
            if provenance != expected:
                raise Denied("provenance-expectations")
            # SBOM fixture is an abstract inventory, not an independently
            # extracted SPDX/CycloneDX document or a real completeness
            # check.
            if sbom != encode(manifest):
                raise Denied("inventory-mismatch")
            review = self.review
            if (
                review is None
                or not review.active
                or review.expires <= now
                or review.reviewer != "independent-reviewer"
                or (
                    review.artifact,
                    review.provenance,
                    review.environment,
                )
                != (actual, digest(body), environment)
            ):
                raise Denied("review")
            scan = self.scan
            if (
                scan is None
                or not scan.passed
                or scan.expires <= now
                or scan.artifact != actual
            ):
                raise Denied("scan")
            if (
                type(review.approval_id) is not str
                or not review.approval_id
            ):
                raise Denied("review")
            if review.approval_id in self.consumed:
                raise Denied("already-admitted")
            self.consumed.add(review.approval_id)
            self.admitted.append((environment, actual))
            self.events.append(
                {"outcome": "allowed", "reason": "policy"}
            )
            return actual
        except Denied as e:
            self.events.append({"outcome": "denied", "reason": str(e)})
            raise


class ReleaseTests(unittest.TestCase):
    def setUp(self):
        # Ephemeral signing key created in memory for each test.
        self.key = Ed25519PrivateKey.generate()
        self.materials = {
            "fixture-a": b"synthetic-a",
            "fixture-b": b"synthetic-b",
        }
        self.manifest = Manifest(
            tuple(
                Dependency(
                    name,
                    "1.0",
                    "approved-fixture-registry",
                    digest(blob),
                )
                for name, blob in sorted(self.materials.items())
            )
        )
        self.artifact = b"synthetic HarborDesk release bytes"
        self.sbom = encode(self.manifest)
        self.prov = Provenance(
            "harbordesk-lab-v1",
            digest(self.artifact),
            digest(encode(self.manifest)),
            "harbordesk-fixture",
            "approved-commit-fixture",
            "protected-build-v1",
            "builder-fixture",
            digest(self.sbom),
        )
        self.sig = self.key.sign(encode(self.prov))
        self.gate = Gate(
            self.key.public_key(), self.manifest, self.prov.commit
        )
        self.gate.review = Review(
            digest(self.artifact),
            digest(encode(self.prov)),
            "prod-fixture",
            "independent-reviewer",
            True,
            100,
        )
        self.gate.scan = Scan(digest(self.artifact), True, 100)

    def request(self, **kwargs):
        fields = dict(
            artifact=self.artifact,
            manifest=self.manifest,
            materials=self.materials,
            sbom=self.sbom,
            provenance=self.prov,
            signature=self.sig,
            actor="release-service",
            environment="prod-fixture",
            now=50,
        )
        fields.update(kwargs)
        return self.gate.admit(**fields)

    def denied(self, reason, **kwargs):
        with self.assertRaises(Denied) as err:
            self.request(**kwargs)
        self.assertEqual(str(err.exception), reason)
        self.assertEqual(self.gate.admitted, [])
        self.assertEqual(
            self.gate.events[-1],
            {"outcome": "denied", "reason": reason},
        )

    def signed_wrong_prov(self, **changes):
        p = replace(self.prov, **changes)
        self.denied(
            "provenance-expectations",
            provenance=p,
            signature=self.key.sign(encode(p)),
        )

    def test_approved_release(self):
        self.assertEqual(self.request(), digest(self.artifact))
        self.assertEqual(
            self.gate.admitted,
            [("prod-fixture", digest(self.artifact))],
        )

    def test_unapproved_actor(self):
        self.denied("authority", actor="build-worker")

    def test_wrong_environment(self):
        self.denied("authority", environment="other")

    def test_unavailable_authority(self):
        self.gate.available = False
        self.denied("authority")

    def test_changed_dependency_version(self):
        changed = replace(self.manifest.dependencies[0], version="2.0")
        self.denied(
            "manifest-policy",
            manifest=Manifest((changed, self.manifest.dependencies[1])),
        )

    def test_changed_dependency_origin(self):
        changed = replace(self.manifest.dependencies[0], origin="other")
        self.denied(
            "manifest-policy",
            manifest=Manifest((changed, self.manifest.dependencies[1])),
        )

    def test_missing_material(self):
        self.denied(
            "material-set",
            materials={"fixture-a": self.materials["fixture-a"]},
        )

    def test_extra_material(self):
        self.denied(
            "material-set",
            materials={**self.materials, "unexpected": b"extra"},
        )

    def test_altered_material(self):
        self.denied(
            "material-integrity",
            materials={**self.materials, "fixture-a": b"changed"},
        )

    def test_duplicate_lock_rejected(self):
        m = Manifest(
            (
                self.manifest.dependencies[0],
                self.manifest.dependencies[0],
            )
        )
        self.gate.locked = m
        self.denied("material-set", manifest=m)

    def test_unauthenticated_provenance_change(self):
        self.denied(
            "provenance-signature",
            provenance=replace(self.prov, builder="other"),
        )

    def test_wrong_signing_key(self):
        key = Ed25519PrivateKey.generate()
        self.denied(
            "provenance-signature",
            signature=key.sign(encode(self.prov)),
        )

    def test_missing_signature(self):
        self.denied("provenance-signature", signature=b"")

    def test_signed_wrong_builder(self):
        self.signed_wrong_prov(builder="other")

    def test_signed_wrong_repository(self):
        self.signed_wrong_prov(repository="other")

    def test_signed_wrong_commit(self):
        self.signed_wrong_prov(commit="other")

    def test_signed_wrong_workflow(self):
        self.signed_wrong_prov(workflow="other")

    def test_signed_wrong_format(self):
        self.signed_wrong_prov(format="other")

    def test_signed_wrong_manifest_digest(self):
        self.signed_wrong_prov(manifest="other")

    def test_changed_artifact(self):
        self.denied("provenance-expectations", artifact=b"changed")

    def test_changed_sbom(self):
        self.denied("provenance-expectations", sbom=b"changed")

    def test_signed_inventory_mismatch(self):
        sbom = b"wrong inventory"
        p = replace(self.prov, sbom=digest(sbom))
        self.denied(
            "inventory-mismatch",
            sbom=sbom,
            provenance=p,
            signature=self.key.sign(encode(p)),
        )

    def test_missing_review(self):
        self.gate.review = None
        self.denied("review")

    def test_revoked_review(self):
        self.gate.review = replace(self.gate.review, active=False)
        self.denied("review")

    def test_expired_review(self):
        self.gate.review = replace(self.gate.review, expires=50)
        self.denied("review")

    def test_review_wrong_authority(self):
        self.gate.review = replace(
            self.gate.review, reviewer="builder-fixture"
        )
        self.denied("review")

    def test_review_wrong_artifact(self):
        self.gate.review = replace(self.gate.review, artifact="other")
        self.denied("review")

    def test_review_wrong_provenance(self):
        self.gate.review = replace(self.gate.review, provenance="other")
        self.denied("review")

    def test_review_wrong_environment(self):
        self.gate.review = replace(
            self.gate.review, environment="other"
        )
        self.denied("review")

    def test_missing_scan(self):
        self.gate.scan = None
        self.denied("scan")

    def test_failed_scan(self):
        self.gate.scan = replace(self.gate.scan, passed=False)
        self.denied("scan")

    def test_stale_scan(self):
        self.gate.scan = replace(self.gate.scan, expires=50)
        self.denied("scan")

    def test_scan_wrong_artifact(self):
        self.gate.scan = replace(self.gate.scan, artifact="other")
        self.denied("scan")

    def test_wrong_signature_type(self):
        self.denied("provenance-signature", signature=None)

    def test_duplicate_admission_denied(self):
        self.request()
        with self.assertRaisesRegex(Denied, "already-admitted"):
            self.request()
        self.assertEqual(len(self.gate.admitted), 1)
        self.assertEqual(
            self.gate.events[-1]["reason"], "already-admitted"
        )

    def test_new_review_allows_retry(self):
        self.request()
        self.gate.review = replace(
            self.gate.review, approval_id="review-2"
        )
        try:
            self.request()
        except Denied as e:
            self.fail("fresh authorization denied: " + str(e))
        self.assertEqual(len(self.gate.admitted), 2)

    def test_bad_inputs_audited(self):
        for field in (
            "artifact",
            "manifest",
            "materials",
            "sbom",
            "provenance",
            "now",
        ):
            for value in (None, []):
                with self.subTest(field=field, value=value):
                    count = len(self.gate.events)
                    self.denied("schema", **{field: value})
                    self.assertEqual(len(self.gate.events), count + 1)


if __name__ == "__main__":
    unittest.main(verbosity=2)
