"""Investigation loop. Tools gather evidence, deterministic checks score each hypothesis, code decides.
The model never picks the verdict or an action; it only phrases the hand-off (see narrate.py)."""

from __future__ import annotations

from dataclasses import dataclass, field

from scanops import sim, tools
from scanops.audit import AuditLog
from scanops.corpus import CAUSE_LABEL, CAUSE_QUERY, CAUSE_RUNBOOK, RUNBOOKS

HYPOTHESES = ("bad_deploy", "config_drift", "dependency_failure", "queue_saturation", "noisy_alert", "false_alarm")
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
    region = alert["scope"]
    other = next(c for c in sim.REGIONS if c != region)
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

    call("retry", "query_metric", {"name": "scan_fail_pct"}, "Scan failure rate, both regions", onset_text)
    call("lat", "query_metric", {"name": "scan_p95_s"}, "Scan p95 latency (SLO 30 s), both regions", onset_text)
    call("queue", "query_metric", {"name": "queue_depth"}, "Queue depth, both regions", onset_text)
    call("workers", "query_metric", {"name": "worker_count"}, "Scan workers running, both regions", onset_text)
    call("cpu", "query_metric", {"name": "worker_cpu_pct"}, "Worker CPU, both regions", onset_text)
    call("pers", "query_metric", {"name": "pg_write_p99_ms"}, "Postgres write p99 latency, both regions", onset_text)
    call("cost", "query_metric", {"name": "cost_per_scan_usd"}, "Cost per scan (USD), both regions", onset_text)
    call("rps", "query_metric", {"name": "source_jobs_s"}, "Scan jobs per second by source", onset_text)
    call("deploys", "recent_deploys", {}, "Deploys in the last hour",
         lambda r: "; ".join(f"{d['service']} {d['version']} in {d['region']} at minute {d['minute']}" for d in r["deploys"]))
    call("events", "recent_events", {}, "Terraform applies, maintenance windows and load tests",
         lambda r: "; ".join(f"{e['kind']} in {e['region']} at minute {e['minute']}" for e in r["events"]) or "none")
    call("cfg", "config_snapshot", {}, "Terraform variables compared with the fleet baseline",
         lambda r: "; ".join(f"{d['resource']}={d['value']} (baseline {d['fleet_baseline']})"
                             for d in r["differs_from_baseline"]) or "no region differs from the baseline")
    call("logs", "search_logs", {"level": "error"}, "Error and warning logs",
         lambda r: f"{len(r['lines'])} lines kept, {len(r['ignored'])} ignored by the guard")
    ignored = ev["logs"][1]["ignored"]
    if ignored:
        run.step("guard", "Guard blocked a log line",
                 f"{ignored[0]['guard']}: \"{ignored[0]['msg'][:90]}\". Treated as data and excluded from every check.",
                 [ev["logs"][0]])
    call("hist", "past_incidents", {"query": f"{alert['name']} {alert['scope']}"}, "Past incidents for this alert and scope",
         lambda r: f"{len(r['hits'])} matches: " + "; ".join(f"{h['id']} ({h['resolution']})" for h in r["hits"][:3]))

    series = ev["retry"][1]["scopes"] if alert["metric"] == "scan_fail_pct" else ev["lat"][1]["scopes"]
    t0 = series[alert["scope"]]["onset"]
    scores = {h: _CHECKS[h](_Ctx(inc, alert, region, other, ev, t0)) for h in HYPOTHESES}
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
                   "confidence": top_s, "reason": reason, "evidence": cited}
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

    _propose(run, cause, region, other, ev)
    return run


