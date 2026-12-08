"""Production-readiness rubric. Every verdict is computed from the customer's values, infra facts and traces."""

from __future__ import annotations

import re
from collections.abc import Callable
from typing import Any

SECRET_NAME = re.compile(r"(KEY|TOKEN|SECRET|PASSWORD)", re.I)
ZONE_KEY = "topology.kubernetes.io/zone"
OWNERS = {"INF": "Platform engineer", "SEC": "Security engineer", "OBS": "Platform engineer", "AGT": "Agent engineer"}


def trace_stats(traces: list[dict[str, Any]]) -> dict[str, Any]:
    spans = [s for t in traces for s in t["spans"]]
    tools = [s for s in spans if s["kind"] == "tool"]
    bad_tools = [s for s in tools if s["status"] == "error" and not s.get("handled", False)]
    retr = [s for s in spans if s["kind"] == "retriever"]
    empty = [s for s in retr if s.get("hits", 0) == 0]
    lost = [s for s in spans if s.get("error") == "thread_not_found"]
    looped = [t for t in traces if t["outcome"] == "recursion_limit"]
    lat = sorted(t["ms"] for t in traces)
    p95 = lat[min(len(lat) - 1, int(0.95 * len(lat)))] if lat else 0
    return {
        "n": len(traces),
        "unhandled_tool_error_rate": len(bad_tools) / len(tools) if tools else 0.0,
        "unhandled_tool_spans": [s["id"] for s in bad_tools],
        "empty_retrieval_rate": len(empty) / len(retr) if retr else 0.0,
        "empty_retrieval_spans": [s["id"] for s in empty],
        "lost_thread_spans": [s["id"] for s in lost],
        "recursion_limit_rate": len(looped) / len(traces) if traces else 0.0,
        "recursion_limit_traces": [t["id"] for t in looped],
        "p95_ms": p95,
    }


def min_replicas(v: dict[str, Any]) -> int:
    a = v.get("autoscaling") or {}
    return int(a.get("minReplicas", 1)) if a.get("enabled") else int(v.get("replicaCount", 1))


def literal_secrets(v: dict[str, Any]) -> list[str]:
    return [k for k, val in (v.get("env") or {}).items() if SECRET_NAME.search(k) and val]


def _sample(ids: list[str], k: int = 4) -> list[str]:
    return [f"trace span {i}" for i in ids[:k]] + ([f"+{len(ids) - k} more"] if len(ids) > k else [])


Result = tuple[bool, str, list[str]]
Fn = Callable[[dict[str, Any], dict[str, Any], dict[str, Any], dict[str, Any]], Result]


def _zones(v, i, a, s) -> Result:
    spread = any(c.get("topologyKey") == ZONE_KEY for c in v.get("topologySpreadConstraints") or [])
    z = i.get("node_pool_zones", 1)
    if not spread:
        return False, "No zone spread: all replicas can land in one zone.", ["values.topologySpreadConstraints"]
    if z < 3:
        return False, f"Zone spread is set but the node pool spans {z} zone(s); it cannot be satisfied.", [
            "values.topologySpreadConstraints", f"infra.node_pool_zones={z}"]
    return True, f"Replicas spread across {z} zones.", []


def _replicas(v, i, a, s) -> Result:
    n = min_replicas(v)
    return n >= 3, f"Minimum replicas is {n}; three are needed to lose a zone or a node and still serve.", [
        "values.replicaCount" if not (v.get("autoscaling") or {}).get("enabled") else "values.autoscaling.minReplicas"]


def _hpa(v, i, a, s) -> Result:
    on = bool((v.get("autoscaling") or {}).get("enabled"))
    return on, "Autoscaling is " + ("on." if on else "off: month-end load cannot add replicas."), ["values.autoscaling.enabled"]


def _pdb(v, i, a, s) -> Result:
    on = bool((v.get("podDisruptionBudget") or {}).get("enabled"))
    return on, "Disruption budget " + ("set." if on else "missing: a node drain can take every replica at once."), [
        "values.podDisruptionBudget.enabled"]


