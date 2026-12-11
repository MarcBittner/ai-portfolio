"""Policy-as-code: each rule is a plain function over a state and returns findings with the numbers that triggered it."""

from __future__ import annotations

import ipaddress
from collections.abc import Callable
from dataclasses import dataclass

from .site import VPN_CIDR, State

PUBLIC_PORTS = {80, 443}
MIN_BACKUP_DAYS = 7
SLA_DAYS = {"critical": 7, "high": 30, "medium": 90}


@dataclass(frozen=True)
class Rule:
    id: str
    title: str
    severity: str
    family: str
    check: Callable[[State], list[dict]]


def _of(s: State, type_: str):
    return [(rid, r) for rid, r in s.items() if r["type"] == type_]


def net_exposure(s: State) -> list[dict]:
    out = []
    vpn = ipaddress.ip_network(VPN_CIDR)
    for rid, sg in _of(s, "security_group"):
        world = "0.0.0.0/0" in sg["src"]
        outside = [c for c in sg["src"] if not ipaddress.ip_network(c, strict=False).subnet_of(vpn)]
        if sg["tier"] == "admin" and outside:
            out.append({"resource": rid, "evidence": {"sources": outside, "ports": sg["ports"], "hosts_reachable": sg["hosts"]}})
        elif sg["tier"] != "admin" and world and not (sg.get("public_ok") and sg["tier"] == "public" and set(sg["ports"]) <= PUBLIC_PORTS):
            out.append({"resource": rid, "evidence": {"sources": ["0.0.0.0/0"], "ports": sg["ports"], "hosts_reachable": sg["hosts"]}})
    return out


def iam_wildcard(s: State) -> list[dict]:
    out = []
    for rid, r in _of(s, "iam_role"):
        if r["klass"] == "break-glass" and r["mfa_required"] and all(t.startswith("role/") for t in r["trust"]):
            continue
        for st in r["statements"]:
            broad = st["resource"] == "*" and any(a == "*" or a.endswith(":*") or a == "iam:PassRole" for a in st["actions"])
            if broad:
                out.append({"resource": rid, "evidence": {"actions": st["actions"], "resource_scope": st["resource"], "boundary": r["boundary"] or "none"}})
                break
    return out


def tenant_scope(s: State) -> list[dict]:
    out = []
    for rid, r in _of(s, "iam_role"):
        if r["klass"] != "tenant-app":
            continue
        for st in r["statements"]:
            target = s.get(st["resource"])
            if target and target["type"] == "s3_bucket" and target["multi_tenant"] and st["scope"] != "prefix":
                out.append({"resource": rid, "evidence": {"bucket": st["resource"], "scope": st["scope"], "required_scope": "prefix by property tag"}})
    return out


def resident_bucket(s: State) -> list[dict]:
    out = []
    for rid, b in _of(s, "s3_bucket"):
        if b["klass"] != "resident-data":
            continue
        missing = [name for ok, name in ((b["encryption"] == "cmk", "customer-managed key"), (b["versioning"], "versioning"), (b["public_access_block"], "public access block"),
                                          (b["tls_only"], "TLS-only policy"), (b["access_logging"], "access logging")) if not ok]
        if missing:
            out.append({"resource": rid, "evidence": {"missing_controls": missing, "multi_tenant": b["multi_tenant"]}})
    return out


def db_exposure(s: State) -> list[dict]:
    out = []
    for rid, d in _of(s, "rds_instance"):
        if d["data_class"] != "resident":
            continue
        problems = [p for bad, p in ((d["publicly_accessible"], "publicly accessible"), (not d["encrypted"], "not encrypted"), (d["backup_days"] < MIN_BACKUP_DAYS, f"backups under {MIN_BACKUP_DAYS} days")) if bad]
        if problems:
            out.append({"resource": rid, "evidence": {"problems": problems, "backup_days": d["backup_days"]}})
    return out


def llm_resident_data(s: State) -> list[dict]:
    out = []
    for rid, a in _of(s, "llm_app"):
        if a["data_class"] != "resident":
            continue
        missing = [name for ok, name in ((a["pii_redaction"], "PII redaction before the model"), (a["output_guardrail"], "output guardrail for leaks and injected instructions"), (a["retrieval_tenant_filter"], "per-property retrieval filter")) if not ok]
        if missing:
            out.append({"resource": rid, "evidence": {"missing_controls": missing, "properties_enabled": a["properties"]}})
    return out


def trail_coverage(s: State) -> list[dict]:
    out = []
    resident = [rid for rid, b in _of(s, "s3_bucket") if b["klass"] == "resident-data"]
    for rid, t in _of(s, "cloudtrail"):
        missing = ([] if t["log_validation"] else ["log file validation"]) + [f"data events for {b.split('.', 1)[1]}" for b in resident if b not in t["data_events"]]
        if missing:
            out.append({"resource": rid, "evidence": {"missing": missing, "resident_buckets": len(resident)}})
    return out


RULES: dict[str, Rule] = {r.id: r for r in (
    Rule("net-exposure", "Admin or internal port reachable from outside the VPN or the world", "critical", "network", net_exposure),
    Rule("rds-exposure", "Resident-data database exposed or missing baseline controls", "critical", "data", db_exposure),
    Rule("tenant-scope", "Property-facing role can read across properties in a shared bucket", "critical", "tenant isolation", tenant_scope),
    Rule("iam-wildcard", "Role grants wildcard actions on every resource", "high", "identity", iam_wildcard),
    Rule("s3-resident-data", "Resident-data bucket missing required controls", "high", "data", resident_bucket),
    Rule("llm-resident-data", "AI feature handles resident data without required controls", "high", "AI features", llm_resident_data),
    Rule("trail-coverage", "Audit trail does not cover resident-data access", "medium", "detection", trail_coverage),
)}

FAMILIES = tuple(dict.fromkeys(r.family for r in RULES.values()))


def evaluate(s: State) -> list[dict]:
    out = []
    for rule in RULES.values():
        for f in rule.check(s):
            out.append({"id": f"{rule.id}:{f['resource']}", "rule": rule.id, "severity": rule.severity, "family": rule.family, "title": rule.title, "due_days": SLA_DAYS[rule.severity],
                        "owner": s[f["resource"]]["tags"].get("owner", "unowned"), **f})
    order = {"critical": 0, "high": 1, "medium": 2}
    return sorted(out, key=lambda f: (order[f["severity"]], f["id"]))
