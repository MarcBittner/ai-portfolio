"""Synthetic multi-source telemetry with seeded attack incidents and benign look-alikes ("decoys").

The generator also writes the answer key (`truth`, `decoy` columns). Rules may not read those columns.
"""

import random
import sqlite3
from dataclasses import dataclass, field

DAY = 86400
COLUMNS = ("id", "ts", "source", "actor", "ip", "asn", "tenant", "action", "outcome", "bytes", "role", "target",
           "payload", "truth", "decoy")
SOURCES = ("auth", "api_gw", "cloudtrail", "k8s_audit", "pg_audit")

THREATS = {
    "credential_stuffing": {
        "title": "Credential stuffing against the customer portal sign-in",
        "text": "Many failed sign-ins from one address against many different accounts in a few minutes.",
        "source": "auth", "keywords": ("credential", "stuffing", "password", "sign-in", "login", "brute", "failed")},
    "service_key_exfil": {
        "title": "Leaked service key pulling regulated study data",
        "text": "A leaked service_role API key reads large volumes of table data through the REST API from a hosting network.",
        "source": "api_gw", "keywords": ("service_role", "key", "leaked", "rest", "exfiltration", "api", "table")},
    "iam_priv_esc": {
        "title": "CI identity privilege escalation in the cloud account",
        "text": "A CI identity attaches an admin policy or mints a new access key in the cloud account.",
        "source": "cloudtrail", "keywords": ("iam", "privilege", "policy", "access", "escalation", "cloud", "admin")},
    "k8s_secret_theft": {
        "title": "Pod exec and secret reads by a workload identity",
        "text": "A workload service account opens a shell in pods and reads cluster secrets.",
        "source": "k8s_audit", "keywords": ("kubernetes", "pod", "exec", "secret", "cluster", "service", "account")},
    "signup_abuse": {
        "title": "Automated free-tier signups",
        "text": "Bursts of account creations from a single address, used to farm free projects for mining or spam.",
        "source": "auth", "keywords": ("signup", "sign-up", "abuse", "free", "mining", "spam", "accounts")},
    "pg_copy_exfil": {
        "title": "Bulk dump of regulated records by a privileged role",
        "text": "A superuser role runs COPY to a program or to stdout on the user table.",
        "source": "pg_audit", "keywords": ("postgres", "copy", "dump", "database", "superuser", "bulk", "pg")},
}


@dataclass
class Replay:
    seed: int
    con: sqlite3.Connection
    meta: dict[int, tuple[str, str]] = field(default_factory=dict)
    incidents: dict[str, dict] = field(default_factory=dict)
    decoys: dict[str, int] = field(default_factory=dict)
    total: int = 0


class _Gen:
    def __init__(self, seed: int):
        self.rng = random.Random(seed)
        self.rows: list[tuple] = []

    def ip(self, kind: str) -> tuple[str, str]:
        r = self.rng
        base = {"residential": (r.randint(24, 98), r.randint(0, 255)), "hosting": (185, r.randint(0, 255)),
                "vpn": (45, r.randint(0, 255)), "tor": (171, r.randint(0, 255)),
                "education": (r.randint(129, 140), r.randint(0, 255)), "corp": (10, 20),
                "cloud_internal": (172, 16), "cluster_internal": (10, 244)}[kind]
        return f"{base[0]}.{base[1]}.{r.randint(0, 255)}.{r.randint(1, 254)}", kind

    def add(self, ts, source, actor, ipasn, action, outcome="success", nbytes=0, role="", target="", tenant="",
            truth="", decoy=""):
        ip, asn = ipasn
        self.rows.append((len(self.rows), int(ts) % DAY, source, actor, ip, asn, tenant, action, outcome, nbytes, role,
                          target, f"payload-of-{actor}" if source == "api_gw" else "", truth, decoy))

    def burst(self, start, span, n):
        return sorted(start + self.rng.random() * span for _ in range(n))


