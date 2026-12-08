"""Investigation agent. Code gathers evidence with read-only tools and scores hypotheses;
a model may only narrate the result afterwards (see narrate.py)."""

from __future__ import annotations

from dataclasses import dataclass

from . import runbooks
from .telemetry import Incident

ONSET_WINDOW = 20
MIN_SCORE = 4.0

HYPOTHESES = {
    "bad_deploy": "A recent deployment broke provisioning",
    "capacity_saturation": "The provisioning node pool is out of capacity",
    "dependency_failure": "A downstream dependency (analytics store) is down",
    "config_drift": "Infrastructure drifted from Terraform state",
    "noisy_alert": "The alert is flapping but customers are unaffected",
    "false_alarm": "A planned load test caused the spike",
}


@dataclass
class Check:
    text: str
    weight: float
    passed: bool
    evidence: list[str]


def _stat(series: list[float], onset: int) -> dict:
    pre = series[: max(onset - 8, 1)]
    post = series[onset:]
    base = sum(pre) / len(pre)
    peak_hi, peak_lo = max(post), min(post)
    return {"baseline": round(base, 4), "max_after": round(peak_hi, 4),
            "min_after": round(peak_lo, 4), "last": series[-1]}


class Tools:
    """Read-only tools. Each call returns (summary, evidence ids)."""

    def __init__(self, inc: Incident) -> None:
        self.inc = inc

    def metric(self, name: str) -> tuple[dict, list[str]]:
        s = _stat(self.inc.metrics[name], self.inc.onset)
        return s, [f"m:{name}"]

    def deploys(self) -> tuple[list[dict], list[str]]:
        lo = self.inc.onset - ONSET_WINDOW
        rows = [d for d in self.inc.deploys if lo <= d["t"] <= self.inc.onset + 1]
        return rows, [d["id"] for d in rows]

    def logs(self, level: str | None = None, component: str | None = None,
             contains: str | None = None, after: int = 0) -> tuple[list[dict], list[str]]:
        rows = [r for r in self.inc.logs if r["t"] >= after
                and (level is None or r["level"] == level)
                and (component is None or r["component"] == component)
                and (contains is None or contains in r["msg"])]
        return rows, [r["id"] for r in rows]

    def traces(self) -> tuple[list[dict], list[str]]:
        rows = [t for t in self.inc.traces if not t["ok"]]
        return rows, [t["id"] for t in rows]

    def slow_steps(self, over_ms: int = 9000) -> tuple[list[dict], list[str]]:
        rows = [t for t in self.inc.traces
                if any(s["ms"] > over_ms and s["status"] == "ok" for s in t["spans"])]
        return rows, [t["id"] for t in rows]

    def annotations(self) -> tuple[list[dict], list[str]]:
        return self.inc.annotations, [a["id"] for a in self.inc.annotations]

    def drift(self) -> tuple[list[dict], list[str]]:
        return self.inc.drift, [x["id"] for x in self.inc.drift]

    def alert_flaps(self) -> tuple[int, list[str]]:
        a = self.inc.metrics["alert_firing"]
        n = sum(1 for i in range(1, len(a)) if a[i] == 1.0 and a[i - 1] == 0.0)
        return n, ["m:alert_firing"]


def _failed_step_names(tr: list[dict]) -> set[str]:
    return {s["step"] for t in tr for s in t["spans"] if s["status"] == "error"}


