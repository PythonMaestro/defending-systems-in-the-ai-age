"""Isolated WSGI + SQLite teaching adapter. No listening socket.
Fixture credentials are intentionally not real authentication.
Run: python HarborDesk_Chapter05_API_Lab_v0.1.py
"""
import io
import json
import re
import sqlite3
import unittest
from collections import defaultdict
from http import HTTPStatus
from urllib.parse import parse_qs, urlencode
from wsgiref.util import setup_testing_defaults

IDENTIFIER = re.compile(r"[a-z0-9-]{1,32}", re.ASCII)

class API:
    def __init__(self, clock):
        self.clock = clock
        self.db = sqlite3.connect(":memory:")
        self.db.execute("CREATE TABLE ticket (tenant TEXT, id TEXT, text TEXT, "
                        "internal_note TEXT, PRIMARY KEY(tenant, id))")
        self.db.executemany("INSERT INTO ticket VALUES (?, ?, ?, ?)", [
            ("north", "n-1", "North synthetic ticket", "staff-only N"),
            ("north", "n-2", "Customer's receipt", "staff-only N2"),
            ("south", "s-1", "South synthetic ticket", "staff-only S"),
        ])
        self.db.commit()
        self.sessions = {"fixture-north": ("alice", 100),
                         "fixture-both": ("sam", 100),
                         "fixture-viewer": ("viewer", 100)}
        self.memberships = {("alice", "north"): "support",
                            ("sam", "north"): "support",
                            ("sam", "south"): "reader",
                            ("viewer", "north"): "billing"}
        self.authority_available = True
        self.usage = defaultdict(int)
        self.window = None

    def close(self):
        self.db.close()

    @staticmethod
    def reply(start_response, status, body, extra=()):
        payload = json.dumps(body, ensure_ascii=True).encode("utf-8")
        start_response(f"{status} {HTTPStatus(status).phrase}", [
            ("Content-Type", "application/json"),
            ("Content-Length", str(len(payload))),
            ("Cache-Control", "no-store"),
            ("X-Content-Type-Options", "nosniff"),
            *extra,
        ])
        return [payload]

    def __call__(self, environ, start_response):
        def respond(status, body, extra=()):
            return self.reply(start_response, status, body, extra)
        def error(status, message, extra=()):
            return respond(status, {"error": message}, extra)

        path = environ.get("PATH_INFO", "")
        if path == "/tickets":
            ticket_id = None
        elif path.startswith("/tickets/") and IDENTIFIER.fullmatch(path[9:]):
            ticket_id = path[9:]
        else:
            return error(404, "not found")
        if environ.get("REQUEST_METHOD") != "GET":
            return error(405, "method not allowed", (("Allow", "GET"),))

        # Fixture-only identity lookup; production must verify credentials.
        if not self.authority_available:
            return error(503, "service unavailable")
        auth = environ.get("HTTP_AUTHORIZATION", "")
        session = self.sessions.get(auth.removeprefix("Bearer ")) if auth.startswith("Bearer ") else None
        now = self.clock()
        if session is None or now >= session[1]:
            return error(401, "authentication required", (("WWW-Authenticate", "Bearer"),))
        user = session[0]

        # Local, single-thread teaching budget: 5 authenticated requests per
        # principal per 10-second fixed window, independent of selected tenant.
        window = now // 10
        if window != self.window:
            self.usage.clear()
            self.window = window
        if self.usage[user] >= 5:
            return error(429, "request limit reached",
                         (("Retry-After", str(10 - now % 10)),))
        self.usage[user] += 1

        raw = environ.get("QUERY_STRING", "")
        if len(raw) > 512:
            return error(400, "invalid request")
        try:
            params = parse_qs(raw, keep_blank_values=True,
                              strict_parsing=True, max_num_fields=3,
                              encoding="utf-8", errors="strict")
        except (ValueError, UnicodeError):
            return error(400, "invalid request")
        allowed = {"tenant"} if ticket_id is not None else {"tenant", "q", "limit"}
        if set(params) - allowed or any(len(v) != 1 for v in params.values()):
            return error(400, "invalid request")
        tenant = params.get("tenant", [""])[0]
        if not IDENTIFIER.fullmatch(tenant):
            return error(400, "invalid request")
        if ticket_id is None:
            term = params.get("q", [""])[0]
            limit_text = params.get("limit", ["10"])[0]
            if (len(term) > 80 or not re.fullmatch(r"[0-9]{1,2}", limit_text)
                    or not 1 <= int(limit_text) <= 25):
                return error(400, "invalid request")
            limit = int(limit_text)

        role = self.memberships.get((user, tenant))
        if role not in {"support", "reader"}:
            return error(404, "not found")

        try:
            if ticket_id is not None:
                row = self.db.execute(
                    "SELECT id, text FROM ticket WHERE tenant = ? AND id = ?",
                    (tenant, ticket_id),
                ).fetchone()
                if row is None:
                    return error(404, "not found")
                return respond(200, {"id": row[0], "text": row[1]})
            rows = self.db.execute(
                "SELECT id, text FROM ticket WHERE tenant = ? "
                "AND instr(text, ?) > 0 ORDER BY id LIMIT ?",
                (tenant, term, limit),
            ).fetchall()
            return respond(200, {"items": [{"id": r[0], "text": r[1]} for r in rows]})
        except sqlite3.Error:
            return error(503, "service unavailable")