def _background(g: _Gen):
    r = g.rng
    users = [f"user{n}@example.test" for n in range(80)]
    for _ in range(1400):
        ts, u = r.random() * DAY, r.choice(users)
        ip = g.ip("residential")
        x = r.random()
        if x < 0.85:
            g.add(ts, "auth", u, ip, "login", "success")
        elif x < 0.97:
            g.add(ts, "auth", u, ip, "login", "failure")
        else:
            g.add(ts, "auth", f"new{r.randint(0, 9999)}@example.test", ip, "signup", "success")
    for _ in range(1200):
        role = r.choice(("anon", "authenticated", "authenticated"))
        g.add(r.random() * DAY, "api_gw", f"t{r.randint(1, 40):03d}-app", g.ip(r.choice(("residential", "cloud_internal"))),
              r.choice(("rest_select", "rest_insert", "auth_token")), nbytes=r.randint(500, 20000), role=role,
              tenant=f"t{r.randint(1, 40):03d}")
    for _ in range(40):
        g.add(r.random() * DAY, "api_gw", "edge-fn-worker", g.ip("cloud_internal"), "rest_select",
              nbytes=r.randint(1000, 5000), role="service_role", tenant=f"t{r.randint(1, 40):03d}")
    for _ in range(500):
        who = r.choice(("ci", "infra_admin", "app"))
        g.add(r.random() * DAY, "cloudtrail", f"{who}-{r.randint(1, 5)}", g.ip("corp" if who == "infra_admin" else "cloud_internal"),
              r.choice(("DescribeInstances", "GetObject", "ListBuckets", "AssumeRole")), role=who)
    for _ in range(300):
        g.add(r.random() * DAY, "k8s_audit", f"sa:ctrl-{r.randint(1, 6)}", g.ip("cluster_internal"),
              r.choice(("pods/get", "pods/list", "pods/watch")), role="controller", target=f"ns/app{r.randint(1, 8)}")
    for _ in range(400):
        g.add(r.random() * DAY, "pg_audit", f"app{r.randint(1, 6)}", g.ip("cloud_internal"),
              r.choice(("select", "insert", "update")), nbytes=r.randint(100, 9000), role="app",
              target=r.choice(("public.todos", "public.orders", "public.profiles")))


def _incident_times(g: _Gen, n: int) -> list[float]:
    return [g.rng.random() * (DAY - 4000) + 1000 for _ in range(n)]


def _credential_stuffing(g: _Gen):
    r = g.rng
    for i, t0 in enumerate(_incident_times(g, 3)):
        ip = g.ip(r.choice(("hosting", "vpn")))
        for t in g.burst(t0, 300, r.randint(45, 70)):
            g.add(t, "auth", f"user{r.randint(0, 79)}@example.test", ip, "login", "failure", truth=f"credential_stuffing-{i}")
    ip = g.ip("hosting")
    for t in g.burst(r.random() * 40000 + 1000, 21600, 12):
        g.add(t, "auth", f"user{r.randint(0, 79)}@example.test", ip, "login", "failure", truth="credential_stuffing-slow")
    for _i, t0 in enumerate(_incident_times(g, 2)):
        ip = g.ip("corp")
        for t in g.burst(t0, 600, r.randint(25, 40)):
            g.add(t, "auth", f"user{r.randint(0, 79)}@example.test", ip, "login", "failure", decoy="corp-sso-nat")
    for _i, t0 in enumerate(_incident_times(g, 4)):
        ip, u = g.ip("residential"), f"user{r.randint(0, 79)}@example.test"
        for t in g.burst(t0, 120, r.randint(6, 9)):
            g.add(t, "auth", u, ip, "login", "failure", decoy="forgotten-password")


def _service_key_exfil(g: _Gen):
    r = g.rng
    for i, t0 in enumerate(_incident_times(g, 3)):
        ip, tenant = g.ip(r.choice(("hosting", "tor"))), f"t{r.randint(1, 40):03d}"
        for t in g.burst(t0, 300, r.randint(30, 45)):
            g.add(t, "api_gw", "service-key", ip, "rest_select", nbytes=r.randint(2_000_000, 6_000_000),
                  role="service_role", tenant=tenant, truth=f"service_key_exfil-{i}")
    for _i, t0 in enumerate(_incident_times(g, 2)):
        ip = g.ip("corp")
        for t in g.burst(t0, 600, r.randint(40, 60)):
            g.add(t, "api_gw", "nightly-backup", ip, "rest_select", nbytes=r.randint(2_000_000, 5_000_000),
                  role="service_role", tenant=f"t{r.randint(1, 40):03d}", decoy="backup-job")
    for _i, t0 in enumerate(_incident_times(g, 2)):
        ip = g.ip("cloud_internal")
        for t in g.burst(t0, 500, r.randint(25, 40)):
            g.add(t, "api_gw", "edge-fn-worker", ip, "rest_select", nbytes=r.randint(1000, 5000), role="service_role",
                  tenant=f"t{r.randint(1, 40):03d}", decoy="edge-function-burst")


def _iam_priv_esc(g: _Gen):
    r = g.rng
    for i, t0 in enumerate(_incident_times(g, 3)):
        ip, who = g.ip(r.choice(("hosting", "vpn"))), f"ci-deploy-{i}"
        for t, a in zip(g.burst(t0, 120, 3), ("AttachUserPolicy", "CreateAccessKey", "PutUserPolicy"), strict=True):
            g.add(t, "cloudtrail", who, ip, a, role="ci", target="AdministratorAccess", truth=f"iam_priv_esc-{i}")
    for _i, t0 in enumerate(_incident_times(g, 2)):
        ip = g.ip("corp")
        for t in g.burst(t0, 60, 3):
            g.add(t, "cloudtrail", "terraform-admin", ip, r.choice(("AttachUserPolicy", "PutUserPolicy")),
                  role="infra_admin", target="ReadOnlyAccess", decoy="terraform-apply")
    for i, t0 in enumerate(_incident_times(g, 2)):
        g.add(t0, "cloudtrail", f"sec-oncall-{i}", g.ip("corp"), "CreateAccessKey", role="infra_admin",
              decoy="key-rotation")


