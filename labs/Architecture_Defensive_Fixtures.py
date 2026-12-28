"""Offline V4-C supplemental fixtures. All identities and records are synthetic.
Not an OAuth implementation, password verifier, network detector, or KMS.
"""
import unittest
from collections import defaultdict
from threading import Lock
from dataclasses import dataclass

class KeyBudget:
    """Process-local reservation model only; durable global accounting is external."""
    def __init__(self, cap=3):
        self.cap=cap
        self.active=1
        self.counts={1:0}
        self.lock=Lock()
    def reserve(self):
        with self.lock:
            version=self.active
            if self.counts[version]>=self.cap:
                raise PermissionError("key-budget")
            self.counts[version]+=1
            return version
    def rotate(self):
        with self.lock:
            self.active+=1
            self.counts[self.active]=0

def enroll(password, blocked, *, mfa=False):
    """Fixture password policy, not verifier/storage or compromised-list service."""
    return (type(password) is str and (8 if mfa else 15)<=len(password)<=128
            and password not in blocked)

@dataclass(frozen=True)
class Failure:
    producer: str
    event_id: str
    tenant: str
    group: str
    account: str
    tick: int

@dataclass(frozen=True)
class Correlation:
    groups: frozenset
    accounts: frozenset
    quality: tuple

def correlate(events, *, now, window=60, threshold=3):
    """Bounded snapshot. A quality signal means results are provisional."""
    if type(events) is not list or len(events) > 1000:
        return Correlation(frozenset(), frozenset(),
                           ("incomplete-batch",))
    if (type(now) is not int or type(window) is not int
            or type(threshold) is not int or window < 1
            or threshold < 1):
        return Correlation(frozenset(), frozenset(),
                           ("invalid-configuration",))
    candidates = defaultdict(set)
    quality = set()
    for event in events:
        if (type(event) is not Failure
                or type(event.tick) is not int
                or any(type(v) is not str or not 0 < len(v) <= 64
                       for v in (event.producer, event.event_id,
                                 event.tenant, event.group, event.account))):
            quality.add("invalid-record")
            continue
        if event.tick > now:
            quality.add("future-record")
            continue
        if event.tick < now - window:
            continue
        candidates[event.producer, event.event_id].add(event)
    groups = defaultdict(set)
    accounts = defaultdict(set)
    for key, variants in candidates.items():
        if len(variants) != 1:
            quality.add("conflicting-id")
            continue
        event = next(iter(variants))
        groups[event.tenant, event.group].add(event.account)
        accounts[event.tenant, event.account].add(key)
    return Correlation(
        frozenset(k for k, v in groups.items() if len(v) >= threshold),
        frozenset(k for k, v in accounts.items() if len(v) >= threshold),
        tuple(sorted(quality)))

@dataclass(frozen=True)
class Consent:
    issuer: str
    client: str
    user: str
    resource: str
    scopes: frozenset
    active: bool=True

def permit(grant, *, issuer, client, user, resource, scopes):
    """Policy binding only; assumes credential and issuer verification external."""
    return (grant.active is True and (issuer,client,user,resource)==
            (grant.issuer,grant.client,grant.user,grant.resource)
            and type(scopes) is frozenset and bool(scopes)
            and type(grant.scopes) is frozenset and scopes<=grant.scopes)

