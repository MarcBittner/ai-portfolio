"""Three synthetic customers and the mutations the eval uses.

A customer is a plain dict: directory users with a device each, resources behind connector
sites, the IdP group names the access platform actually received, per-resource probes run from
the connector, and 30 days of observed sessions on the existing flat VPN.
"""

from __future__ import annotations

import copy
import random

POSTURE = ("encrypted", "edr", "patched")

CRITERIA = [
    {"id": "preserved", "text": "Access people already use keeps working", "deal_breaker": False},
    {"id": "reachable", "text": "Every resource is reachable from its connector site", "deal_breaker": False},
    {"id": "posture", "text": "Sensitive resources require a compliant device and a known posture signal", "deal_breaker": False},
    {"id": "groups", "text": "Every policy group exists in the identity provider sync", "deal_breaker": False},
    {"id": "clients", "text": "Every user's device can run the client", "deal_breaker": True},
    {"id": "protocols", "text": "Every resource uses a protocol the product carries", "deal_breaker": True},
]

SUPPORTED_PROTO = {"tcp", "udp"}


def _users(rng: random.Random, spec: dict[str, int], bad_edr: dict[str, int] | None = None, kiosks: int = 0) -> list[dict]:
    out = []
    for group, n in spec.items():
        for i in range(1, n + 1):
            dev = {"type": "laptop", "client_supported": True, "encrypted": True, "edr": True, "patched": True}
            out.append({"id": f"{group[:4]}-{i:02d}", "group": group, "device": dev})
    for group, n in (bad_edr or {}).items():
        for u in [u for u in out if u["group"] == group][:n]:
            u["device"]["edr"] = False
    for i in range(1, kiosks + 1):
        dev = {"type": "shared-kiosk", "client_supported": False, "encrypted": None, "edr": None, "patched": None}
        out.append({"id": f"kiosk-{i:02d}", "group": "kiosk-pool", "device": dev})
    return out


def _log(rng: random.Random, users: list[dict], resources: list[dict], strays: list[tuple[str, str, int]]) -> list[dict]:
    rows = []
    for r in resources:
        for u in users:
            if u["group"] in r["owners"] and rng.random() < 0.85:
                rows.append({"user": u["id"], "resource": r["id"], "sessions": rng.randint(3, 12)})
    rows += [{"user": u, "resource": r, "sessions": n} for u, r, n in strays]
    return rows


def _res(id_, addr, proto, ports, site, sens, owners):
    return {"id": id_, "address": addr, "proto": proto, "ports": ports, "site": site, "sensitivity": sens, "owners": owners}


def _probes(resources: list[dict]) -> dict:
    return {r["id"]: {"dns": "ok", "tcp": "ok", "detail": f"{r['address']} A resolved, tcp/{r['ports'][0]} connected"} for r in resources
            if r["proto"] in SUPPORTED_PROTO}


def _build_a() -> dict:
    rng = random.Random(11)
    users = _users(rng, {"engineering": 14, "platform": 4, "finance": 6, "sales": 10, "support": 6, "contractors": 3},
                   bad_edr={"contractors": 2})
    d = "corp.brightloom.example"
    res = [
        _res("git", f"git.{d}", "tcp", [22, 443], "aws-vpc", "standard", ["engineering", "platform"]),
        _res("ci", f"ci.{d}", "tcp", [443], "aws-vpc", "standard", ["engineering", "platform"]),
        _res("k8s-api", f"k8s.{d}", "tcp", [6443], "aws-vpc", "high", ["platform"]),
        _res("prod-db", f"db.{d}", "tcp", [5432], "aws-vpc", "high", ["platform"]),
        _res("staging-app", f"staging.{d}", "tcp", [443], "aws-vpc", "standard", ["engineering", "contractors"]),
        _res("erp", f"erp.{d}", "tcp", [443], "office", "high", ["finance"]),
        _res("crm", f"crm.{d}", "tcp", [443], "office", "standard", ["sales", "support"]),
        _res("wiki", f"wiki.{d}", "tcp", [443], "office", "standard", ["engineering", "platform", "finance", "sales", "support"]),
    ]
    return {
        "id": "brightloom", "name": "Brightloom Retail", "idp": "Okta", "cloud": "AWS + Kubernetes",
        "situation": "Replacing a flat VPN for 43 staff. Mostly cloud, one office ERP.",
        "users": users, "resources": res,
        "sites": {"aws-vpc": {"connectors": 2}, "office": {"connectors": 2}},
        "idp_synced": sorted({u["group"] for u in users}),
        "probes": _probes(res),
        "log": _log(rng, users, res, [("sale-03", "staging-app", 2)]),
        "preserved_threshold": 0.98,
    }


