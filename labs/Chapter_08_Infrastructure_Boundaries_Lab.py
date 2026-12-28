"""Offline defensive policy model. No sockets, real targets, credentials or cloud calls.
Run: python Chapter_08_Infrastructure_Boundaries_Lab.py
"""
from dataclasses import dataclass, replace
from enum import IntEnum
import unittest


@dataclass(frozen=True)
class Flow:
    source: str
    destination: str
    port: int
    protocol: str = "tcp"


# These names are synthetic workload identities, not DNS names.
# An implementation must authenticate them independently.
INGRESS = frozenset({
    Flow("worker", "admin-service", 8443),
    Flow("edge", "api", 8443),
    Flow("api", "db", 5432),
    Flow("api", "queue", 5671),
    Flow("worker", "queue", 5671),
    Flow("worker", "db", 5432),
    Flow("agent", "tool-gateway", 8443),
    Flow("tool-gateway", "api", 8443),
    Flow("fetcher", "egress", 8443),
    Flow("agent", "egress", 8443),
    Flow("admin-broker", "admin-service", 8443),
})
# Source-owned policy contains an extra candidate flow not accepted by
# destination owners. Destination owners likewise have one unmatched rule.
EGRESS = frozenset({
    Flow("api", "admin-service", 8443),
    Flow("edge", "api", 8443),
    Flow("api", "db", 5432),
    Flow("api", "queue", 5671),
    Flow("worker", "queue", 5671),
    Flow("worker", "db", 5432),
    Flow("agent", "tool-gateway", 8443),
    Flow("tool-gateway", "api", 8443),
    Flow("fetcher", "egress", 8443),
    Flow("agent", "egress", 8443),
    Flow("admin-broker", "admin-service", 8443),
})


def flow_allowed(flow: Flow, ingress=INGRESS, egress=EGRESS) -> bool:
    """Models *new* flow initiation only, not stateful
    return traffic."""
    return flow in ingress and flow in egress


class DataClass(IntEnum):
    PUBLIC = 0
    INTERNAL = 1
    CONFIDENTIAL = 2
    RESTRICTED = 3


@dataclass(frozen=True)
class Integration:
    workload: str
    operation: str
    destination: str
    maximum_class: DataClass
    maximum_bytes: int


REGISTRY = {
    "catalog-read": Integration("fetcher", "read", "catalog-provider",
                                DataClass.PUBLIC, 8192),
    "model-summary": Integration("agent", "summarize", "approved-model",
                                 DataClass.INTERNAL, 16384),
}


@dataclass(frozen=True)
class Request:
    workload: str
    integration: str
    operation: str
    destination: str
    classification: DataClass
    size_bytes: int
    tenant: str
    authorized_tenant: str
    authorized: bool


def egress_allowed(request: Request, *, ingress=INGRESS, egress=EGRESS) -> bool:
    # Inputs here represent independently verified policy facts. They are
    # NOT fields that can be trusted directly from a request or model.
    policy = REGISTRY.get(request.integration)
    if policy is None or request.authorized is not True:
        return False
    if not request.tenant or request.tenant != request.authorized_tenant:
        return False
    if not isinstance(request.classification, DataClass):
        return False
    if type(request.size_bytes) is not int:
        return False
    return (
        flow_allowed(Flow(request.workload, "egress", 8443), ingress, egress)
        and request.workload == policy.workload
        and request.operation == policy.operation
        and request.destination == policy.destination
        and request.classification <= policy.maximum_class
        and 0 <= request.size_bytes <= policy.maximum_bytes
    )