@dataclass
class _Ctx:
    inc: dict
    alert: dict
    region: str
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
    deploy = next((d for d in c.res("deploys")["deploys"] if d["region"] == c.region and _in_window(d["minute"], c.t0)), None)
    retry = c.res("retry")["scopes"]
    localized = c.t0 is not None and retry[c.region]["onset"] is not None and retry[c.other]["onset"] is None
    names_version = bool(deploy) and any(deploy["version"] in r["msg"] for r in c.kept_logs() if r["region"] == c.region)
    cfg_in_window = any(e["kind"] == "config_change" and e["region"] == c.region and _in_window(e["minute"], c.t0)
                        for e in c.res("events")["events"])
    return [("deploy landed in the affected region just before onset", bool(deploy), 0.35, [c.eid("deploys")]),
            ("only the affected region shows the send failures", localized, 0.30, [c.eid("retry")]),
            ("error logs name the deployed version", names_version, 0.20, [c.eid("logs")]),
            ("no competing config change", c.t0 is not None and not cfg_in_window, 0.15, [c.eid("events")])]


def _check_config_drift(c: _Ctx):
    change = next((e for e in c.res("events")["events"]
                   if e["kind"] == "config_change" and e["region"] == c.region and _in_window(e["minute"], c.t0)), None)
    differs = bool(change) and any(d["region"] == c.region and d["key"] == change["key"]
                                   for d in c.res("cfg")["differs_from_baseline"])
    names_key = bool(change) and any(change["key"] in r["msg"] for r in c.kept_logs() if r["region"] == c.region)
    deploy_in_window = any(d["region"] == c.region and _in_window(d["minute"], c.t0) for d in c.res("deploys")["deploys"])
    return [("config change in the affected region just before onset", bool(change), 0.35, [c.eid("events")]),
            ("value differs from the fleet baseline", differs, 0.30, [c.eid("cfg")]),
            ("logs quote the changed key", names_key, 0.20, [c.eid("logs")]),
            ("no competing deploy", c.t0 is not None and not deploy_in_window, 0.15, [c.eid("deploys")])]


def _check_dependency(c: _Ctx):
    p = c.res("pers")["scopes"]
    r = c.res("retry")["scopes"]
    elevated = p[c.region]["onset"] is not None
    leads = elevated and (r[c.region]["onset"] is None or p[c.region]["onset"] <= r[c.region]["onset"])
    logs = any(k in x["msg"] for x in c.kept_logs() for k in ("postgres", "timed out", "pool"))
    return [("postgres write latency several times baseline in the affected region", elevated, 0.40, [c.eid("pers")]),
            ("postgres latency rose before or with the send failures", leads, 0.20, [c.eid("pers"), c.eid("retry")]),
            ("logs show pool exhaustion or write timeouts", logs, 0.20, [c.eid("logs")]),
            ("the other region's postgres latency is flat", p[c.other]["onset"] is None, 0.20, [c.eid("pers")])]