def investigate(inc: Incident) -> dict:
    tools = Tools(inc)
    steps: list[dict] = []

    def call(tool: str, args: str, out: tuple, note: str) -> tuple:
        steps.append({"n": len(steps) + 1, "tool": tool, "args": args, "note": note,
                      "evidence": out[1]})
        return out

    succ = call("query_metric", "success_rate", tools.metric("success_rate"),
                "baseline vs worst value after onset")
    p95 = call("query_metric", "p95_provision_s", tools.metric("p95_provision_s"),
               "provisioning latency")
    cpu = call("query_metric", "node_cpu_util", tools.metric("node_cpu_util"), "node pool cpu")
    pend = call("query_metric", "pods_pending", tools.metric("pods_pending"), "pending pods")
    chup = call("query_metric", "clickhouse_up", tools.metric("clickhouse_up"),
                "analytics store health")
    drm = call("query_metric", "tf_drift_resources", tools.metric("tf_drift_resources"),
               "drifted Terraform resources")
    dep = call("list_deploys", f"last {ONSET_WINDOW} min before onset", tools.deploys(),
               "deploy events near onset")
    errs = call("search_logs", "level=ERROR", tools.logs(level="ERROR"), "error log lines")
    sched = call("search_logs", "FailedScheduling", tools.logs(contains="FailedScheduling"),
                 "scheduler messages")
    tfl = call("search_logs", "drift detected", tools.logs(contains="drift detected"),
               "terraform messages")
    fails = call("get_traces", "failed runs", tools.traces(), "which step failed per tenant")
    slow = call("get_traces", "slow but successful steps", tools.slow_steps(),
                "steps over 9 s that still passed")
    ann = call("get_annotations", "all", tools.annotations(), "planned work in the window")
    flaps = call("alert_history", inc.alert["name"], tools.alert_flaps(),
                 "times the alert fired from clear")

    s_succ, s_p95, s_cpu = succ[0], p95[0], cpu[0]
    failed_steps = _failed_step_names(fails[0])
    deploy_rows = dep[0]
    impact = s_succ["min_after"] < 0.96
    healthy = s_succ["min_after"] >= 0.96

    def deploy_errors(d: dict) -> tuple[bool, list[str]]:
        rows, ev = tools.logs(level="ERROR", component=d["component"], after=d["t"])
        return bool(rows), ev

    checks: dict[str, list[Check]] = {h: [] for h in HYPOTHESES}

    bd = checks["bad_deploy"]
    de_ok, de_ev = (False, [])
    d_ev: list[str] = []
    for d in deploy_rows:
        ok, ev = deploy_errors(d)
        d_ev += [d["id"]]
        if ok:
            de_ok, de_ev = True, ev + [d["id"]]
    bd.append(Check("a deploy landed in the 20 minutes before onset", 2, bool(deploy_rows), d_ev))
    bd.append(Check("that component logs errors after the deploy", 3, de_ok, de_ev))
    bd.append(Check("success rate dropped after onset", 1, impact, succ[1]))

    cs = checks["capacity_saturation"]
    cs.append(Check("node cpu above 90% after onset (was normal before)",
                    2, s_cpu["max_after"] >= 0.9 and s_cpu["baseline"] < 0.8, cpu[1]))
    cs.append(Check("pods pending above 5", 2, pend[0]["max_after"] > 5, pend[1]))
    cs.append(Check("scheduler reports insufficient cpu", 2, bool(sched[0]), sched[1]))
    cs.append(Check("slow successful steps (queueing, not errors)", 1,
                    bool(slow[0]) and s_p95["max_after"] > 1.8 * s_p95["baseline"], slow[1]))

    df = checks["dependency_failure"]
    df.append(Check("analytics store reported down", 2, chup[0]["min_after"] < 0.5, chup[1]))
    df.append(Check("traces fail at the schema step with connection refused", 2,
                    "init_schema" in failed_steps and any(
                        "connection refused" in s["error"] for t in fails[0] for s in t["spans"]),
                    fails[1]))
    df.append(Check("no deploy to the analytics store in the window", 1,
                    not any(d["component"] == "clickhouse" for d in deploy_rows), dep[1]))
    df.append(Check("error logs name the analytics store", 1,
                    any(r["component"] == "clickhouse" for r in errs[0]), errs[1]))

    cd = checks["config_drift"]
    cd.append(Check("Terraform reports drifted resources", 2, drm[0]["max_after"] > 0, drm[1]))
    cd.append(Check("apply fails with 403 permission denied", 2,
                    any("403" in s["error"] for t in fails[0] for s in t["spans"]), fails[1]))
    cd.append(Check("log says drift detected", 2, bool(tfl[0]), tfl[1]))
    cd.append(Check("drift was a console change, not a pipeline change", 1,
                    bool(tools.drift()[0]) and all(x["changed_by"] == "console"
                                                   for x in tools.drift()[0]), tools.drift()[1]))

    na = checks["noisy_alert"]
    na.append(Check("alert fired from clear four or more times", 3, flaps[0] >= 4, flaps[1]))
    na.append(Check("success rate stayed within SLO", 2,
                    s_succ["min_after"] >= inc.slo_success - 0.01, succ[1]))
    na.append(Check("no ERROR log lines in the window", 1, not errs[0], errs[1]))

    fa = checks["false_alarm"]
    planned = [a for a in ann[0] if "load test" in a["text"]
               and abs(a["t"] - inc.onset) <= 3]
    fa.append(Check("a planned load test starts at onset", 3, bool(planned), ann[1]))
    fa.append(Check("latency and success rate recovered without intervention", 2,
                    healthy and s_p95["last"] < 1.3 * s_p95["baseline"]
                    and s_succ["last"] >= 0.985, p95[1] + succ[1]))
    fa.append(Check("no ERROR log lines in the window", 1, not errs[0], errs[1]))

    ranked = []
    for h, cl in checks.items():
        score = sum(c.weight for c in cl if c.passed)
        ranked.append({"hypothesis": h, "label": HYPOTHESES[h], "score": score,
                       "max": sum(c.weight for c in cl),
                       "checks": [{"text": c.text, "weight": c.weight, "passed": c.passed,
                                   "evidence": c.evidence} for c in cl]})
    ranked.sort(key=lambda r: -r["score"])
    top, second = ranked[0], ranked[1]
    if top["score"] < MIN_SCORE or top["score"] - second["score"] < 1:
        root, confidence = "inconclusive", 0.0
    else:
        root = top["hypothesis"]
        confidence = round(top["score"] / top["max"], 2)

    query = " ".join(c["text"] for c in top["checks"] if c["passed"]) or inc.alert["text"]
    query += " " + " ".join(HYPOTHESES.get(root, "").split())
    refs = runbooks.INDEX.search(query, 3) if root != "inconclusive" else []
    steps.append({"n": len(steps) + 1, "tool": "search_runbooks", "args": HYPOTHESES.get(root, "no hypothesis"),
                  "note": "BM25 over runbook sections", "evidence": [r["id"] for r in refs]})
    evidence = sorted({e for c in top["checks"] if c["passed"] for e in c["evidence"]})
    return {
        "scenario": inc.scenario, "seed": inc.seed, "root_cause": root,
        "root_cause_label": HYPOTHESES.get(root, "No hypothesis scored high enough: needs a human"),
        "confidence": confidence, "hypotheses": ranked, "steps": steps,
        "evidence": evidence, "runbooks": refs,
        "action": propose(root, inc),
    }


