from __future__ import annotations

from .model import CLUSTERS, COMPONENTS, PLANS, get_cluster, vkey


def _ha(r, c):
    if r["env"] == "prod" and r["replicas"] < c["ha_min"]:
        return f"{r['replicas']} replica(s) in prod; {c['label']} needs {c['ha_min']} to survive a node loss"


def _backups(r, c):
    if not r["backups"]:
        return "no scheduled backups; every stateful service must have a restore point"


def _tls(r, c):
    if not r["tls"]:
        return "traffic between clients and replicas is not encrypted"


def _public(r, c):
    if r["public"]:
        return f"port {c['port']} is exposed on a public endpoint; services are private by default"


def _version(r, c):
    state = c["versions"].get(r["version"])
    if state is None:
        return f"version {r['version']} is not offered"
    if state == "eol":
        return f"version {r['version']} no longer gets upstream fixes"


def _operator(r, c):
    k = get_cluster(r["cluster"])["k8s"]
    lo, hi = c["k8s"]
    if not (vkey(lo) <= vkey(k) <= vkey(hi)):
        return f"{c['operator']} supports Kubernetes {lo}-{hi}; {r['cluster']} runs {k}"


def _fits(r, c):
    cl = get_cluster(r["cluster"])
    cpu, gb, _ = PLANS[r["plan"]]
    free_cpu = cl["nodes"] * cl["node_cpu"] - cl["used_cpu"]
    free_gb = cl["nodes"] * cl["node_gb"] - cl["used_gb"]
    if cpu * r["replicas"] > free_cpu or gb * r["replicas"] > free_gb:
        return (f"needs {cpu * r['replicas']} CPU / {gb * r['replicas']} GB; {r['cluster']} has "
                f"{free_cpu} CPU / {free_gb} GB free")


def _fix_ha(r, c):
    r["replicas"] = max(r["replicas"], c["ha_min"])


def _fix_flag(key, val):
    def fix(r, c):
        r[key] = val
    return fix


def _fix_version(r, c):
    r["version"] = max((v for v, s in c["versions"].items() if s == "ok"), key=vkey)


def _fix_operator(r, c):
    lo, hi = c["k8s"]
    for cl in CLUSTERS:
        if vkey(lo) <= vkey(cl["k8s"]) <= vkey(hi):
            r["cluster"] = cl["name"]
            return


def _fix_fits(r, c):
    from .placement import best_cluster
    r["cluster"] = best_cluster(r) or r["cluster"]


STANDARDS = [
    {"id": "S1", "name": "High availability", "check": _ha, "fix": _fix_ha, "fix_text": "raise replicas to the component minimum"},
    {"id": "S2", "name": "Backups on", "check": _backups, "fix": _fix_flag("backups", True), "fix_text": "turn scheduled backups on"},
    {"id": "S3", "name": "Encryption in transit", "check": _tls, "fix": _fix_flag("tls", True), "fix_text": "turn TLS on"},
    {"id": "S4", "name": "Private by default", "check": _public, "fix": _fix_flag("public", False), "fix_text": "move to a private endpoint"},
    {"id": "S5", "name": "Supported version", "check": _version, "fix": _fix_version, "fix_text": "use the newest supported version"},
    {"id": "S6", "name": "Operator supports cluster", "check": _operator, "fix": _fix_operator, "fix_text": "place on a cluster the operator supports"},
    {"id": "S7", "name": "Fits the cluster", "check": _fits, "fix": _fix_fits, "fix_text": "place on the cluster with the most headroom"},
]
BY_ID = {s["id"]: s for s in STANDARDS}


def check(req: dict) -> list[dict]:
    c = COMPONENTS[req["component"]]
    out = []
    for s in STANDARDS:
        msg = s["check"](req, c)
        if msg:
            out.append({"id": s["id"], "name": s["name"], "message": msg, "fix": s["fix_text"]})
    return out


def apply_fixes(req: dict, ids: list[str] | None = None) -> dict:
    r = dict(req)
    c = COMPONENTS[r["component"]]
    for s in STANDARDS:
        if (ids is None or s["id"] in ids) and s["check"](r, c):
            s["fix"](r, c)
    return r


def audit(requests: list[dict], adopt: list[str]) -> dict:
    rows = []
    for req in requests:
        r = apply_fixes(req, adopt) if adopt else req
        failed = {f["id"] for f in check(r)}
        rows.append({"name": req["name"], "team": req["team"], "failed": sorted(failed),
                     "cells": {s["id"]: s["id"] not in failed for s in STANDARDS}})
    total = len(rows) * len(STANDARDS)
    ok = sum(sum(r["cells"].values()) for r in rows)
    return {"standards": [{"id": s["id"], "name": s["name"]} for s in STANDARDS], "rows": rows,
            "conformance_pct": round(100 * ok / total, 1), "clean": sum(1 for r in rows if not r["failed"])}