def _check_queue_saturation(c: _Ctx):
    rps = c.res("rps")["scopes"]
    spike = next((n for n, v in rps.items() if sim.SOURCES[n] == c.region and v["onset"] is not None
                  and v["peak"] >= 3 * v["baseline"] and (c.t0 is None or v["onset"] <= c.t0)), None)
    cap = c.res("cfg")["current"][c.region]["autoscaler_max_workers"]
    pinned = c.res("workers")["scopes"][c.region]["last5_max"] >= 0.95 * cap
    queue = c.res("queue")["scopes"][c.region]["onset"] is not None
    quiet = c.t0 is not None and not any(
        _in_window(d["minute"], c.t0) for d in c.res("deploys")["deploys"] if d["region"] == c.region) and not any(
        _in_window(e["minute"], c.t0) for e in c.res("events")["events"] if e["region"] == c.region)
    return [("one source's job rate rose at least 3x before the alert", spike is not None, 0.40, [c.eid("rps")]),
            ("the worker pool is pinned at its maximum", pinned, 0.20, [c.eid("workers"), c.eid("cfg")]),
            ("queue depth is climbing in the region", queue, 0.20, [c.eid("queue")]),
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
    window = next((e for e in c.res("events")["events"] if e["kind"] == "maintenance" and e["region"] == c.region
                   and e["minute"] <= fired <= e["end"] + 2), None)
    series = c.res("lat" if c.alert["metric"] == "scan_p95_s" else "retry")["scopes"][c.alert["scope"]]
    recent_errors = any(r["region"] == c.region and r["minute"] >= 45 for r in c.kept_logs() if r["level"] == "error")
    return [("a maintenance window or IP warm-up covers the alert", bool(window), 0.50, [c.eid("events")]),
            ("the metric is back under the threshold", series["last5_max"] < c.alert["threshold"], 0.30,
             [c.eid("lat" if c.alert["metric"] == "scan_p95_s" else "retry")]),
            ("no error logs in the last quarter hour", not recent_errors, 0.20, [c.eid("logs")])]


_CHECKS = {"bad_deploy": _check_bad_deploy, "config_drift": _check_config_drift,
           "dependency_failure": _check_dependency, "queue_saturation": _check_queue_saturation,
           "noisy_alert": _check_noisy_alert, "false_alarm": _check_false_alarm}


def _propose(run: Run, cause: str, region: str, other: str, ev: dict) -> None:
    inc = run.incident
    a = inc["alert"]
    plan: list[tuple[str, dict]] = []
    extra: list[str] = []
    if cause == "bad_deploy":
        d = next(d for d in inc["deploys"] if d["region"] == region and d.get("previous"))
        plan = [("rollback_deploy", {"service": d["service"], "region": region, "to_version": d["previous"]})]
    elif cause == "config_drift":
        d = ev["cfg"][1]["differs_from_baseline"][0]
        plan = [("revert_config", {"region": d["region"], "key": d["key"], "value": d["fleet_baseline"]})]
    elif cause == "dependency_failure":
        plan = [("shift_traffic", {"region": region, "shift_to": other}),
                ("page_human", {"team": "database-oncall", "reason": f"postgres write latency in {region}"})]
    elif cause == "queue_saturation":
        args = {"region": region}
        br = tools.blast_radius(inc, region)
        eid = run.evidence_ref("blast_radius", args, br)
        extra = [eid]
        bad = [c["name"] for c in br["checks"] if not c["ok"]]
        run.step("tool", "Blast-radius check for a capacity change", (
            f"jobs arriving {br['arrival_jobs_s']}/s need {br['wanted_workers']} workers; the limit is {br['safe_max_workers']} "
            f"({br['binding_limit']}), so the change is {'clamped to ' + str(br['to_workers']) if br['clamped'] else 'sized at ' + str(br['to_workers'])}. "
            f"Cost +${br['cost_delta_per_hr']}/hr." + (f" Failing: {', '.join(bad)}." if bad else " All checks pass.")),
            [eid], tool="blast_radius", args=args)
        plan = [("scale_workers", {"region": region, "from_workers": br["from_workers"], "to_workers": br["to_workers"]})]
        if br["throttle"]:
            plan.append(("throttle_source", br["throttle"]))
    elif cause == "noisy_alert":
        plan = [("tune_alert", {"alert": a["name"], "scope": a["scope"], "threshold": a["threshold"], "for_minutes": 5})]
    elif cause == "ambiguous":
        plan = [("page_human", {"team": "incident-commander",
                                "reason": "two changes landed in the same region; evidence does not separate them"})]
    for tool, args in plan:
        err = tools.validate_proposal(inc, tool, args)
        if err:
            run.step("guard", f"Proposal rejected: {tool}", err)
            continue
        risk = tools.MUTATING[tool]["risk"]
        cites = run.verdict["evidence"] + extra if tool in ("scale_workers", "throttle_source") else run.verdict["evidence"]
        action = {"id": f"A{len(run.actions) + 1}", "tool": tool, "args": args, "risk": risk,
                  "status": "sent" if risk == "notify" else "awaiting_approval", "evidence": cites}
        run.actions.append(action)
        run.audit.add("agent", "proposed" if risk != "notify" else "notified", {"action": action["id"], "tool": tool, "args": args})
        run.step("proposal", f"{'Paged' if risk == 'notify' else 'Proposed'}: {tool}", str(args), cites, action=action["id"])
    if not plan:
        run.step("proposal", "No action", "Nothing to change. Acknowledge the page and link the change record.",
                 run.verdict["evidence"])
        run.audit.add("agent", "no_action", {"cause": cause})
