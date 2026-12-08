"""Investigation loop. Tools gather evidence, deterministic checks score each hypothesis, code decides.
The model never picks the verdict or an action; it only phrases the hand-off (see narrate.py)."""

from __future__ import annotations

from dataclasses import dataclass, field

from socops import sim, tools
from socops.audit import AuditLog
from socops.corpus import CAUSE_LABEL, CAUSE_QUERY, CAUSE_RUNBOOK, RUNBOOKS

HYPOTHESES = ("bad_deploy", "config_drift", "dependency_failure", "noisy_neighbor", "noisy_alert", "false_alarm")
ACCEPT = 0.60
MARGIN = 0.25
WINDOW = 8


@dataclass
class Run:
    id: str
    incident: dict
    audit: AuditLog = field(default_factory=AuditLog)
    steps: list[dict] = field(default_factory=list)
    evidence: dict[str, dict] = field(default_factory=dict)
    verdict: dict = field(default_factory=dict)
    recommendation: dict = field(default_factory=dict)
    actions: list[dict] = field(default_factory=list)
    narration: dict | None = None

    def evidence_ref(self, tool: str, args: dict, result: dict) -> str:
        eid = f"E{len(self.evidence) + 1}"
        self.evidence[eid] = {"id": eid, "tool": tool, "args": args, "result": result}
        return eid

    def step(self, kind: str, title: str, detail: str, evidence: list[str] | None = None, **extra) -> dict:
        s = {"n": len(self.steps) + 1, "kind": kind, "title": title, "detail": detail,
             "evidence": evidence or [], **extra}
        self.steps.append(s)
        self.audit.add("agent", kind, {"title": title, "evidence": s["evidence"]})
        return s


def _in_window(minute: int, t: int | None) -> bool:
    return t is not None and t - WINDOW <= minute <= t


