"""Turns a finished investigation into a runbook draft and a Prometheus alert rule. Pure code: the model is not involved,
so the output is the same offline and online and can be validated."""

from __future__ import annotations

import json

from firstresp import sim
from firstresp.corpus import CAUSE_LABEL, CAUSE_RUNBOOK, RUNBOOKS

OWNER = {"bad_deploy": "infra", "config_drift": "infra", "dependency_failure": "it-network", "noisy_neighbor": "infra",
         "noisy_alert": "infra", "false_alarm": "infra", "ambiguous": "infra"}
REPO = "infra/alert-rules"


def _passed(run, cause: str) -> list[dict]:
    step = next((s for s in run.steps if s["kind"] == "hypothesis" and s["hypothesis"] == cause), None)
    return [c for c in step["checks"] if c["ok"]] if step else []


def _hist(run) -> tuple[dict, list[str]]:
    step = next(s for s in run.steps if s.get("tool") == "past_incidents")
    hits = run.evidence[step["evidence"][0]]["result"]["hits"]
    alert = run.incident["alert"]["name"]
    same = [h for h in hits if h["alert"] == alert]
    return {"alert": alert, "earlier_pages": len(same), "ids": [h["id"] for h in same]}, step["evidence"]


def recurrence(run) -> dict:
    info, ev = _hist(run)
    info["evidence"] = ev
    info["worth_automating"] = info["earlier_pages"] >= 2 or run.verdict["cause"] in ("noisy_alert", "false_alarm")
    return info


def _rule_spec(run) -> dict | None:
    cause, alert, inc = run.verdict["cause"], run.incident["alert"], run.incident
    scope = alert["scope"]
    metric = alert["metric"]
    label = "cluster" if scope in sim.CLUSTERS else "namespace"
    base = {"labels": {"severity": "page", "team": OWNER[cause], label: scope}, "for": "5m"}
    thr = alert["threshold"]
    if cause == "ambiguous":
        return None
    if cause == "bad_deploy":
        d = next(d for d in inc["deploys"] if d.get("previous"))
        return {**base, "alert": "CIJobFailuresAfterRelease", "for": "3m",
                "expr": (f'avg_over_time({metric}{{cluster="{d["cluster"]}"}}[5m]) > {thr} and on(cluster) '
                         f'changes(release_version_info{{cluster="{d["cluster"]}",service="{d["service"]}"}}[15m]) > 0'),
                "summary": f'Job failures above {thr}% within 15 minutes of a {d["service"]} release on {d["cluster"]}'}
    if cause == "config_drift":
        d = run.evidence[next(s["evidence"][0] for s in run.steps if s.get("tool") == "config_snapshot")]["result"]["differs_from_baseline"][0]
        return {**base, "alert": "RunnerConfigDrift", "for": "2m",
                "expr": f'config_value{{cluster="{d["cluster"]}",key="{d["key"]}"}} != {d["fleet_baseline"]}',
                "summary": f'{d["key"]} on {d["cluster"]} differs from the fleet baseline {d["fleet_baseline"]}'}
    if cause == "dependency_failure":
        return {**base, "alert": "ResolverSlowForCI", "for": "3m", "expr": f'dns_lookup_p99_ms{{cluster="{scope}"}} > 100',
                "summary": f"DNS lookups from {scope} are slow; the resolver is owned by IT network"}
    if cause == "noisy_neighbor":
        ns = next(a["args"]["namespace"] for a in run.actions if a["tool"] == "cap_namespace_jobs")
        cap = next(a["args"]["max_jobs_per_min"] for a in run.actions if a["tool"] == "cap_namespace_jobs")
        return {**base, "alert": "NamespaceJobFlood", "for": "5m", "labels": {**base["labels"], "namespace": ns},
                "expr": f'ns_jobs_per_min{{namespace="{ns}"}} > {cap * 2}',
                "summary": f"{ns} is starting jobs at more than twice its normal rate and will starve its neighbours"}
    if cause == "noisy_alert":
        a = next(a for a in run.actions if a["tool"] == "tune_alert")
        return {**base, "alert": alert["name"], "for": f'{a["args"]["for_minutes"]}m',
                "expr": f'{metric}{{namespace="{scope}"}} > {a["args"]["threshold"]}',
                "summary": f"{scope} queue wait held above {a['args']['threshold']}s for {a['args']['for_minutes']} minutes"}
    cl = next(e["cluster"] for e in inc["events"] if e["kind"] == "maintenance")
    return {**base, "alert": alert["name"], "labels": {**base["labels"], "team": "infra"},
            "expr": f'{metric}{{namespace="{scope}"}} > {thr} unless on() maintenance_window_active{{cluster="{cl}"}} == 1',
            "summary": f"{scope} queue wait above {thr}s outside any recorded maintenance window"}