def _k8s_secret_theft(g: _Gen):
    r = g.rng
    for i, t0 in enumerate(_incident_times(g, 3)):
        ip, who = g.ip("cluster_internal"), f"sa:default-{i}"
        ts = g.burst(t0, 180, 7)
        for t, a in zip(ts, ["exec"] + ["secrets/get"] * 6, strict=True):
            g.add(t, "k8s_audit", who, ip, a, role="serviceaccount", target="ns/payments", truth=f"k8s_secret_theft-{i}")
    for i, t0 in enumerate(_incident_times(g, 2)):
        ip = g.ip("corp")
        for t in g.burst(t0, 600, r.randint(3, 5)):
            g.add(t, "k8s_audit", f"sre-{i}", ip, "exec", role="human_sre", target=f"ns/app{r.randint(1, 8)}",
                  decoy="oncall-debugging")
    for _i, t0 in enumerate(_incident_times(g, 2)):
        ip = g.ip("cluster_internal")
        for t in g.burst(t0, 600, r.randint(20, 40)):
            g.add(t, "k8s_audit", "sa:external-secrets", ip, "secrets/get", role="controller",
                  target=f"ns/app{r.randint(1, 8)}", decoy="secret-sync-controller")


def _signup_abuse(g: _Gen):
    r = g.rng
    for i, t0 in enumerate(_incident_times(g, 3)):
        ip = g.ip(r.choice(("hosting", "vpn")))
        for t in g.burst(t0, 600, r.randint(25, 40)):
            g.add(t, "auth", f"mx{r.randint(0, 99999)}@mailbox.invalid", ip, "signup", truth=f"signup_abuse-{i}")
    for _i, t0 in enumerate(_incident_times(g, 2)):
        ip = g.ip("education")
        for t in g.burst(t0, 900, r.randint(22, 30)):
            g.add(t, "auth", f"student{r.randint(0, 9999)}@campus.example", ip, "signup", decoy="university-workshop")
    t0 = r.random() * (DAY - 8000) + 1000
    for t in g.burst(t0, 3600, 150):
        g.add(t, "auth", f"launch{r.randint(0, 99999)}@example.test", g.ip("residential"), "signup",
              decoy="launch-day-spike")


def _pg_copy_exfil(g: _Gen):
    r = g.rng
    for i, t0 in enumerate(_incident_times(g, 3)):
        ip = g.ip(r.choice(("hosting", "vpn")))
        for t in g.burst(t0, 120, 2):
            g.add(t, "pg_audit", "postgres", ip, r.choice(("copy_to_program", "copy_to_stdout")),
                  nbytes=r.randint(200_000_000, 900_000_000), role="superuser", target="auth.users",
                  truth=f"pg_copy_exfil-{i}")
    for _i, t0 in enumerate(_incident_times(g, 2)):
        for t in g.burst(t0, 300, 4):
            g.add(t, "pg_audit", "pgbackrest", g.ip("cluster_internal"), "copy_to_stdout",
                  nbytes=r.randint(500_000_000, 900_000_000), role="backup", target="auth.users", decoy="backup")
    for _i, t0 in enumerate(_incident_times(g, 2)):
        g.add(t0, "pg_audit", "migrate", g.ip("cloud_internal"), "copy_to_stdout", nbytes=r.randint(1000, 90_000),
              role="migration", target="public.todos", decoy="schema-migration")


def generate(seed: int) -> Replay:
    g = _Gen(seed)
    _background(g)
    for fn in (_credential_stuffing, _service_key_exfil, _iam_priv_esc, _k8s_secret_theft, _signup_abuse, _pg_copy_exfil):
        fn(g)
    rows = [(i, *row[1:]) for i, row in enumerate(sorted(g.rows, key=lambda x: x[1]))]
    con = sqlite3.connect(":memory:", check_same_thread=False)
    con.execute(f"CREATE TABLE events ({', '.join(COLUMNS)})")
    con.executemany(f"INSERT INTO events VALUES ({','.join('?' * len(COLUMNS))})", rows)
    con.execute("CREATE INDEX ix_src ON events(source)")
    rp = Replay(seed=seed, con=con, total=len(rows))
    for row in rows:
        rp.meta[row[0]] = (row[13], row[14])
        if row[13]:
            inc = rp.incidents.setdefault(row[13], {"id": row[13], "threat": row[13].rsplit("-", 1)[0], "start": row[1],
                                                     "events": 0})
            inc["start"] = min(inc["start"], row[1])
            inc["events"] += 1
        if row[14]:
            rp.decoys[row[14]] = rp.decoys.get(row[14], 0) + 1
    return rp


_CACHE: dict[int, Replay] = {}


def replay(seed: int) -> Replay:
    if seed not in _CACHE:
        _CACHE[seed] = generate(seed)
    return _CACHE[seed]