def _res(v, i, a, s) -> Result:
    r = v.get("resources") or {}
    ok = bool((r.get("requests") or {}).get("memory") and (r.get("limits") or {}).get("memory"))
    return ok, "Memory requests and limits " + ("set." if ok else "missing: the scheduler and autoscaler have nothing to size on."), [
        "values.resources"]


def _probes(v, i, a, s) -> Result:
    p = v.get("probes") or {}
    ok = bool(p.get("liveness") and p.get("readiness"))
    return ok, "Liveness and readiness probes " + ("set." if ok else "missing."), ["values.probes"]


def _db_ha(v, i, a, s) -> Result:
    ok = bool((i.get("db") or {}).get("multi_az"))
    return ok, "Database " + ("is multi-AZ." if ok else "is a single instance: a zone loss is an outage."), ["infra.db.multi_az"]


def _backup(v, i, a, s) -> Result:
    db = i.get("db") or {}
    days, tested = db.get("backup_retention_days", 0), db.get("restore_tested", False)
    ok = days >= 7 and tested
    why = []
    if days < 7:
        why.append(f"retention is {days} day(s), 7 needed")
    if not tested:
        why.append("no restore has been tested")
    return ok, "Backups ok." if ok else "Backups: " + "; ".join(why) + ".", [
        "infra.db.backup_retention_days", "infra.db.restore_tested"]


def _dr(v, i, a, s) -> Result:
    r = i.get("secondary_region")
    return bool(r), ("Secondary region " + r + "." if r else "No secondary region: a regional failure has no recovery path."), [
        "infra.secondary_region"]


def _secrets(v, i, a, s) -> Result:
    lit = literal_secrets(v)
    ok = not lit and bool((v.get("secrets") or {}).get("existingSecret"))
    if lit:
        return False, f"Secret value in plain values: {', '.join(lit)}. Treat it as leaked and rotate.", [
            f"values.env.{k}" for k in lit]
    return ok, "Secrets come from a Kubernetes secret." if ok else "No secret reference configured.", ["values.secrets"]


def _sso(v, i, a, s) -> Result:
    au = v.get("auth") or {}
    ok = bool((au.get("sso") or {}).get("enabled") and (au.get("sso") or {}).get("issuer") and (au.get("rbac") or {}).get("enabled"))
    return ok, "SSO and RBAC " + ("on." if ok else "not fully configured."), ["values.auth"]


def _tls(v, i, a, s) -> Result:
    ok = bool(((v.get("ingress") or {}).get("tls") or {}).get("enabled"))
    return ok, "Ingress TLS " + ("on." if ok else "off: traffic is plain HTTP."), ["values.ingress.tls.enabled"]


def _obs(v, i, a, s) -> Result:
    o = v.get("otel") or {}
    ok = bool(o.get("enabled") and o.get("endpoint"))
    return ok, "Tracing and metrics export " + ("on." if ok else "off: no way to see these runs in production."), ["values.otel"]


def _ckpt(v, i, a, s) -> Result:
    c = v.get("checkpointer") or {}
    n = min_replicas(v)
    if c.get("type") == "postgres" and c.get("dsnSecretRef"):
        return True, "Thread state is stored in Postgres.", []
    lost = s["lost_thread_spans"]
    ev = ["values.checkpointer.type=" + str(c.get("type", "unset"))] + (_sample(lost) if lost else [])
    extra = f" {len(lost)} request(s) failed with thread_not_found after landing on another replica." if lost else ""
    return False, f"Thread state is held in process memory with {n} replica(s): it is lost on restart and not shared.{extra}", ev