class APITests(unittest.TestCase):
    def setUp(self):
        self.now = 10
        self.api = API(lambda: self.now)
        self.addCleanup(self.api.close)

    def request(self, path="/tickets", query="tenant=north",
                token="fixture-north", method="GET"):
        env = {}
        setup_testing_defaults(env)
        env.update(PATH_INFO=path, QUERY_STRING=query, REQUEST_METHOD=method,
                   **{"wsgi.input": io.BytesIO()})
        if token is not None:
            env["HTTP_AUTHORIZATION"] = "Bearer " + token
        result = {}
        def start(status, headers):
            result["status"] = int(status.split()[0])
            result["headers"] = dict(headers)
        body = b"".join(self.api(env, start))
        return result["status"], json.loads(body), result["headers"]

    def test_API_001_list_is_tenant_scoped(self):
        status, body, _ = self.request()
        self.assertEqual(status, 200)
        self.assertEqual([x["id"] for x in body["items"]], ["n-1", "n-2"])

    def test_API_001_detail_authorized(self):
        self.assertEqual(self.request("/tickets/n-1")[:2],
                         (200, {"id": "n-1", "text": "North synthetic ticket"}))

    def test_API_001_cross_tenant_and_missing_are_same(self):
        self.assertEqual(self.request("/tickets/s-1")[:2],
                         self.request("/tickets/missing")[:2])
        self.assertEqual(self.request("/tickets/s-1")[0], 404)

    def test_API_001_selected_tenant_not_authority(self):
        self.assertEqual(self.request(query="tenant=south")[0], 404)

    def test_API_001_multi_membership_south(self):
        self.assertEqual(self.request(query="tenant=south", token="fixture-both")[1],
                         {"items": [{"id": "s-1", "text": "South synthetic ticket"}]})

    def test_API_001_no_read_entitlement(self):
        self.assertEqual(self.request(token="fixture-viewer")[0], 404)

    def test_API_001_revocation(self):
        self.assertEqual(self.request()[0], 200)
        del self.api.memberships[("alice", "north")]
        self.assertEqual(self.request()[0], 404)

    def test_API_002_missing_identity(self):
        self.assertEqual(self.request(token=None)[0], 401)

    def test_API_002_expiry(self):
        self.now = 100
        self.assertEqual(self.request()[0], 401)

    def test_API_003_unknown_field(self):
        self.assertEqual(self.request(query="tenant=north&role=admin")[0], 400)

    def test_API_003_duplicate_parameter(self):
        self.assertEqual(self.request(query="tenant=north&tenant=south")[0], 400)

    def test_API_003_invalid_limit(self):
        self.assertEqual(self.request(query="tenant=north&limit=26")[0], 400)

    def test_API_003_query_size(self):
        self.assertEqual(self.request(query="tenant=north&q=" + "x"*513)[0], 400)

    def test_API_003_wrong_method(self):
        status, _, headers = self.request(method="POST")
        self.assertEqual((status, headers["Allow"]), (405, "GET"))

    def test_API_004_literal_apostrophe_search(self):
        query = urlencode({"tenant": "north", "q": "Customer's"})
        self.assertEqual(self.request(query=query)[1],
                         {"items": [{"id": "n-2", "text": "Customer's receipt"}]})

    def test_API_004_sql_metacharacters_are_literal(self):
        query = urlencode({"tenant": "north", "q": "' ; --"})
        self.assertEqual(self.request(query=query)[:2], (200, {"items": []}))

    def test_API_005_fields_and_headers(self):
        status, body, headers = self.request("/tickets/n-1")
        self.assertEqual(status, 200)
        self.assertEqual(set(body), {"id", "text"})
        self.assertEqual(headers["Content-Type"], "application/json")
        self.assertEqual(headers["Cache-Control"], "no-store")
        self.assertEqual(headers["X-Content-Type-Options"], "nosniff")

    def test_API_006_rate_limit_shared_across_tenant_selection(self):
        for i in range(5):
            tenant = "north" if i % 2 == 0 else "south"
            self.assertEqual(self.request(query="tenant="+tenant,
                                          token="fixture-both")[0], 200)
        status, _, headers = self.request(token="fixture-both")
        self.assertEqual((status, headers["Retry-After"]), (429, "10"))
        self.now = 20
        self.assertEqual(self.request(token="fixture-both")[0], 200)

    def test_API_007_authority_unavailable(self):
        self.api.authority_available = False
        self.assertEqual(self.request()[:2], (503, {"error": "service unavailable"}))

    def test_API_007_storage_failure_generic(self):
        self.api.db.execute("DROP TABLE ticket")
        self.assertEqual(self.request()[:2], (503, {"error": "service unavailable"}))

    def test_raw_query_boundary_independent(self):
        for n in (512,513):
            raw="tenant=north&q="+("%E2%82%AC"*55)
            raw += "a"*(n-len(raw))
            self.assertEqual(len(raw), n)
            self.assertEqual(self.request(query=raw)[0],200 if n==512 else 400)

    def test_search_length_boundary(self):
        for n,status in ((80,200),(81,400)):
            self.assertEqual(self.request(query="tenant=north&q="+"a"*n)[0],status)

    def test_tenant_format_independent(self):
        self.api.memberships[("alice","North!")] = "reader"
        self.assertEqual(self.request(query="tenant=North!")[0],400)

    def test_limit_boundaries(self):
        for value,status in ((0,400),(1,200),(25,200),(26,400)):
            self.assertEqual(self.request(query=f"tenant=north&limit={value}")[0],status)


if __name__ == "__main__":
    unittest.main(verbosity=2)