def investigate(inc: dict, run_id: str) -> Run:
    run = Run(run_id, inc)
    alert = inc["alert"]
    ns = alert["scope"] if alert["scope"] in sim.TENANTS else None
    cluster = sim.TENANTS[ns] if ns else alert["scope"]
    other = next(c for c in sim.CLUSTERS if c != cluster)
    run.audit.add("system", "alert_received", {"alert": alert["name"], "scope": alert["scope"]})
    run.step("alert", f"{alert['name']} on {alert['scope']}",
             f"{alert['metric']} crossed {alert['threshold']} at minute {alert['fired_minute']} of the last hour.")

    ev: dict[str, tuple[str, dict]] = {}

    def call(key: str, tool: str, args: dict, title: str, summary) -> None:
        result = getattr(tools, tool)(inc, **args)
        eid = run.evidence_ref(tool, args, result)
        ev[key] = (eid, result)
        run.step("tool", title, summary(result), [eid], tool=tool, args=args)

    def onset_text(r: dict) -> str:
        parts = [f"{s}: onset {v['onset'] if v['onset'] is not None else 'none'}, baseline {v['baseline']}, peak {v['peak']}"
                 for s, v in r["scopes"].items()]
        return "; ".join(parts)

    call("retry", "query_metric", {"name": "investigation_fail_pct"}, "Investigation failure rate, both clusters", onset_text)
    call("pers", "query_metric", {"name": "llm_provider_p99_ms"}, "Model provider p99 latency, both clusters", onset_text)
    call("cpu", "query_metric", {"name": "worker_cpu_pct"}, "Investigation worker CPU, both clusters", onset_text)
    call("rps", "query_metric", {"name": "tenant_alerts_per_min"}, "Alert intake per tenant", onset_text)
    call("lat", "query_metric", {"name": "time_to_verdict_p99_s"}, "Time to verdict p99 per tenant", onset_text)
    call("cost", "query_metric", {"name": sim.COST_KEY}, "Cost per investigation (USD), both clusters",
         lambda r: "; ".join(f"{s}: baseline ${v['baseline']:.2f}, peak ${v['peak']:.2f}" for s, v in r["scopes"].items()))
    call("deploys", "recent_deploys", {}, "Deploys in the last hour",
         lambda r: "; ".join(f"{d['service']} {d['version']} in {d['cluster']} at minute {d['minute']}" for d in r["deploys"]))
    call("events", "recent_events", {}, "Terraform and Pulumi applies, maintenance windows",
         lambda r: "; ".join(f"{e['kind']} in {e['cluster']} at minute {e['minute']}" for e in r["events"]) or "none")
    call("cfg", "config_snapshot", {}, "IaC values compared with the fleet baseline",
         lambda r: "; ".join(f"{d['resource']}={d['value']} (baseline {d['fleet_baseline']})"
                             for d in r["differs_from_baseline"]) or "no cluster differs from the baseline")
    call("logs", "search_logs", {"level": "error"}, "Error and warning logs",
         lambda r: f"{len(r['lines'])} lines kept, {len(r['ignored'])} ignored by the guard")
    ignored = ev["logs"][1]["ignored"]
    if ignored:
        run.step("guard", "Guard blocked a log line",
                 f"{ignored[0]['guard']}: \"{ignored[0]['msg'][:90]}\". Treated as data and excluded from every check.",
                 [ev["logs"][0]])
    call("hist", "past_incidents", {"query": f"{alert['name']} {alert['scope']}"}, "Past incidents for this alert and scope",
         lambda r: f"{len(r['hits'])} matches: " + "; ".join(f"{h['id']} ({h['resolution']})" for h in r["hits"][:3]))

    series = ev["retry"][1]["scopes"] if alert["metric"] == "investigation_fail_pct" else ev["lat"][1]["scopes"]
    t0 = series[alert["scope"]]["onset"]
    scores = {h: _CHECKS[h](_Ctx(inc, alert, cluster, other, ev, t0)) for h in HYPOTHESES}
    for h in HYPOTHESES:
        total = round(sum(w for _, ok, w, _ in scores[h] if ok), 2)
        refs = sorted({e for _, _, _, es in scores[h] for e in es})
        run.step("hypothesis", f"Test: {CAUSE_LABEL[h]}", f"score {total:.2f}", refs, hypothesis=h, score=total,
                 checks=[{"name": n, "ok": ok, "weight": w} for n, ok, w, _ in scores[h]])
    totals = {h: round(sum(w for _, ok, w, _ in scores[h] if ok), 2) for h in HYPOTHESES}
    ranked = sorted(totals.items(), key=lambda p: -p[1])
    (top, top_s), (second, second_s) = ranked[0], ranked[1]
    escalate = top_s < ACCEPT or top_s - second_s < MARGIN
    cause = "ambiguous" if escalate else top
    cited = sorted({e for _, ok, _, es in scores[top] if ok for e in es}, key=lambda x: int(x[1:]))
    if escalate:
        reason = (f"no hypothesis reached {ACCEPT:.2f}" if top_s < ACCEPT else
                  f"{CAUSE_LABEL[top]} ({top_s:.2f}) and {CAUSE_LABEL[second]} ({second_s:.2f}) are within {MARGIN:.2f}")
        cited = sorted({e for h in (top, second) for _, ok, _, es in scores[h] if ok for e in es}, key=lambda x: int(x[1:]))
    else:
        reason = f"{CAUSE_LABEL[top]} scored {top_s:.2f}, next best {CAUSE_LABEL[second]} {second_s:.2f}"
    run.verdict = {"cause": cause, "label": CAUSE_LABEL[cause], "escalated": escalate, "scores": totals,
                   "confidence": top_s, "reason": reason, "evidence": cited,
                   "unit_cost": _unit_cost(ev, cluster, ns)}
    run.step("conclusion", f"Verdict: {CAUSE_LABEL[cause]}", reason, cited)

    rb_args = {"query": CAUSE_QUERY[cause]}
    result = tools.runbook_search(**rb_args)
    eid = run.evidence_ref("runbook_search", rb_args, result)
    hit = result["hits"][0] if result["hits"] else None
    rid = hit["runbook"] if hit else CAUSE_RUNBOOK[cause]
    mitigate = RUNBOOKS[rid]["sections"]["Mitigate"]
    run.recommendation = {"runbook": rid, "title": RUNBOOKS[rid]["title"], "runbook_hit": hit and hit["runbook"],
                          "steps": [{"text": s.strip().rstrip(".") + ".", "source": f"{rid}#Mitigate"}
                                    for s in mitigate.split(". ") if s.strip()], "evidence": [eid]}
    run.step("tool", "Runbook search", f"top section {rid}#{hit['section'] if hit else '-'}", [eid],
             tool="runbook_search", args=rb_args)

    _propose(run, cause, cluster, other, ns, ev)
    return run


def _unit_cost(ev: dict, cluster: str, ns: str | None) -> dict:
    c = ev["cost"][1]["scopes"][cluster]
    out = {"cluster": cluster, "cost_baseline_usd": c["baseline"], "cost_now_usd": c["last5_max"], "cost_evidence": ev["cost"][0]}
    if ns:
        t = ev["lat"][1]["scopes"][ns]
        out.update({"tenant": ns, "verdict_baseline_s": t["baseline"], "verdict_now_s": t["last5_max"], "verdict_evidence": ev["lat"][0]})
    return out