class BoundaryTests(unittest.TestCase):
    def setUp(self):
        self.flow = Flow("api", "db", 5432)
        self.req = Request("agent", "model-summary", "summarize",
                           "approved-model", DataClass.INTERNAL, 1024,
                           "tenant-a", "tenant-a", True)

    def test_edge_api(self):
        self.assertTrue(flow_allowed(Flow("edge", "api", 8443)))

    def test_app_db(self):
        self.assertTrue(flow_allowed(self.flow))

    def test_worker_queue(self):
        self.assertTrue(flow_allowed(Flow("worker", "queue", 5671)))

    def test_public_database_denied(self):
        self.assertFalse(flow_allowed(Flow("public", "db", 5432)))

    def test_edge_database_denied(self):
        self.assertFalse(flow_allowed(Flow("edge", "db", 5432)))

    def test_agent_database_denied(self):
        self.assertFalse(flow_allowed(Flow("agent", "db", 5432)))

    def test_fetcher_metadata_denied(self):
        self.assertFalse(flow_allowed(Flow("fetcher", "metadata", 80)))

    def test_agent_tool_gateway(self):
        self.assertTrue(flow_allowed(Flow("agent", "tool-gateway", 8443)))

    def test_wrong_port_denied(self):
        self.assertFalse(flow_allowed(replace(self.flow, port=5433)))

    def test_wrong_protocol_denied(self):
        self.assertFalse(flow_allowed(replace(self.flow, protocol="udp")))

    def test_missing_ingress_denies(self):
        self.assertFalse(flow_allowed(self.flow, ingress=INGRESS-{self.flow}))

    def test_missing_egress_denies(self):
        self.assertFalse(flow_allowed(self.flow, egress=EGRESS-{self.flow}))

    def test_reverse_initiation_denied(self):
        self.assertFalse(flow_allowed(Flow("db", "api", 8443)))

    def test_direct_admin_denied(self):
        self.assertFalse(flow_allowed(Flow("api", "admin-service", 8443)))

    def test_broker_admin(self):
        self.assertTrue(flow_allowed(Flow("admin-broker", "admin-service", 8443)))

    def test_unknown_workload_denied(self):
        self.assertFalse(flow_allowed(Flow("unknown", "api", 8443)))

    def test_approved_model_request(self):
        self.assertTrue(egress_allowed(self.req))

    def test_registered_catalog(self):
        self.assertTrue(egress_allowed(Request(
            "fetcher", "catalog-read", "read", "catalog-provider",
            DataClass.PUBLIC, 100, "tenant-a", "tenant-a", True)))

    def test_unknown_integration(self):
        self.assertFalse(egress_allowed(replace(self.req, integration="unknown")))

    def test_wrong_destination(self):
        self.assertFalse(egress_allowed(replace(self.req, destination="other-provider")))

    def test_wrong_operation(self):
        self.assertFalse(egress_allowed(replace(self.req, operation="export")))

    def test_wrong_identity(self):
        self.assertFalse(egress_allowed(replace(self.req, workload="fetcher")))

    def test_unauthorized(self):
        self.assertFalse(egress_allowed(replace(self.req, authorized=False)))

    def test_cross_tenant(self):
        self.assertFalse(egress_allowed(replace(self.req, authorized_tenant="tenant-b")))

    def test_empty_tenant(self):
        self.assertFalse(egress_allowed(replace(self.req, tenant="", authorized_tenant="")))

    def test_confidential_denied(self):
        self.assertFalse(egress_allowed(replace(self.req, classification=DataClass.CONFIDENTIAL)))

    def test_restricted_denied(self):
        self.assertFalse(egress_allowed(replace(self.req, classification=DataClass.RESTRICTED)))

    def test_unknown_class_denied(self):
        self.assertFalse(egress_allowed(replace(self.req, classification=-1)))

    def test_oversized_denied(self):
        self.assertFalse(egress_allowed(replace(self.req, size_bytes=16385)))

    def test_size_limit_inclusive(self):
        self.assertTrue(egress_allowed(replace(self.req, size_bytes=16384)))

    def test_negative_size_denied(self):
        self.assertFalse(egress_allowed(replace(self.req, size_bytes=-1)))

    def test_boolean_size_denied(self):
        self.assertFalse(egress_allowed(replace(self.req, size_bytes=True)))


    def test_owner_policy_mismatches(self):
        self.assertFalse(flow_allowed(Flow("api","admin-service",8443)))
        self.assertFalse(flow_allowed(Flow("worker","admin-service",8443)))

    def test_egress_broker_requires_network_flow(self):
        f=Flow("agent","egress",8443)
        self.assertFalse(egress_allowed(self.req,ingress=INGRESS-{f}))
        self.assertFalse(egress_allowed(self.req,egress=EGRESS-{f}))


if __name__ == "__main__":
    unittest.main(verbosity=2)
