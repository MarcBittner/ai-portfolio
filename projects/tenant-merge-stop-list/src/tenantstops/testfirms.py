"""Thirty made-up companies to count the finder's faults on.

Each link is first written into the list of what must stop, with the account whose move stops it, and
only then into the exports. The finder gets the exports alone. This module never imports the finder."""

import random
from datetime import datetime, timedelta

from tenantstops.exports import GITHUB_IP, OFFICE_EGRESS, TODAY, Exports, gid

WORKING = range(1, 23)
HELD_BACK = range(23, 31)
QUARTERLY = {7, 26}

KINDS = {
    "web": "Microsoft.Web/sites", "store": "Microsoft.Storage/storageAccounts", "vault": "Microsoft.KeyVault/vaults",
    "sql": "Microsoft.Sql/servers", "cluster": "Microsoft.ContainerService/managedClusters",
}
ROLE = {"web": "Website Contributor", "store": "Storage Blob Data Reader", "vault": "Key Vault Secrets User",
        "sql": "SQL DB Contributor", "cluster": "Azure Kubernetes Service RBAC Writer"}


def company(seed: int) -> tuple[list[dict], dict]:
    rnd = random.Random(seed)
    name = f"firm{seed}"
    x = Exports(name)
    x.account("main", "Main", main=True)
    old = [f"acct{i}" for i in range(1, rnd.randint(2, 5) + 1)]
    have: dict[str, list[tuple[str, str]]] = {a: [] for a in old}
    for a in old:
        x.account(a, a.title())
        kinds = ["web", "web", "store"] + rnd.sample(["store", "vault", "sql", "cluster"], rnd.randint(1, 3))
        for n, kind in enumerate(kinds):
            key = f"{a}-{kind}{n}"
            runs = kind in ("web", "cluster")
            x.resource(a, key, KINDS[kind], f"{a} {kind} {n}", f"Owner {n}, {a}", runs=runs,
                       identity="SystemAssigned" if runs else "",
                       matters=rnd.choice(["campers", "money", "staff"]))
            have[a].append((key, kind))
    truth: list[dict] = []

    def covered(account: str, kind: str, key: str, scope: str) -> list[str]:
        return [key] if scope == "resource" else [k for k, t in have[account] if t == kind]

    def note(account: str, caller: str, keys: list[str], outside: bool) -> None:
        for key in keys:
            row = {"account": account, "caller": caller.lower(), "opens": key, "outside": outside}
            if row not in truth:
                truth.append(row)

    def target(account: str) -> tuple[str, str]:
        return rnd.choice(have[account])

    def runner(account: str) -> str:
        return rnd.choice([k for k, t in have[account] if t in ("web", "cluster")])

    def ip(key: str) -> str:
        return x.res(key)["properties"]["outboundIpAddresses"]

    def habit() -> str:
        return rnd.choice(["constant", "nightly", "monthly"])

    for a in old:
        for key, kind in have[a]:
            if kind == "cluster":
                note(a, x.res(key)["id"], [key], False)

    for _ in range(rnd.randint(3, 7)):  # a program and what it opens in its own account
        a = rnd.choice(old)
        source, (key, kind), scope = runner(a), target(a), rnd.choice(["resource", "resource", "group"])
        note(a, gid(name, "miapp", a, source), covered(a, kind, key, scope), False)
        pid = x.res(source)["identity"]["principalId"]
        x.grant(pid, "ServicePrincipal", ROLE[kind], key, scope=scope, shout=rnd.random() < 0.3)
        x.every(pid, habit(), account=a, ip=ip(source))

    for i in range(rnd.randint(2, 8)):  # a program that opens something in another account
        home, a = rnd.sample(old, 2)
        source, (key, kind), scope = runner(home), target(a), rnd.choice(["resource", "resource", "subscription"])
        display = rnd.choice(["sync", "loader", f"job-{i}"])  # names repeat on purpose
        app = x.app(f"{home}/{display}/{i}", home, display)
        note(a, app["appId"], covered(a, kind, key, scope), True)
        pid = x.service_principal(app, a)
        x.grant(pid, "ServicePrincipal", ROLE[kind], key, scope=scope, shout=rnd.random() < 0.3)
        x.every(pid, habit(), account=a, ip=ip(source))

    for a in old:  # releases from GitHub
        if rnd.random() < 0.5:
            site = rnd.choice([k for k, t in have[a] if t == "web"])
            repo = f"{name}/{site}"
            app = x.app(f"{a}/release-{site}", a, f"release-{site}", federated=[f"repo:{repo}:environment:prod"])
            note(a, app["appId"], [site], True)
            x.repo(repo, deploys=site)
            pid = x.service_principal(app, a)
            x.grant(pid, "ServicePrincipal", "Website Contributor", site)
            x.every(pid, "release", account=a, ip=GITHUB_IP)

    for n in range(rnd.randint(1, 3)):  # people, sometimes through a group inside a group
        a = rnd.choice(old)
        key, _kind = target(a)
        uid = x.user("main", f"{name}-u{n}", f"Person {n}")
        inner = x.group(a, f"inner{n}", f"Inner {n}", [uid])
        outer = x.group(a, f"outer{n}", f"Team {n}", [inner]) if rnd.random() < 0.5 else inner
        note(a, outer, [key], False)
        x.grant(outer, "Group", "Reader", key)
        x.signin(uid, TODAY - timedelta(days=3), account=a, ip="203.0.113.77", user=True)

    if rnd.random() < 0.4:  # a machine that is in no list
        a = rnd.choice(old)
        store = next(k for k, t in have[a] if t == "store")
        app = x.app(f"{a}/office-export", a, "office-export")
        note(a, app["appId"], [store], True)
        pid = x.service_principal(app, a)
        x.grant(pid, "ServicePrincipal", ROLE["store"], store)
        x.office(a)
        x.endpoint(a, store, "10.20.4.5")
        when = datetime(2027, 1, 1, 6, 0)
        x.signin(pid, when, account=a, ip=OFFICE_EGRESS, agent="export/1.0 (OLD-SRV)", resource="Azure Storage")
        x.flow(a, when + timedelta(seconds=3), "10.40.8.9", "10.20.4.5")

    # what looks like use and is not
    a = rnd.choice(old)
    key, kind = target(a)
    x.grant(gid(name, "gone"), "ServicePrincipal", "Contributor", key)
    x.flow(a, TODAY - timedelta(days=2), "192.0.2.201", "10.20.4.5", state="D")
    expired = x.app(f"{a}/expired", a, "sync", secret_ends="2026-02-01")
    pid = x.service_principal(expired, a)
    x.grant(pid, "ServicePrincipal", ROLE[kind], key)
    x.signin(pid, TODAY - timedelta(days=5), account=a, ip="198.51.100.250", error=7000222)
    site = next(k for k, t in have[a] if t == "web")
    x.repo(f"{name}/old-{a}", archived=True)
    gone = x.app(f"{a}/old-release", a, "old-release", federated=[f"repo:{name}/old-{a}:environment:prod"])
    x.grant(x.service_principal(gone, a), "ServicePrincipal", "Website Contributor", site)

    if seed in QUARTERLY:  # real use, but its last sign-in is older than the list reaches
        home, a = rnd.sample(old, 2)
        key, kind = target(a)
        app = x.app(f"{home}/quarterly", home, "quarterly-report")
        note(a, app["appId"], [key], True)
        pid = x.service_principal(app, a)
        x.grant(pid, "ServicePrincipal", ROLE[kind], key)
        x.signin(pid, TODAY - timedelta(days=75), account=a, ip=ip(runner(home)))
        for row in truth:
            if row["caller"] == app["appId"] and row["opens"] == key:
                row["quarterly"] = True

    return truth, x.dump()