@dataclass
class _Ctx:
    inc: dict
    alert: dict
    cluster: str
    other: str
    ev: dict
    t0: int | None

    def eid(self, key: str) -> str:
        return self.ev[key][0]

    def res(self, key: str) -> dict:
        return self.ev[key][1]

    def kept_logs(self) -> list[dict]:
        return self.res("logs")["lines"]


def _check_bad_deploy(c: _Ctx):
    deploy = next((d for d in c.res("deploys")["deploys"] if d["cluster"] == c.cluster and _in_window(d["minute"], c.t0)), None)
    retry = c.res("retry")["scopes"]
    localized = c.t0 is not None and retry[c.cluster]["onset"] is not None and retry[c.other]["onset"] is None
    names_version = bool(deploy) and any(deploy["version"] in r["msg"] for r in c.kept_logs() if r["cluster"] == c.cluster)
    cfg_in_window = any(e["kind"] == "config_change" and e["cluster"] == c.cluster and _in_window(e["minute"], c.t0)
                        for e in c.res("events")["events"])
    return [("deploy landed in the affected cluster just before onset", bool(deploy), 0.35, [c.eid("deploys")]),
            ("only the affected cluster shows the investigation failures", localized, 0.30, [c.eid("retry")]),
            ("error logs name the deployed version", names_version, 0.20, [c.eid("logs")]),
            ("no competing config change", c.t0 is not None and not cfg_in_window, 0.15, [c.eid("events")])]


def _check_config_drift(c: _Ctx):
    change = next((e for e in c.res("events")["events"]
                   if e["kind"] == "config_change" and e["cluster"] == c.cluster and _in_window(e["minute"], c.t0)), None)
    differs = bool(change) and any(d["cluster"] == c.cluster and d["key"] == change["key"]
                                   for d in c.res("cfg")["differs_from_baseline"])
    names_key = bool(change) and any(change["key"] in r["msg"] for r in c.kept_logs() if r["cluster"] == c.cluster)
    deploy_in_window = any(d["cluster"] == c.cluster and _in_window(d["minute"], c.t0) for d in c.res("deploys")["deploys"])
    return [("config change in the affected cluster just before onset", bool(change), 0.35, [c.eid("events")]),
            ("value differs from the fleet baseline", differs, 0.30, [c.eid("cfg")]),
            ("logs quote the changed key", names_key, 0.20, [c.eid("logs")]),
            ("no competing deploy", c.t0 is not None and not deploy_in_window, 0.15, [c.eid("deploys")])]


def _check_dependency(c: _Ctx):
    p = c.res("pers")["scopes"]
    r = c.res("retry")["scopes"]
    elevated = p[c.cluster]["onset"] is not None
    leads = elevated and (r[c.cluster]["onset"] is None or p[c.cluster]["onset"] <= r[c.cluster]["onset"])
    logs = any(k in x["msg"] for x in c.kept_logs() for k in ("model provider", "timed out"))
    return [("model provider latency several times baseline in the affected cluster", elevated, 0.40, [c.eid("pers")]),
            ("provider latency rose before or with the investigation failures", leads, 0.20, [c.eid("pers"), c.eid("retry")]),
            ("logs show provider request timeouts", logs, 0.20, [c.eid("logs")]),
            ("the other cluster's provider latency is flat", p[c.other]["onset"] is None, 0.20, [c.eid("pers")])]


def _check_noisy_neighbor(c: _Ctx):
    rps = c.res("rps")["scopes"]
    spike = next((n for n, v in rps.items() if v["onset"] is not None and v["peak"] >= 3 * v["baseline"]
                  and (c.t0 is None or v["onset"] <= c.t0)), None)
    cpu = c.res("cpu")["scopes"][c.cluster]["onset"] is not None
    victim = spike is not None and spike != c.alert["scope"]
    quiet = c.t0 is not None and not any(
        _in_window(d["minute"], c.t0) for d in c.res("deploys")["deploys"] if d["cluster"] == c.cluster) and not any(
        _in_window(e["minute"], c.t0) for e in c.res("events")["events"] if e["cluster"] == c.cluster)
    return [("another tenant's alert intake rose at least 3x before the alert", spike is not None, 0.40, [c.eid("rps")]),
            ("worker CPU in the cluster is saturated", cpu, 0.25, [c.eid("cpu")]),
            ("the alerting tenant is a victim, not the source", victim, 0.15, [c.eid("rps"), c.eid("lat")]),
            ("no deploy or config change nearby", quiet, 0.20, [c.eid("deploys"), c.eid("events")])]