def render_rule(spec: dict) -> str:
    q = json.dumps
    lines = ["groups:", "  - name: ci-first-responder", "    rules:", f"      - alert: {spec['alert']}", f"        expr: {q(spec['expr'])}",
             f"        for: {spec['for']}", "        labels:"]
    lines += [f"          {k}: {q(v)}" for k, v in spec["labels"].items()]
    lines += ["        annotations:", f"          summary: {q(spec['summary'])}", f"          runbook: {q(spec['runbook'])}"]
    return "\n".join(lines) + "\n"


def runbook_draft(run) -> str:
    cause = run.verdict["cause"]
    rid = CAUSE_RUNBOOK[cause]
    rb = RUNBOOKS[rid]["sections"]
    refs = run.verdict["evidence"]
    seen = _passed(run, cause) if cause != "ambiguous" else [c for h in run.verdict["scores"] for c in _passed(run, h)]
    lines = [f"# {CAUSE_LABEL[cause]}: {run.incident['alert']['name']} ({run.incident['id']})", "",
             "_Draft generated from the investigation; review before merging._", "", "## Detect"]
    lines += [f"- {c['name']}" for c in seen] or ["- no check passed"]
    lines += ["", "## Mitigate"]
    for a in run.actions:
        gate = " (needs approval)" if a["risk"] != "notify" else " (pages without approval)"
        lines.append(f"- `{a['tool']}` {json.dumps(a['args'], sort_keys=True)}{gate}")
    lines += [f"- {rb['Mitigate']}", "", "## Verify", f"- {rb['Verify']}", "", "## Escalate", f"- {rb['Escalate']}", "",
              f"Source runbook: {rid}. Evidence: {', '.join(refs)}."]
    return "\n".join(lines) + "\n"


def build(run) -> dict:
    cause = run.verdict["cause"]
    rid = CAUSE_RUNBOOK[cause]
    spec = _rule_spec(run)
    rule = None
    if spec:
        spec["runbook"] = f"{REPO}/runbooks/{rid}.md"
        rule = render_rule(spec)
    return {"recurrence": recurrence(run), "runbook_md": runbook_draft(run), "runbook_path": f"{REPO}/runbooks/{rid}.md",
            "alert_rule": rule, "alert_rule_note": None if rule else "No rule: a human has to decide first, so there is nothing safe to automate.",
            "evidence": run.verdict["evidence"]}


KNOWN_METRICS = ("ci_job_failure_pct", "dns_lookup_p99_ms", "node_cpu_pct", "ns_jobs_per_min", "ns_queue_wait_p99_s", "config_value")


def validate(run, auto: dict) -> list[str]:
    problems = []
    md = auto["runbook_md"]
    problems += [f"runbook missing {h}" for h in ("## Detect", "## Mitigate", "## Verify", "## Escalate") if h not in md]
    problems += [f"runbook cites unknown evidence {e}" for e in auto["evidence"] if e not in run.evidence]
    rule = auto["alert_rule"]
    if rule is None:
        return problems if run.verdict["cause"] == "ambiguous" else problems + ["no rule produced"]
    expr = next((ln.split("expr: ", 1)[1] for ln in rule.splitlines() if "expr: " in ln), "")
    expr = json.loads(expr) if expr else ""
    if not any(m in expr for m in KNOWN_METRICS):
        problems.append("rule expression uses no known metric")
    if expr.count("{") != expr.count("}") or expr.count("(") != expr.count(")"):
        problems.append("rule expression has unbalanced brackets")
    for key in ("alert:", "for:", "labels:", "annotations:", "runbook:"):
        if key not in rule:
            problems.append(f"rule missing {key}")
    rid = next((r for r in RUNBOOKS if r in rule), None)
    if rid is None:
        problems.append("rule links no existing runbook")
    return problems
