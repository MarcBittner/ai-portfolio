"""Synthetic fleet of single-tenant appliance VMs and shared-service hosts in a GovCloud-style account layout.

Seeded: the same seed gives the same fleet. Five problems are planted at seed-dependent places;
`Fleet.key` is the answer key the eval scores against. The fleet carries the state a rollout would
leave behind, so the rollout and the verifier can be tested without a real cloud.
"""

import random
from dataclasses import dataclass, field

FIXED_VERSION = "3.0.14"
OLD_VERSIONS = ["3.0.11", "3.0.12", "3.0.13"]
ACCOUNTS = {"gov-shared-w": "us-gov-west-1", "gov-shared-e": "us-gov-east-1",
            "gov-tenants-a": "us-gov-west-1", "gov-tenants-b": "us-gov-east-1"}
TENANT_ACCOUNT = {"t1": "gov-tenants-a", "t2": "gov-tenants-a", "t3": "gov-tenants-a",
                  "t4": "gov-tenants-b", "t5": "gov-tenants-b", "t6": "gov-tenants-b"}
SHARED_GROUPS = {"edge-gw": 9, "auth": 6, "ingest": 5, "logging": 4}
APPLIANCES_PER_TENANT = 6
ABSENT = 4
EVIDENCE_MAX_AGE_H = 72
CAUSES = ["UNREACHABLE_ACCOUNT", "RESTART_PENDING", "FIPS_DRIFT", "STALE_EVIDENCE", "STALE_TEMPLATE"]


@dataclass
class Host:
    id: str
    kind: str
    account: str
    region: str
    tenant: str | None
    group: str
    version_before: str
    has_component: bool = True
    status: str = "pending"
    running: str = ""
    fips: bool = True
    age_h: int = 1
    restart_pending: bool = False


@dataclass
class Fleet:
    seed: int
    hosts: list[Host]
    stale_templates: set[str]
    key: list[dict] = field(default_factory=list)
    plan: dict = field(default_factory=dict)

    def by_id(self) -> dict[str, Host]:
        return {h.id: h for h in self.hosts}

    @property
    def in_scope(self) -> list[Host]:
        return [h for h in self.hosts if h.has_component]


def _hosts(rng: random.Random) -> list[Host]:
    out: list[Host] = []
    for t, acct in TENANT_ACCOUNT.items():
        for n in range(1, APPLIANCES_PER_TENANT + 1):
            out.append(Host(f"ap-{t}-{n:02d}", "appliance", acct, ACCOUNTS[acct], t, f"appliance-{t}",
                            rng.choice(OLD_VERSIONS)))
    n = 0
    for g, size in SHARED_GROUPS.items():
        for i in range(size):
            n += 1
            acct = ["gov-shared-w", "gov-shared-e"][i % 2]
            out.append(Host(f"sv-{n:02d}", "shared", acct, ACCOUNTS[acct], None, g, rng.choice(OLD_VERSIONS)))
    for h in rng.sample([x for x in out if x.kind == "shared"], ABSENT):
        h.has_component = False
        h.version_before = ""
    return out


def generate(seed: int = 7, problems: bool = True) -> Fleet:
    rng = random.Random(seed)
    hosts = _hosts(rng)
    fl = Fleet(seed, hosts, set())
    if not problems:
        return fl
    pool = [h for h in hosts if h.has_component]
    taken: set[str] = set()

    def pick(cands: list[Host], k: int) -> list[Host]:
        free = [h for h in cands if h.id not in taken]
        chosen = rng.sample(free, k)
        taken.update(h.id for h in chosen)
        return chosen

    acct = rng.choice(list(ACCOUNTS))
    gone = pick([h for h in pool if h.account == acct], 4)
    for h in gone:
        h.status = "timeout"
    fl.key.append({"cause": "UNREACHABLE_ACCOUNT", "attr": "account", "value": acct,
                   "hosts": sorted(h.id for h in gone), "action": "restore_repo_endpoint"})

    def size(g: str) -> int:
        return sum(1 for h in pool if h.group == g)

    grp = rng.choice([g for g in SHARED_GROUPS if size(g) >= 5])
    pend = pick([h for h in pool if h.group == grp], 4)
    for h in pend:
        h.restart_pending = True
    fl.key.append({"cause": "RESTART_PENDING", "attr": "group", "value": grp,
                   "hosts": sorted(h.id for h in pend), "action": "rolling_restart"})

    ten = rng.choice(list(TENANT_ACCOUNT))
    drift = pick([h for h in pool if h.tenant == ten], 3)
    for h in drift:
        h.fips = False
    fl.key.append({"cause": "FIPS_DRIFT", "attr": "tenant", "value": ten,
                   "hosts": sorted(h.id for h in drift), "action": "reapply_fips_config"})

    region = rng.choice(sorted(set(ACCOUNTS.values())))
    stale = pick([h for h in pool if h.region == region], 4)
    for h in stale:
        h.age_h = rng.randint(80, 130)
    fl.key.append({"cause": "STALE_EVIDENCE", "attr": "region", "value": region,
                   "hosts": sorted(h.id for h in stale), "action": "restart_collector"})

    tmpl = rng.choice([g for g in SHARED_GROUPS if g != grp and size(g) >= 4])
    fl.stale_templates.add(tmpl)
    fl.key.append({"cause": "STALE_TEMPLATE", "attr": "template", "value": tmpl,
                   "hosts": sorted(h.id for h in pool if h.group == tmpl), "action": "rebuild_golden_image"})

    retried = pick([h for h in pool if h.account != acct], 2)
    for h in retried:
        h.status = "retried_ok"
    return fl