def _build_b() -> dict:
    rng = random.Random(23)
    users = _users(rng, {"clinicians": 18, "billing": 6, "it-ops": 4, "imaging": 5})
    d = "corp.kestrel.example"
    res = [
        _res("ehr", f"ehr.{d}", "tcp", [443], "dc-east", "high", ["clinicians", "it-ops"]),
        _res("pacs", f"pacs.{d}", "tcp", [104, 443], "dc-east", "high", ["imaging", "clinicians"]),
        _res("billing-app", f"billing.{d}", "tcp", [443], "azure-vnet", "standard", ["billing"]),
        _res("fileshare", f"files.{d}", "tcp", [445], "dc-east", "standard", ["billing", "it-ops", "imaging"]),
        _res("jump", f"jump.{d}", "tcp", [22], "azure-vnet", "standard", ["it-ops"]),
    ]
    probes = _probes(res)
    for rid in ("ehr", "pacs", "fileshare"):
        r = next(x for x in res if x["id"] == rid)
        probes[rid] = {"dns": "nxdomain", "tcp": "n/a",
                       "detail": f"connector dc-east: {r['address']} A -> NXDOMAIN via resolver 10.20.0.2 "
                                 f"(no forwarder for {d}; the internal zone is only served by the data-centre DNS)"}
    return {
        "id": "kestrel", "name": "Kestrel Health", "idp": "Entra ID", "cloud": "Azure + on-prem data centre",
        "situation": "Clinical apps in a data centre, billing in Azure. The pilot connector at the data centre cannot open the clinical apps.",
        "users": users, "resources": res,
        "sites": {"dc-east": {"connectors": 1}, "azure-vnet": {"connectors": 2}},
        "idp_synced": sorted({u["group"] for u in users}),
        "probes": probes,
        "log": _log(rng, users, res, []),
        "preserved_threshold": 0.98,
    }


def _build_c() -> dict:
    rng = random.Random(37)
    users = _users(rng, {"warehouse": 30, "dispatch": 8, "finance": 5, "it": 3}, kiosks=14)
    d = "corp.aldermoor.example"
    res = [
        _res("wms", f"wms.{d}", "tcp", [8443], "gcp-vpc", "standard", ["warehouse", "dispatch", "kiosk-pool"]),
        _res("tms", f"tms.{d}", "tcp", [443], "gcp-vpc", "standard", ["dispatch"]),
        _res("label-printers", f"print.{d}", "tcp", [9100], "depot", "standard", ["warehouse", "kiosk-pool"]),
        _res("erp", f"erp.{d}", "tcp", [443], "gcp-vpc", "high", ["finance"]),
        _res("scanner-discovery", "239.1.1.1", "multicast", [5353], "depot", "standard", ["warehouse", "kiosk-pool"]),
        _res("nms", f"nms.{d}", "icmp", [], "depot", "standard", ["it"]),
    ]
    return {
        "id": "aldermoor", "name": "Aldermoor Logistics", "idp": "Google Workspace", "cloud": "GCP + depot network",
        "situation": "Warehouse floor runs on shared kiosks and scanners that find each other by multicast.",
        "users": users, "resources": res,
        "sites": {"gcp-vpc": {"connectors": 2}, "depot": {"connectors": 1}},
        "idp_synced": sorted({u["group"] for u in users}),
        "probes": _probes(res),
        "log": _log(rng, users, res, []),
        "preserved_threshold": 0.98,
    }


def customers() -> dict[str, dict]:
    return {c["id"]: c for c in (_build_a(), _build_b(), _build_c())}


def get(cid: str, fixes: list[str] | None = None) -> dict:
    cust = copy.deepcopy(customers()[cid])
    for f in fixes or []:
        apply_fix(cust, f)
    return cust


def apply_fix(c: dict, fix: str) -> None:
    kind, _, arg = fix.partition(":")
    if kind == "dns":
        for r in c["resources"]:
            if r["site"] == arg and c["probes"].get(r["id"], {}).get("dns") == "nxdomain":
                c["probes"][r["id"]] = {"dns": "ok", "tcp": "ok", "detail": f"{r['address']} A resolved, tcp/{r['ports'][0]} connected"}
    elif kind == "fw":
        r = next(x for x in c["resources"] if x["id"] == arg)
        c["probes"][arg] = {"dns": "ok", "tcp": "ok", "detail": f"{r['address']} A resolved, tcp/{r['ports'][0]} connected"}
    elif kind == "idp":
        want = arg
        c["idp_synced"] = sorted({want if g.lower() == want.lower() else g for g in c["idp_synced"]})
    else:
        raise ValueError(f"unknown fix {fix}")


def mutate(c: dict, kind: str, **kw) -> dict:
    c = copy.deepcopy(c)
    if kind == "probe":
        r = next(x for x in c["resources"] if x["id"] == kw["resource"])
        port = r["ports"][0]
        mode = kw["mode"]
        detail = {
            "timeout": f"connector {r['site']}: SYN to {r['address']}:{port} retransmitted 5 times, no SYN-ACK (dropped before the host)",
            "refused": f"connector {r['site']}: SYN to {r['address']}:{port} answered with RST (host reachable, nothing listening)",
        }[mode]
        c["probes"][r["id"]] = {"dns": "ok", "tcp": mode, "detail": detail}
    elif kind == "rename_group":
        c["idp_synced"] = sorted({kw["to"] if g == kw["group"] else g for g in c["idp_synced"]})
    elif kind == "add_agentless":
        for i in range(kw.get("n", 1)):
            c["users"].append({"id": f"kiosk-x{i}", "group": "engineering",
                               "device": {"type": "shared-kiosk", "client_supported": False, "encrypted": None, "edr": None, "patched": None}})
    elif kind == "add_resource":
        c["resources"].append(_res(kw["id"], kw["address"], kw["proto"], kw["ports"], kw["site"], "standard", ["engineering"]))
    elif kind == "drift":
        for i, u in enumerate([u for u in c["users"] if u["group"] == "sales"][:6]):
            c["log"].append({"user": u["id"], "resource": "git", "sessions": 15 + i})
    elif kind == "posture_missing":
        for u in c["users"]:
            if u["group"] == "platform":
                u["device"].update(encrypted=None, edr=None, patched=None)
    else:
        raise ValueError(kind)
    return c