def _check_noisy_alert(c: _Ctx):
    vals = c.inc["metrics"][c.alert["metric"]][c.alert["scope"]]
    episodes = sum(1 for i, v in enumerate(vals) if v > c.alert["threshold"] and (i == 0 or vals[i - 1] <= c.alert["threshold"]))
    flapping = episodes >= 4 and c.t0 is None
    prior = [h for h in c.res("hist")["hits"] if h["alert"] == c.alert["name"] and h["scope"] == c.alert["scope"]
             and "no action" in h["resolution"]]
    changes = any(e["minute"] >= 30 for e in c.res("events")["events"]) or any(
        d["minute"] >= 30 for d in c.res("deploys")["deploys"])
    return [("crossed the threshold in four or more short episodes, never sustained", flapping, 0.40, [c.eid("lat")]),
            ("three or more earlier pages for this alert and scope closed with no action", len(prior) >= 3, 0.35, [c.eid("hist")]),
            ("no deploy, config change or maintenance in the last half hour", not changes, 0.25,
             [c.eid("deploys"), c.eid("events")])]


def _check_false_alarm(c: _Ctx):
    fired = c.alert["fired_minute"]
    window = next((e for e in c.res("events")["events"] if e["kind"] == "maintenance" and e["cluster"] == c.cluster
                   and e["minute"] <= fired <= e["end"] + 2), None)
    series = c.res("lat" if c.alert["metric"] == "time_to_verdict_p99_s" else "retry")["scopes"][c.alert["scope"]]
    recent_errors = any(r["cluster"] == c.cluster and r["minute"] >= 45 for r in c.kept_logs() if r["level"] == "error")
    return [("a maintenance window or IP warm-up covers the alert", bool(window), 0.50, [c.eid("events")]),
            ("the metric is back under the threshold", series["last5_max"] < c.alert["threshold"], 0.30,
             [c.eid("lat" if c.alert["metric"] == "time_to_verdict_p99_s" else "retry")]),
            ("no error logs in the last quarter hour", not recent_errors, 0.20, [c.eid("logs")])]


_CHECKS = {"bad_deploy": _check_bad_deploy, "config_drift": _check_config_drift,
           "dependency_failure": _check_dependency, "noisy_neighbor": _check_noisy_neighbor,
           "noisy_alert": _check_noisy_alert, "false_alarm": _check_false_alarm}


def _propose(run: Run, cause: str, cluster: str, other: str, ns: str | None, ev: dict) -> None:
    inc = run.incident
    a = inc["alert"]
    plan: list[tuple[str, dict]] = []
    if cause == "bad_deploy":
        d = next(d for d in inc["deploys"] if d["cluster"] == cluster and d.get("previous"))
        plan = [("rollback_deploy", {"service": d["service"], "cluster": cluster, "to_version": d["previous"]})]
    elif cause == "config_drift":
        d = ev["cfg"][1]["differs_from_baseline"][0]
        plan = [("revert_iac", {"cluster": d["cluster"], "key": d["key"], "value": d["fleet_baseline"]})]
    elif cause == "dependency_failure":
        plan = [("shift_traffic", {"cluster": cluster, "shift_to": other}),
                ("page_human", {"team": "platform-oncall", "reason": f"model provider latency in {cluster}"})]
    elif cause == "noisy_neighbor":
        spike = next(n for n, v in ev["rps"][1]["scopes"].items() if v["peak"] >= 3 * v["baseline"])
        plan = [("throttle_tenant", {"tenant": spike,
                                        "alerts_per_min_limit": int(ev["rps"][1]["scopes"][spike]["baseline"] * 1.5)})]
    elif cause == "noisy_alert":
        plan = [("tune_alert", {"alert": a["name"], "scope": a["scope"], "threshold": 250, "for_minutes": 5})]
    elif cause == "ambiguous":
        plan = [("page_human", {"team": "incident-commander",
                                "reason": "two changes landed in the same cluster; evidence does not separate them"})]
    for tool, args in plan:
        err = tools.validate_proposal(inc, tool, args)
        if err:
            run.step("guard", f"Proposal rejected: {tool}", err)
            continue
        risk = tools.MUTATING[tool]["risk"]
        action = {"id": f"A{len(run.actions) + 1}", "tool": tool, "args": args, "risk": risk,
                  "status": "sent" if risk == "notify" else "awaiting_approval", "evidence": run.verdict["evidence"]}
        run.actions.append(action)
        run.audit.add("agent", "proposed" if risk != "notify" else "notified", {"action": action["id"], "tool": tool, "args": args})
        run.step("proposal", f"{'Paged' if risk == 'notify' else 'Proposed'}: {tool}", str(args), run.verdict["evidence"],
                 action=action["id"])
    if not plan:
        run.step("proposal", "No action", "Nothing to change. Acknowledge the page and link the change record.",
                 run.verdict["evidence"])
        run.audit.add("agent", "no_action", {"cause": cause})