def propose(root: str, inc: Incident) -> dict | None:
    if root in ("false_alarm", "inconclusive"):
        return None
    if root == "bad_deploy":
        d = max((d for d in inc.deploys if d["component"] == "kong-gateway"),
                key=lambda d: d["t"])
        return {"kind": "rollback_deploy", "target": f"kong-gateway {d['version']}",
                "params": {"component": "kong-gateway", "to": d["previous"]},
                "summary": f"Roll kong-gateway back from {d['version']} to {d['previous']}"}
    if root == "capacity_saturation":
        return {"kind": "scale_node_pool", "target": "provisioning-pool",
                "params": {"pool": "provisioning-pool", "max_nodes": 8},
                "summary": "Raise provisioning-pool max size from 6 to 8 nodes"}
    if root == "dependency_failure":
        return {"kind": "failover_replica", "target": "clickhouse-replica-2",
                "params": {"from": "clickhouse-replica-2", "to": "clickhouse-replica-1"},
                "summary": "Fail schema writes over from replica-2 to replica-1"}
    if root == "config_drift":
        return {"kind": "terraform_reconcile", "target": "google_project_iam_member.provisioner_sa",
                "params": {"resources": [x["resource"] for x in inc.drift]},
                "summary": "Run a reconciling terraform apply for the drifted resources"}
    return {"kind": "tune_alert", "target": inc.alert["name"],
            "params": {"for_minutes": 10, "hysteresis": True},
            "summary": f"Require {inc.alert['name']} to hold for 10 minutes before it fires"}
