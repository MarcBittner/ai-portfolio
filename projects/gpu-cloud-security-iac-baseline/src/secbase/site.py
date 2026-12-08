"""Synthetic campus: a module version generates the desired Terraform-style state; out-of-band edits make the actual state.

All names, ranges and counts are invented. Documentation address ranges are used for the one public segment."""

from __future__ import annotations

import copy

State = dict[str, dict]

JUMP_CIDR = "10.250.0.0/24"
BMC_CIDR = "10.255.0.0/20"
PHYSICAL_CIDR = "10.240.0.0/22"
STATUS_CIDR = "203.0.113.0/28"
CAMPUS_B_TENANTS = (("tenant-c", "10.30.0.0/16", 48), ("tenant-d", "10.40.0.0/16", 48))
REQUIRED_ALERTS = ("BmcLoginOutsideJump", "WeightsBucketReadSpike", "PatchRingStale")

ALERT_EXPR = {
    "GpuNodeDown": 'up{job="dcgm"} == 0',
    "PduOverTemp": "pdu_inlet_temp_celsius > 38",
    "BmcLoginOutsideJump": 'increase(bmc_login_total{src!~"10.250.0.*"}[5m]) > 0',
    "WeightsBucketReadSpike": 'sum by (bucket) (rate(object_reads_total{class="model-weights"}[5m])) > 3 * avg_over_time(object_reads_total{class="model-weights"}[7d])',
    "PatchRingStale": "max(wsus_critical_kb_pending_age_days) > 14",
}


def vtuple(v: str) -> tuple[int, ...]:
    return tuple(int(x) for x in v.split("."))


def _r(state: State, type_: str, name: str, **attrs) -> None:
    state[f"{type_}.{name}"] = {"type": type_, "name": name, **attrs}


def build(site: str = "campus-a", version: str = "1.2.0", tenants: tuple | None = None) -> State:
    """tenants: (name, cidr, nodes). Module 1.2.0 builds the second tenant with basic weights protection and manual patch approval."""
    ver = vtuple(version)
    new = ver >= (1, 4, 0)
    tenants = tenants or (("tenant-a", "10.10.0.0/16", 96), ("tenant-b", "10.20.0.0/16", 64))
    mgmt_src = "0.0.0.0/0" if version == "1.5.0" else JUMP_CIDR
    aged = site == "campus-a" and not new
    s: State = {}
    tags = {"site": site, "owner": "platform-security"}
    _r(s, "net_segment", "bmc", cidr=BMC_CIDR, klass="oob", tags=tags)
    _r(s, "net_segment", "jump", cidr=JUMP_CIDR, klass="mgmt", tags=tags)
    _r(s, "net_segment", "status", cidr=STATUS_CIDR, klass="public", tags=tags)
    _r(s, "net_segment", "physical", cidr=PHYSICAL_CIDR, klass="physical", isolated=True, tags=tags)
    _r(s, "firewall_rule", "allow_jump_to_bmc", src=[mgmt_src], dst="net_segment.bmc", ports=[443, 623], tags=tags)
    _r(s, "firewall_rule", "allow_status_public", src=["0.0.0.0/0"], dst="net_segment.status", ports=[443], public_ok=True, tags=tags)
    for i, (t, cidr, nodes) in enumerate(tenants):
        key = t.replace("-", "_")
        strict = new or i == 0
        _r(s, "net_segment", key, cidr=cidr, klass="tenant", tenant=t, tags=tags)
        _r(s, "route_table", key, tenant=t, routes=[{"dest": cidr, "via": "local"}, {"dest": "0.0.0.0/0", "via": "egress"}], tags=tags)
        _r(s, "bare_metal_pool", f"pod{i + 1}", tenant=t, nodes=nodes, bmc_segment="net_segment.bmc", secure_boot=True, tags=tags)
        _r(s, "kms_key", key, tenant=t, rotation_days=90, tags=tags)
        _r(s, "object_bucket", f"weights_{key}", klass="model-weights", tenant=t,
           encryption="cmk" if strict else "provider", kms_key=f"kms_key.{key}" if strict else None,
           versioning=strict, object_lock={"mode": "governance", "days": 30} if strict else None,
           public_access_block=True, readers=[f"role/{t}-trainers"], tags=tags)
    _r(s, "object_bucket", "build_logs", klass="logs", tenant="platform", encryption="provider", kms_key=None, versioning=False, object_lock=None, public_access_block=True, readers=["role/platform-ops"], tags=tags)
    _r(s, "windows_ring", "canary", klass="prod", hosts=20, approval="auto", pending_critical=[], tags=tags)
    pending = [{"kb": "KB5036893", "age_days": 41}, {"kb": "KB5034763", "age_days": 19}] if aged else []
    _r(s, "windows_ring", "prod", klass="prod", hosts=380, approval="auto-waves" if new else "manual", waves=[20, 100, 260] if new else None, pending_critical=pending, tags=tags)
    _r(s, "windows_ring", "lab", klass="lab", hosts=6, approval="manual", pending_critical=[{"kb": "KB5036893", "age_days": 40}] if aged else [], tags=tags)
    _r(s, "badge_controller", "doors", count=24, firmware="3.1.2", segment="net_segment.physical", compensating="isolated vlan, jump-only maintenance", tags=tags)
    for name in ("GpuNodeDown", "PduOverTemp", "BmcLoginOutsideJump") if not new else ("GpuNodeDown", "PduOverTemp", *REQUIRED_ALERTS):
        _r(s, "prometheus_rule", name, expr=ALERT_EXPR[name], severity="page", route="oncall", tags=tags)
    return s


def drifted(desired: State) -> State:
    """Out-of-band edits on campus-a: two that matter and two that do not."""
    a = copy.deepcopy(desired)
    _r(a, "firewall_rule", "allow_bmc_from_tenants", src=["10.10.0.0/16", "10.20.0.0/16"], dst="net_segment.bmc", ports=[443, 623], tags={"site": "campus-a", "owner": "platform-security", "note": "temporary, firmware incident"})
    a["route_table.tenant_b"]["routes"].append({"dest": "10.10.0.0/16", "via": "fabric"})
    a["object_bucket.build_logs"]["tags"] = {**a["object_bucket.build_logs"]["tags"], "owner": "data-platform"}
    a["bare_metal_pool.pod2"]["tags"] = {**a["bare_metal_pool.pod2"]["tags"], "rack_row": "C"}
    return a


def campus_a() -> tuple[State, State]:
    d = build("campus-a", "1.2.0")
    return d, drifted(d)


def drift(desired: State, actual: State) -> list[dict]:
    out = []
    for rid in sorted(set(desired) | set(actual)):
        d, a = desired.get(rid), actual.get(rid)
        if d is None:
            out.append({"resource": rid, "change": "added outside IaC", "attrs": []})
        elif a is None:
            out.append({"resource": rid, "change": "missing from actual", "attrs": []})
        elif d != a:
            out.append({"resource": rid, "change": "changed", "attrs": sorted(k for k in set(d) | set(a) if d.get(k) != a.get(k))})
    return out


def pool_nodes(s: State) -> int:
    return sum(r["nodes"] for r in s.values() if r["type"] == "bare_metal_pool")


def count_by_type(s: State) -> dict[str, int]:
    out: dict[str, int] = {}
    for r in s.values():
        out[r["type"]] = out.get(r["type"], 0) + 1
    return dict(sorted(out.items()))
