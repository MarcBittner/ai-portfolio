"""The readiness checklist. Each check reads the dossier and returns a status, a plain reason and the evidence it used."""

from __future__ import annotations

from orr.data import SECTIONS, SERVICES

AREAS = {"observability": "Observability", "alerting": "Alerting", "runbooks": "Runbooks", "capacity": "Capacity", "degradation": "Graceful degradation"}
BLOCKERS = {"ALT1", "RUN1", "CAP1", "DEG1"}
POINTS = {"pass": 1.0, "partial": 0.5, "fail": 0.0}
SIGNALS = {"rate", "errors", "latency", "saturation"}


def _ev(s: dict, *keys: str) -> list[str]:
    return [f"{s['id']}/{k}" for k in keys]


def _pages(s):
    return [a for a in s["alerts"] if a["page"]]


def _days(v, ok, soft):
    if v is None:
        return "fail"
    return "pass" if v <= ok else "partial" if v <= soft else "fail"


def _frac(n, d):
    return "pass" if n == d else "partial" if n * 2 >= d else "fail"


def obs1(s):
    have = SIGNALS & set(s["telemetry"]["signals"])
    st = "pass" if len(have) == 4 else "partial" if len(have) == 3 else "fail"
    return st, f"{len(have)} of 4 golden signals emitted", _ev(s, "telemetry")


def obs2(s):
    if s["tenancy"] != "multi":
        return "na", "single tenant", _ev(s, "telemetry")
    ok = s["telemetry"]["tenant_labels"]
    return ("pass" if ok else "fail"), ("request metrics carry a tenant label" if ok else "no tenant label on request metrics: one tenant's behaviour cannot be isolated"), _ev(s, "telemetry")


def obs3(s):
    t = s["telemetry"]["tracing"]
    return {"full": "pass", "partial": "partial", "none": "fail"}[t], f"trace context propagation: {t}", _ev(s, "telemetry")


def obs4(s):
    return ("pass" if s["telemetry"]["dashboard"] else "fail"), "service dashboard " + ("exists" if s["telemetry"]["dashboard"] else "missing"), _ev(s, "telemetry")


def obs5(s):
    ok = s["telemetry"]["sli_defined"]
    return ("pass" if ok else "fail"), "SLI defined for the customer journey" if ok else "no SLI defined for the customer journey", _ev(s, "telemetry", "slo")


def obs6(s):
    ok = s["telemetry"]["change_events"]
    return ("pass" if ok else "fail"), "deploys and config pushes annotate dashboards" if ok else "deploys and config pushes do not appear on dashboards", _ev(s, "telemetry")


def alt1(s):
    ok = any(a["kind"] == "symptom" for a in _pages(s))
    return ("pass" if ok else "fail"), "a symptom-based page covers customer impact" if ok else "no page watches customer-facing symptoms; every page is a host cause", _ev(s, "alerts")


def alt2(s):
    ok = any(a["kind"] == "burn" for a in s["alerts"])
    return ("pass" if ok else "fail"), "burn-rate alerts exist" if ok else "no burn-rate alert: budget loss would go unnoticed", _ev(s, "alerts")


def alt3(s):
    pages = _pages(s)
    bad = [a["name"] for a in pages if a["for_min"] < 5 or not a["routed"]]
    return ("pass" if not bad else "partial" if len(bad) == 1 else "fail"), (f"{len(bad)} paging alerts wait under 5 minutes or lack an owner route" if bad else "paging alerts wait 5+ minutes and route to an owner"), _ev(s, "alerts")


def alt4(s):
    fired = sum(a["fired_30d"] for a in _pages(s))
    done = sum(a["actioned_30d"] for a in _pages(s))
    if not fired:
        return "pass", "no pages in 30 days", _ev(s, "alerts")
    r = done / fired
    return ("pass" if r >= 0.5 else "partial" if r >= 0.3 else "fail"), f"{done} of {fired} pages led to action ({r:.0%}) in 30 days", _ev(s, "alerts")


def alt5(s):
    o = s["oncall"]
    if not o["escalation_path"]:
        return "fail", "no escalation path", _ev(s, "oncall")
    ok = o["rotation_size"] >= 4 and (o["paging_tested_days"] or 999) <= 180
    return ("pass" if ok else "partial"), f"rotation of {o['rotation_size']}, paging path tested {o['paging_tested_days']} days ago", _ev(s, "oncall")


def run1(s):
    pages = _pages(s)
    have = [a for a in pages if s["runbooks"].get(a["runbook"] or "")]
    st = _frac(len(have), len(pages)) if pages else "pass"
    if st == "partial" and len(have) * 10 < len(pages) * 6:
        st = "fail"
    return st, f"{len(have)} of {len(pages)} paging alerts have a runbook", _ev(s, "alerts", "runbooks")


def run2(s):
    rb = s["runbooks"]
    bad = {n: [x for x in SECTIONS if f"## {x}" not in t] for n, t in rb.items()}
    bad = {n: m for n, m in bad.items() if m}
    st = "pass" if not bad else "partial" if len(bad) * 2 <= len(rb) else "fail"
    detail = "all runbooks have the five sections" if not bad else "; ".join(f"{n} lacks {', '.join(m)}" for n, m in bad.items())
    return st, detail, [f"{s['id']}/runbooks/{n}" for n in (bad or rb)]


def run3(s):
    d = s["runbooks_drilled_days"]
    return _days(d, 180, 365), f"runbooks last drilled {d} days ago", _ev(s, "runbooks")


def cap1(s):
    p = s["capacity"]["peak_util_pct"]
    return ("pass" if p <= 60 else "partial" if p <= 75 else "fail"), f"peak utilisation {p}% against a 60% target", _ev(s, "capacity")