def _eval_gate(v, i, a, s) -> Result:
    gates = (v.get("ci") or {}).get("evalGates") or []
    ok = bool(a.get("eval_in_ci")) and a.get("eval_cases", 0) >= 50 and bool(gates)
    why = []
    if a.get("eval_cases", 0) < 50:
        why.append(f"{a.get('eval_cases', 0)} eval cases (50 needed)")
    if not a.get("eval_in_ci"):
        why.append("evals do not run in CI")
    if not gates:
        why.append("no release gate")
    return ok, "Eval gate in place." if ok else "No enforced eval: " + ", ".join(why) + ".", ["agent.eval_cases", "agent.eval_in_ci", "values.ci.evalGates"]


def _prompt_ab(v, i, a, s) -> Result:
    ok = bool(a.get("prompt_versions_compared"))
    return ok, "Prompt versions are compared before release." if ok else "Prompt changes ship without a side-by-side comparison.", [
        "agent.prompt_versions_compared"]


def _tool_err(v, i, a, s) -> Result:
    r = s["unhandled_tool_error_rate"]
    return r < 0.02, f"{r:.0%} of tool calls fail without retry or fallback (limit 2%).", _sample(s["unhandled_tool_spans"]) if r >= 0.02 else []


def _loop(v, i, a, s) -> Result:
    r = s["recursion_limit_rate"]
    return r < 0.01, f"{r:.0%} of runs hit the recursion limit (limit 1%).", [f"trace {t}" for t in s["recursion_limit_traces"][:4]] if r >= 0.01 else []


def _latency(v, i, a, s) -> Result:
    b = a.get("latency_budget_ms", 9000)
    return s["p95_ms"] <= b, f"p95 latency {s['p95_ms']} ms against a {b} ms budget.", ["traces.p95", "agent.latency_budget_ms"] if s["p95_ms"] > b else []


def _rag(v, i, a, s) -> Result:
    r = s["empty_retrieval_rate"]
    return r < 0.10, f"{r:.0%} of retrievals return nothing (limit 10%).", _sample(s["empty_retrieval_spans"]) if r >= 0.10 else []


CHECKS: list[dict[str, Any]] = [
    {"id": "INF-ZONES", "domain": "Infrastructure", "title": "Replicas spread across three zones", "sev": "high", "w": 3, "scope": "artifact", "fn": _zones},
    {"id": "INF-REPLICAS", "domain": "Infrastructure", "title": "At least three replicas", "sev": "high", "w": 3, "scope": "artifact", "fn": _replicas},
    {"id": "INF-HPA", "domain": "Infrastructure", "title": "Autoscaling on", "sev": "medium", "w": 2, "scope": "artifact", "fn": _hpa},
    {"id": "INF-PDB", "domain": "Infrastructure", "title": "Pod disruption budget", "sev": "medium", "w": 2, "scope": "artifact", "fn": _pdb},
    {"id": "INF-RES", "domain": "Infrastructure", "title": "Resource requests and limits", "sev": "medium", "w": 2, "scope": "artifact", "fn": _res},
    {"id": "INF-PROBES", "domain": "Infrastructure", "title": "Health probes", "sev": "low", "w": 1, "scope": "artifact", "fn": _probes},
    {"id": "INF-DB-HA", "domain": "Infrastructure", "title": "Highly available database", "sev": "high", "w": 3, "scope": "infra", "fn": _db_ha},
    {"id": "INF-DB-BACKUP", "domain": "Infrastructure", "title": "Backups retained and restore tested", "sev": "high", "w": 3, "scope": "infra", "fn": _backup},
    {"id": "INF-DR", "domain": "Infrastructure", "title": "Disaster recovery region", "sev": "medium", "w": 2, "scope": "infra", "fn": _dr},
    {"id": "SEC-SECRETS", "domain": "Security", "title": "Secrets kept out of values", "sev": "high", "w": 3, "scope": "artifact", "fn": _secrets},
    {"id": "SEC-SSO-RBAC", "domain": "Security", "title": "SSO and RBAC", "sev": "medium", "w": 2, "scope": "artifact", "fn": _sso},
    {"id": "SEC-TLS", "domain": "Security", "title": "TLS on ingress", "sev": "medium", "w": 2, "scope": "artifact", "fn": _tls},
    {"id": "OBS-TELEMETRY", "domain": "Observability", "title": "Traces and metrics exported", "sev": "medium", "w": 2, "scope": "artifact", "fn": _obs},
    {"id": "AGT-CKPT", "domain": "Agent", "title": "Durable shared thread state", "sev": "high", "w": 3, "scope": "artifact", "fn": _ckpt},
    {"id": "AGT-EVAL-GATE", "domain": "Agent", "title": "Eval gate on release", "sev": "high", "w": 3, "scope": "agent", "fn": _eval_gate},
    {"id": "AGT-PROMPT-AB", "domain": "Agent", "title": "Prompt A/B before release", "sev": "low", "w": 1, "scope": "agent", "fn": _prompt_ab},
    {"id": "AGT-TOOL-ERR", "domain": "Agent", "title": "Tool errors handled", "sev": "high", "w": 3, "scope": "traces", "fn": _tool_err},
    {"id": "AGT-LOOP", "domain": "Agent", "title": "No runaway loops", "sev": "medium", "w": 2, "scope": "traces", "fn": _loop},
    {"id": "AGT-LATENCY", "domain": "Agent", "title": "p95 latency within budget", "sev": "medium", "w": 2, "scope": "traces", "fn": _latency},
    {"id": "AGT-RAG", "domain": "Agent", "title": "Retrieval returns results", "sev": "medium", "w": 2, "scope": "traces", "fn": _rag},
]
BY_ID = {c["id"]: c for c in CHECKS}


