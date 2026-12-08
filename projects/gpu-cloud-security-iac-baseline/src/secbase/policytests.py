"""Policy tests: every rule has a state that must trip it and states that must not (decoys), plus a clean module output that must be silent."""

from __future__ import annotations

from . import remediate, rules
from .site import CAMPUS_B_TENANTS, build

FW = "firewall_rule"


def _fw(name: str, src: list[str], dst: str, ports: list[int], **extra) -> dict:
    return {"op": "add", "id": f"{FW}.{name}", "resource": {"type": FW, "name": name, "src": src, "dst": dst, "ports": ports, "tags": {}, **extra}}


def _set(rid: str, path: str, value) -> dict:
    return {"op": "set", "id": rid, "path": path, "value": value}


CASES = [
    ("net-bmc-exposure", "a tenant range is allowed to the BMC network", [_fw("t", ["10.30.0.0/16"], "net_segment.bmc", [443])], "firewall_rule.t"),
    ("net-tenant-isolation", "a tenant route table points at another tenant", [_set("route_table.tenant_c", "routes", [{"dest": "10.40.0.0/16", "via": "fabric"}])], "route_table.tenant_c"),
    ("weights-protection", "weights bucket without object lock", [_set("object_bucket.weights_tenant_c", "object_lock", None)], "object_bucket.weights_tenant_c"),
    ("weights-protection", "weights bucket readable by another tenant's role", [_set("object_bucket.weights_tenant_c", "readers", ["role/tenant-d-trainers"])], "object_bucket.weights_tenant_c"),
    ("win-patch-age", "critical patch 30 days old on a production ring", [_set("windows_ring.prod", "pending_critical", [{"kb": "KB1", "age_days": 30}])], "windows_ring.prod"),
    ("phys-badge-firmware", "old badge firmware on a reachable segment", [_set("badge_controller.doors", "firmware", "3.1.2"), _fw("p", ["10.30.0.0/16"], "net_segment.physical", [443])], "badge_controller.doors"),
    ("net-public-ingress", "world-open SSH to a tenant network", [_fw("w", ["0.0.0.0/0"], "net_segment.tenant_c", [22])], "firewall_rule.w"),
    ("obs-security-alerts", "weights read-spike alert removed", [{"op": "delete", "id": "prometheus_rule.WeightsBucketReadSpike"}], "prometheus_rule.security_pack"),
    ("phys-badge-firmware", "decoy: old firmware on an isolated segment", [_set("badge_controller.doors", "firmware", "3.1.2")], None),
    ("win-patch-age", "decoy: old patch on the lab ring", [_set("windows_ring.lab", "pending_critical", [{"kb": "KB1", "age_days": 40}])], None),
    ("win-patch-age", "decoy: old patch already scheduled in waves", [_set("windows_ring.prod", "pending_critical", [{"kb": "KB1", "age_days": 30, "scheduled": True}])], None),
    ("net-public-ingress", "decoy: the approved public status page on 443", [_fw("s", ["0.0.0.0/0"], "net_segment.status", [443], public_ok=True)], None),
    ("weights-protection", "decoy: build-log bucket without lock or key", [_set("object_bucket.build_logs", "versioning", False)], None),
]


def run() -> dict:
    clean = build("campus-b", "1.4.0", CAMPUS_B_TENANTS)
    out = []
    got_clean = rules.evaluate(clean)
    out.append({"rule": "all", "name": "unmodified module output has no findings", "expect": None, "got": [f["resource"] for f in got_clean], "ok": not got_clean})
    for rule, name, ops, expect in CASES:
        got = [f["resource"] for f in rules.RULES[rule].check(remediate.apply(clean, ops))]
        out.append({"rule": rule, "name": name, "expect": expect, "got": got, "ok": got == ([expect] if expect else [])})
    passed = sum(c["ok"] for c in out)
    return {"total": len(out), "passed": passed, "failed": len(out) - passed, "cases": out}
