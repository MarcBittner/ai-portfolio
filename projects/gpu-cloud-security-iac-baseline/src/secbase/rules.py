"""Policy-as-code: each rule is a plain function over a state and returns findings with the numbers that triggered it."""

from __future__ import annotations

import ipaddress
from collections.abc import Callable
from dataclasses import dataclass

from .site import REQUIRED_ALERTS, State, vtuple

MIN_BADGE_FIRMWARE = "3.4.0"
MAX_PATCH_AGE_DAYS = 14
PUBLIC_PORTS = {80, 443}


@dataclass(frozen=True)
class Rule:
    id: str
    title: str
    severity: str
    check: Callable[[State], list[dict]]


def _net(cidr: str):
    return ipaddress.ip_network(cidr, strict=False)


def _of(s: State, type_: str):
    return [(rid, r) for rid, r in s.items() if r["type"] == type_]


def _seg(s: State, rid: str) -> dict:
    return s.get(rid, {"klass": "unknown", "cidr": "0.0.0.0/32"})


def bmc_exposure(s: State) -> list[dict]:
    out = []
    jump = [_net(r["cidr"]) for _, r in _of(s, "net_segment") if r["klass"] == "mgmt"]
    for rid, fw in _of(s, "firewall_rule"):
        seg = _seg(s, fw["dst"])
        if seg["klass"] != "oob":
            continue
        bad = [c for c in fw["src"] if not any(_net(c).subnet_of(j) for j in jump)]
        if bad:
            nodes = sum(r["nodes"] for _, r in _of(s, "bare_metal_pool") if r["bmc_segment"] == fw["dst"])
            out.append({"resource": rid, "evidence": {"sources": bad, "ports": fw["ports"], "bmc_nodes_reachable": nodes}})
    return out


def tenant_isolation(s: State) -> list[dict]:
    out = []
    segs = {r["tenant"]: _net(r["cidr"]) for _, r in _of(s, "net_segment") if r["klass"] == "tenant"}
    for rid, rt in _of(s, "route_table"):
        for route in rt["routes"]:
            for other, cidr in segs.items():
                if other != rt["tenant"] and _net(route["dest"]).overlaps(cidr) and route["dest"] != "0.0.0.0/0":
                    out.append({"resource": rid, "evidence": {"from_tenant": rt["tenant"], "to_tenant": other, "route": route["dest"], "via": route["via"]}})
    return out


def weights_protection(s: State) -> list[dict]:
    out = []
    for rid, b in _of(s, "object_bucket"):
        if b["klass"] != "model-weights":
            continue
        missing = []
        if b["encryption"] != "cmk":
            missing.append("customer-managed key")
        if not b["versioning"]:
            missing.append("versioning")
        if not b["object_lock"]:
            missing.append("object lock")
        if not b["public_access_block"]:
            missing.append("public access block")
        foreign = [r for r in b["readers"] if not r.startswith(f"role/{b['tenant']}-")]
        if foreign:
            missing.append("readers limited to the tenant")
        if missing:
            out.append({"resource": rid, "evidence": {"missing_controls": missing, "tenant": b["tenant"]}})
    return out


def patch_age(s: State) -> list[dict]:
    out = []
    for rid, r in _of(s, "windows_ring"):
        old = [k for k in r["pending_critical"] if k["age_days"] > MAX_PATCH_AGE_DAYS and not k.get("scheduled")]
        if r["klass"] == "prod" and old:
            out.append({"resource": rid, "evidence": {"oldest_days": max(k["age_days"] for k in old), "kbs": [k["kb"] for k in old], "hosts": r["hosts"], "limit_days": MAX_PATCH_AGE_DAYS}})
    return out


def alert_coverage(s: State) -> list[dict]:
    have = {r["name"] for _, r in _of(s, "prometheus_rule") if r["route"] != "none"}
    missing = [a for a in REQUIRED_ALERTS if a not in have]
    return [{"resource": "prometheus_rule.security_pack", "evidence": {"missing_alerts": missing, "present": len(REQUIRED_ALERTS) - len(missing), "required": len(REQUIRED_ALERTS)}}] if missing else []


def badge_firmware(s: State) -> list[dict]:
    out = []
    for rid, c in _of(s, "badge_controller"):
        seg = _seg(s, c["segment"])
        reachable = [fw["src"] for _, fw in _of(s, "firewall_rule") if fw["dst"] == c["segment"]]
        if vtuple(c["firmware"]) < vtuple(MIN_BADGE_FIRMWARE) and (not seg.get("isolated") or reachable):
            out.append({"resource": rid, "evidence": {"firmware": c["firmware"], "minimum": MIN_BADGE_FIRMWARE, "controllers": c["count"]}})
    return out


def public_ingress(s: State) -> list[dict]:
    out = []
    for rid, fw in _of(s, "firewall_rule"):
        seg = _seg(s, fw["dst"])
        if seg["klass"] == "oob" or "0.0.0.0/0" not in fw["src"]:
            continue
        if not (fw.get("public_ok") and set(fw["ports"]) <= PUBLIC_PORTS and seg["klass"] == "public"):
            out.append({"resource": rid, "evidence": {"ports": fw["ports"], "destination_class": seg["klass"]}})
    return out


RULES: dict[str, Rule] = {r.id: r for r in (
    Rule("net-bmc-exposure", "BMC network reachable from outside the jump hosts", "critical", bmc_exposure),
    Rule("net-tenant-isolation", "Tenant network routes into another tenant", "critical", tenant_isolation),
    Rule("weights-protection", "Model-weights bucket missing required controls", "high", weights_protection),
    Rule("win-patch-age", "Critical Windows patch pending past the limit on a production ring", "high", patch_age),
    Rule("phys-badge-firmware", "Badge controller firmware below minimum and reachable", "high", badge_firmware),
    Rule("net-public-ingress", "Open-to-the-world ingress that is not an approved public service", "high", public_ingress),
    Rule("obs-security-alerts", "Required security alerts are not configured", "medium", alert_coverage),
)}


def evaluate(s: State) -> list[dict]:
    out = []
    for rule in RULES.values():
        for f in rule.check(s):
            out.append({"id": f"{rule.id}:{f['resource']}", "rule": rule.id, "severity": rule.severity, "title": rule.title, **f})
    order = {"critical": 0, "high": 1, "medium": 2}
    return sorted(out, key=lambda f: (order[f["severity"]], f["id"]))