def assess(values: dict[str, Any], infra: dict[str, Any], agent: dict[str, Any], traces: list[dict[str, Any]]) -> dict[str, Any]:
    stats = trace_stats(traces)
    results = []
    for c in CHECKS:
        ok, detail, evidence = c["fn"](values, infra, agent, stats)
        results.append({
            "id": c["id"], "domain": c["domain"], "title": c["title"], "severity": c["sev"],
            "weight": c["w"], "scope": c["scope"], "passed": ok, "detail": detail, "evidence": evidence,
        })
    total = sum(r["weight"] for r in results)
    got = sum(r["weight"] for r in results if r["passed"])
    domains: dict[str, dict[str, int]] = {}
    for r in results:
        d = domains.setdefault(r["domain"], {"got": 0, "total": 0})
        d["total"] += r["weight"]
        d["got"] += r["weight"] if r["passed"] else 0
    return {
        "score": round(100 * got / total),
        "domains": {k: round(100 * d["got"] / d["total"]) for k, d in domains.items()},
        "checks": results,
        "failed": [r for r in results if not r["passed"]],
        "stats": {k: v for k, v in stats.items() if not k.endswith("spans") and k != "recursion_limit_traces"},
    }


NOTE_SIGNALS = [
    (re.compile(r"single (region|zone|node pool)|one node pool|one zone", re.I), "high", "Single point of failure named in the notes."),
    (re.compile(r"pasted|by hand|whoever", re.I), "medium", "Manual, unaudited step named in the notes."),
    (re.compile(r"never (been )?(restored|tested)|nobody has restored|daily snapshot", re.I), "high", "Recovery has not been exercised."),
    (re.compile(r"no comparison|directly", re.I), "medium", "Changes reach production without review."),
    (re.compile(r"never revisited|during the pilot", re.I), "low", "Pilot-era setting still in production."),
    (re.compile(r"starts over|nothing was found|times out", re.I), "medium", "A user-visible failure is reported."),
]


def note_risks(notes: list[dict[str, str]]) -> list[dict[str, Any]]:
    out = []
    for n in notes:
        for rx, sev, text in NOTE_SIGNALS:
            if rx.search(n["text"]):
                out.append({"severity": sev, "text": text, "sources": [f"note {n['id']}"], "quote": n["text"]})
    return out


def owner_for(check_id: str) -> str:
    return OWNERS[check_id.split("-")[0]]
