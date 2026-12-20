from __future__ import annotations

import ipaddress


def check_org(org: dict) -> list[dict]:
    out: list[dict] = []
    accounts = {a["id"]: a for a in org.get("accounts", [])}
    vpcs = [(a["name"], v) for a in accounts.values() for v in a.get("vpcs", [])]

    def add(sev: str, kind: str, msg: str) -> None:
        out.append({"severity": sev, "kind": kind, "message": msg})

    for i, (an, v) in enumerate(vpcs):
        for bn, w in vpcs[i + 1:]:
            if ipaddress.ip_network(v["cidr"]).overlaps(ipaddress.ip_network(w["cidr"])):
                add("high", "cidr-overlap", f"{an}/{v['name']} {v['cidr']} overlaps {bn}/{w['name']} {w['cidr']}: they cannot be peered or joined to one transit gateway")
    linked = set()
    for link in org.get("links", []):
        linked.add(frozenset((link["a"], link["b"])))
    for link in org.get("links", []):
        a, b = link["a"], link["b"]
        if not link.get("routes_a") or not link.get("routes_b"):
            add("high", "missing-route", f"{a} <-> {b} is connected but one side has no route back, so traffic is one-way")
    for need in org.get("must_reach", []):
        if frozenset((need["from"], need["to"])) not in linked:
            add("high", "no-path", f"{need['from']} must reach {need['to']} ({need['why']}) but no link exists")
    for role in org.get("roles", []):
        t = role.get("trusts", "")
        rn = f"{role['account']}:{role['name']}"
        if t == "*":
            add("high", "trust", f"{rn} trusts any principal")
        elif t.startswith("account:") and not role.get("external_id") and role.get("third_party"):
            add("high", "trust", f"{rn} is assumable by a third party with no ExternalId (confused deputy)")
        elif t.startswith("account:") and t.split(":")[1] not in accounts:
            add("medium", "trust", f"{rn} trusts account {t.split(':')[1]} which is not in the organization")
        if role.get("admin") and role["account"] != org.get("security_account"):
            add("medium", "trust", f"{rn} has AdministratorAccess outside the security account")
    for a in accounts.values():
        if not a.get("scp_attached", True):
            add("medium", "scp", f"Account {a['name']} has no service control policy attached")
    out.sort(key=lambda f: {"high": 0, "medium": 1, "low": 2}[f["severity"]])
    return out