def cap2(s):
    d = s["capacity"]["load_test_days_ago"]
    return _days(d, 90, 180), f"last load test {d} days ago", _ev(s, "capacity")


def cap3(s):
    c = s["capacity"]
    n = int(c["autoscaling"]) + int(c["scaling_limit_known"])
    return ("pass", "partial", "fail")[2 - n], f"autoscaling {'on' if c['autoscaling'] else 'off'}, scaling limit {'documented' if c['scaling_limit_known'] else 'unknown'}", _ev(s, "capacity")


def cap4(s):
    if s["tenancy"] != "multi":
        return "na", "single tenant", _ev(s, "capacity")
    ok = s["capacity"]["quota_per_tenant"]
    return ("pass" if ok else "fail"), "per-tenant quotas enforced" if ok else "no per-tenant quota: one tenant can take the node", _ev(s, "capacity")


def deg1(s):
    d = s["degradation"]
    n = int(d["timeouts"]) + int(d["backoff_retries"])
    return ("pass", "partial", "fail")[2 - n], f"timeouts {'set' if d['timeouts'] else 'missing'}, retries {'with backoff' if d['backoff_retries'] else 'without backoff'}", _ev(s, "degradation")


def deg2(s):
    deps, have = s["deps"], s["degradation"]["breaker_deps"]
    if not deps:
        return "na", "no dependencies", _ev(s, "degradation")
    covered = [x for x in deps if x in have]
    st = "pass" if len(covered) == len(deps) else "partial" if covered else "fail"
    missing = [x for x in deps if x not in have]
    return st, "circuit breaker on every dependency" if not missing else f"no circuit breaker on {', '.join(missing)}", _ev(s, "degradation", "deps")


def deg3(s):
    ok = s["degradation"]["load_shedding"]
    return ("pass" if ok else "fail"), "sheds load when saturated" if ok else "no load shedding: saturation hurts every tenant", _ev(s, "degradation")


def deg4(s):
    if s["tenancy"] != "multi":
        return "na", "single tenant", _ev(s, "degradation")
    ok = s["degradation"]["tenant_isolation"]
    return ("pass" if ok else "fail"), "tenants isolated by bulkheads" if ok else "tenants share capacity with no isolation", _ev(s, "degradation")


def deg5(s):
    d = s["degradation"]["failure_injection_days_ago"]
    return _days(d, 180, 365), "never exercised by failure injection" if d is None else f"last failure injection {d} days ago", _ev(s, "degradation")


def deg6(s):
    r = s["degradation"]["rollout"]
    return {"full": "pass", "manual": "partial", "none": "fail"}[r], {"full": "canary with automatic rollback", "manual": "canary or rollback is manual only", "none": "no staged rollout"}[r], _ev(s, "degradation")


CHECKS = [
    ("OBS1", "observability", "Golden signals emitted", obs1), ("OBS2", "observability", "Per-tenant metric labels", obs2),
    ("OBS3", "observability", "Traces propagate across dependencies", obs3), ("OBS4", "observability", "Service dashboard", obs4),
    ("OBS5", "observability", "SLI defined for the customer journey", obs5), ("OBS6", "observability", "Changes visible on dashboards", obs6),
    ("ALT1", "alerting", "A symptom-based page covers customer impact", alt1), ("ALT2", "alerting", "Burn-rate alerts", alt2),
    ("ALT3", "alerting", "Pages are debounced and routed", alt3), ("ALT4", "alerting", "Pages are actionable", alt4),
    ("ALT5", "alerting", "Escalation path tested", alt5),
    ("RUN1", "runbooks", "Every paging alert has a runbook", run1), ("RUN2", "runbooks", "Runbooks have the five sections", run2),
    ("RUN3", "runbooks", "Runbooks drilled recently", run3),
    ("CAP1", "capacity", "Headroom at peak", cap1), ("CAP2", "capacity", "Load tested recently", cap2),
    ("CAP3", "capacity", "Scaling limit known", cap3), ("CAP4", "capacity", "Per-tenant quotas", cap4),
    ("DEG1", "degradation", "Timeouts and retries with backoff", deg1), ("DEG2", "degradation", "Circuit breaker per dependency", deg2),
    ("DEG3", "degradation", "Load shedding", deg3), ("DEG4", "degradation", "Tenant isolation", deg4),
    ("DEG5", "degradation", "Failure injection", deg5), ("DEG6", "degradation", "Progressive rollout with auto rollback", deg6),
]
TITLE = {c[0]: c[2] for c in CHECKS}
AREA_OF = {c[0]: c[1] for c in CHECKS}


def review(sid: str) -> dict:
    s = SERVICES[sid]
    items = []
    for cid, area, title, fn in CHECKS:
        st, detail, ev = fn(s)
        items.append({"id": cid, "area": area, "title": title, "status": st, "detail": detail, "evidence": ev, "blocker": cid in BLOCKERS})
    areas = {}
    for a in AREAS:
        scored = [i for i in items if i["area"] == a and i["status"] != "na"]
        areas[a] = round(100 * sum(POINTS[i["status"]] for i in scored) / len(scored))
    overall = round(sum(areas.values()) / len(areas))
    blockers = [i["id"] for i in items if i["blocker"] and i["status"] == "fail"]
    gaps = [i["id"] for i in items if i["status"] in ("fail", "partial")]
    if blockers:
        verdict = "not ready"
    elif gaps or overall < 85:
        verdict = "ready with conditions"
    else:
        verdict = "ready"
    return {"service": sid, "items": items, "areas": areas, "overall": overall, "verdict": verdict, "blockers": blockers, "gaps": gaps}
