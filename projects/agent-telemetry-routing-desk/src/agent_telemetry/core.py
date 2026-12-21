from urllib.parse import urlparse

from . import data

SIEM_USD_PER_GB = 2.76
DEFAULT_POLICY = [{"match": {}, "dest": "siem"}]
TUNED_POLICY = [
    {"match": {"level": "audit"}, "dest": "siem"},
    {"match": {"level": "error"}, "dest": "siem"},
    {"match": {"service": "llm-gateway", "level": "warn"}, "dest": "siem"},
    {"match": {"service": "ingress-nginx", "level": "warn"}, "dest": "siem"},
    {"match": {"level": "debug"}, "dest": "drop"},
    {"match": {}, "dest": "local"},
]
AUDIT_LOCAL = [{"match": {"level": "audit"}, "dest": "local"}, {"match": {"level": "debug"}, "dest": "drop"}, {"match": {}, "dest": "siem"}]
DESTS = {"siem", "local", "drop"}
ALERTS = [
    {"name": "NodeNotReady", "expr": 'kube_node_status_condition{condition="Ready",status="true"} == 0',
     "field": "ready", "test": lambda v: v is False, "why": "node failure"},
    {"name": "NodeMemoryPressure", "expr": "1 - node_memory_MemAvailable_bytes / node_memory_MemTotal_bytes > 0.90",
     "field": "mem_pct", "test": lambda v: v > 90, "why": "memory pressure"},
    {"name": "ContainerCPUThrottling",
     "expr": "sum(rate(container_cpu_cfs_throttled_periods_total[5m])) / sum(rate(container_cpu_cfs_periods_total[5m])) > 0.25",
     "field": "throttle_pct", "test": lambda v: v > 25, "why": "CPU throttling"},
]


class PolicyError(ValueError):
    pass


def analyse_trace(run):
    spans = run["spans"]
    ids = {s["id"] for s in spans}
    breaks = []
    for s in spans:
        if s["parent"] is None and s is not spans[0]:
            breaks.append({"span": s["id"], "name": s["name"], "service": s["service"],
                           "reason": s.get("break", "parent span missing")})
        elif s["parent"] and s["parent"] not in ids:
            breaks.append({"span": s["id"], "name": s["name"], "service": s["service"], "reason": "parent not found"})
        if s["trace_id"] != run["trace_id"] and not any(b["span"] == s["id"] for b in breaks):
            breaks.append({"span": s["id"], "name": s["name"], "service": s["service"], "reason": "trace id changed"})
    total = sum(s["dur_ms"] for s in spans)
    gw = [s for s in spans if s["service"] == "llm-gateway"]
    return {"complete": not breaks, "breaks": breaks, "total_ms": total,
            "gateway_ms": sum(s["dur_ms"] for s in gw),
            "tokens": sum(s["attrs"].get("tokens_in", 0) + s["attrs"].get("tokens_out", 0) for s in gw),
            "identity_followed": all(s["identity"] == run["identity"] for s in spans)}


def summarise_runs(runs):
    out = []
    for r in runs:
        a = analyse_trace(r)
        out.append({"id": r["id"], "pipeline": r["pipeline"], "identity": r["identity"],
                    "complete": a["complete"], "total_ms": a["total_ms"]})
    return out


def route(events, policy):
    if not isinstance(policy, list) or not policy:
        raise PolicyError("policy must be a non-empty list of rules")
    for r in policy:
        if not isinstance(r, dict) or r.get("dest") not in DESTS or not isinstance(r.get("match", {}), dict):
            raise PolicyError("each rule needs match (object) and dest: siem, local or drop")
        if set(r.get("match", {})) - {"service", "level"}:
            raise PolicyError("match keys are service and level")
    kb = {d: 0 for d in DESTS}
    count = {d: 0 for d in DESTS}
    missed_audit = 0
    for e in events:
        dest = "local"
        for r in policy:
            if all(e[k] == v for k, v in r.get("match", {}).items()):
                dest = r["dest"]
                break
        kb[dest] += e["kb"]
        count[dest] += 1
        if e["level"] == "audit" and dest != "siem":
            missed_audit += 1
    gb_scale = 40_000 * 1024 / max(1, sum(kb.values()))
    siem_gb_day = kb["siem"] * gb_scale / 1024 / 1024
    return {"events": count, "kb": kb, "audit_not_in_siem": missed_audit,
            "siem_gb_per_day": round(siem_gb_day, 1),
            "siem_usd_per_month": round(siem_gb_day * 30 * SIEM_USD_PER_GB),
            "ok": missed_audit == 0}


def evaluate_alerts(nodes):
    firing = []
    for a in ALERTS:
        for n in nodes:
            if a["test"](n[a["field"]]):
                firing.append({"alert": a["name"], "node": n["node"], "pool": n["pool"], "why": a["why"],
                               "value": n[a["field"]], "expr": a["expr"]})
    return firing


def check_boundary(exporters):
    rows = []
    for e in exporters:
        host = urlparse(e["endpoint"]).hostname or ""
        ok = host.endswith((".azure.us", ".usgovcloudapi.net", ".cluster.local"))
        rows.append({**e, "ok": ok,
                     "fix": None if ok else "Use the Azure Government endpoint (…azure.us) so telemetry stays in the boundary"})
    return rows