class Tests(unittest.TestCase):
    def test_budget_and_rotation(self):
        key=KeyBudget()
        self.assertEqual([key.reserve() for _ in range(3)],[1]*3)
        with self.assertRaises(PermissionError): key.reserve()
        key.rotate()
        self.assertEqual(key.reserve(),2)
        self.assertEqual(key.counts,{1:3,2:1})

    def test_reservations_atomic_local(self):
        from concurrent.futures import ThreadPoolExecutor
        key=KeyBudget()
        def reserve(_):
            try: return key.reserve()
            except PermissionError: return None
        with ThreadPoolExecutor(max_workers=5) as pool:
            self.assertEqual(list(pool.map(reserve,range(8))).count(1),3)

    def test_password_enrollment(self):
        self.assertTrue(enroll("fictional long phrase",set()))
        self.assertFalse(enroll("fictional long phrase",{"fictional long phrase"}))
        self.assertFalse(enroll("short",set()))
        self.assertTrue(enroll("a"*64,set()))

    def test_mfa_minimum(self):
        self.assertTrue(enroll("x"*8,set(),mfa=True))
        self.assertFalse(enroll("x"*7,set(),mfa=True))

    def events(self):
        return [Failure("idp",str(i),"north","group-a",str(i),i+50) for i in range(3)]

    def test_distinct_accounts(self):
        result=correlate(self.events(),now=60)
        group,accounts=result.groups,result.accounts
        self.assertEqual(group,{("north","group-a")})
        self.assertFalse(accounts)

    def test_duplicate_delivery(self):
        self.assertEqual(correlate([self.events()[0]]*3,now=60),Correlation(frozenset(),frozenset(),()))

    def test_tenant_isolation(self):
        a=self.events()
        a[-1]=Failure("idp","2","south","group-a","2",52)
        self.assertEqual(correlate(a,now=60),Correlation(frozenset(),frozenset(),()))

    def test_stale_events(self):
        self.assertEqual(correlate(self.events(),now=200),Correlation(frozenset(),frozenset(),()))

    def test_single_account(self):
        e=[Failure("idp",str(i),"north","group-a","one",i+50) for i in range(3)]
        self.assertEqual(correlate(e,now=60),Correlation(frozenset(),frozenset({("north","one")}),()))

    def test_conflict(self):
        e=self.events()
        result=correlate(e+[Failure("idp","0","north","group-a","different",50)],now=60)
        self.assertEqual(result.quality,("conflicting-id",))
        self.assertFalse(result.groups)

    def test_consent_binding(self):
        g=Consent("issuer-a","client-a","user-a","ticket-service",frozenset({"read"}))
        req=dict(issuer="issuer-a",client="client-a",user="user-a",
                 resource="ticket-service",scopes=frozenset({"read"}))
        self.assertTrue(permit(g,**req))
        for field in ("issuer","client","user","resource"):
            self.assertFalse(permit(g,**(req|{field:"different"})))
        self.assertFalse(permit(g,**(req|{"scopes":frozenset({"write"})})))

    def test_revoked_consent(self):
        g=Consent("issuer-a","client-a","user-a","ticket-service",frozenset({"read"}),False)
        self.assertFalse(permit(g,issuer="issuer-a",client="client-a",user="user-a",
                                resource="ticket-service",scopes=frozenset({"read"})))

    def test_conflict_does_not_hide_unrelated_cluster(self):
        e = self.events()
        e += [Failure("other","x","south","b","a",51),
              Failure("other","x","south","b","b",51)]
        result = correlate(e,now=60)
        self.assertEqual(result.groups,{("north","group-a")})
        self.assertEqual(result.quality,("conflicting-id",))
        self.assertEqual(result,correlate(e[::-1],now=60))

    def test_future_and_wrong_tick(self):
        e = self.events()
        e += [Failure("idp","x","north","b","a",61),
              Failure("idp","y","north","b","a",True)]
        result = correlate(e,now=60)
        self.assertEqual(result.groups,{("north","group-a")})
        self.assertEqual(result.quality,("future-record","invalid-record"))

    def test_batch_limit(self):
        e = self.events()[0]
        self.assertEqual(correlate([e]*1001,now=60).quality,
                         ("incomplete-batch",))
        self.assertFalse(correlate([e]*1000,now=60).quality)

    def test_window_edges(self):
        e = [Failure("idp",str(i),"north","g",str(i),0)
             for i in range(3)]
        self.assertTrue(correlate(e,now=60).groups)
        self.assertFalse(correlate(e,now=61).groups)

    def test_invalid_scopes(self):
        g = Consent("i","c","u","r",frozenset({"read"}))
        for scopes in ([], "read", frozenset()):
            self.assertFalse(permit(g,issuer="i",client="c",user="u",
                                    resource="r",scopes=scopes))

if __name__=="__main__":
    unittest.main(verbosity=2)
