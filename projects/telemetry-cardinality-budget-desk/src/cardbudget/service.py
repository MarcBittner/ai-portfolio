"""Advice, gate, approval and audit. No rule reaches the pipeline without a named approver and the hash they reviewed."""

from __future__ import annotations

import hashlib
import json
import threading

from . import llm, slo
from . import rules as R
from .fleet import METRICS, SCENARIOS, Scenario
from .planner import plan

_audit: list[dict] = []
_lock = threading.Lock()


class Refused(Exception):
    pass


def overview(scenario_id: str) -> dict:
    sc = SCENARIOS[scenario_id]
    return {"now": R.measure(sc, []), "consumers": [{"id": c.id, "kind": c.kind, "title": c.title, "metric": c.metric, "labels": c.labels} for c in sc.consumers],
            "incident": slo.replay(sc, [])}


def evaluate_rules(sc: Scenario, raw: object) -> dict:
    try:
        rules = R.normalise(raw)
    except R.BadRule as exc:
        return {"status": "rejected", "reason": str(exc)}
    blocked = R.check(sc, rules)
    if blocked:
        return {"status": "blocked", "rules": rules, "findings": blocked, "alerts": slo.replay(sc, rules)["alerts"]}
    after, before = R.measure(sc, rules), R.measure(sc, [])
    better = (after["usd_month"], -after["within"]) < (before["usd_month"], -before["within"])
    return {"status": "better" if better else "no-better", "rules": rules, "after": after, "config": R.render(rules), "alerts": slo.replay(sc, rules)["alerts"],
            "hash": R.rules_hash(sc.id, rules)}


def planner_proposal(scenario_id: str) -> dict:
    sc = SCENARIOS[scenario_id]
    out = evaluate_rules(sc, list(plan(scenario_id)))
    missing = [n["name"] for n in out["after"]["namespaces"] if not n["within"]]
    if missing:
        hint = " Per-execution detail belongs on traces and exemplars (one span per execution), not on metric labels." if sc.extra else ""
        out["escalation"] = f"No safe rule set brings {', '.join(missing)} inside budget. Raise the budget with a named owner, or renegotiate what is collected.{hint}"
    return out


def prompt_for(sc: Scenario, goal: str) -> str:
    now = R.measure(sc, [])
    metrics = "; ".join(f"{m['metric']} ({','.join(METRICS[m['metric']])}) {m['series']} series" for m in now["metrics"])
    used = "; ".join(f"{c.metric} needs {','.join(c.labels)}" for c in sc.consumers)
    return f"Metrics: {metrics}.\nIn use by alerts and dashboards: {used}.\nGoal: {goal}"


def advise(scenario_id: str, goal: str, visitor: str) -> dict:
    sc = SCENARIOS[scenario_id]
    reply = llm.chat(llm.ADVISOR_SYSTEM, prompt_for(sc, goal or sc.goal), visitor, 160)
    model = {"tier": reply.tier, "label": reply.label, "reply": reply.text[:900]}
    if not reply.text:
        model.update(status="unavailable", reason=reply.label)
    else:
        try:
            raw, why = llm.parse_rules(reply.text)
            model["why"] = why
            model.update(evaluate_rules(sc, raw))
        except (ValueError, AttributeError) as exc:
            model.update(status="rejected", reason=str(exc))
    return {"model": model, "planner": planner_proposal(scenario_id)}


def incident_facts(scenario_id: str) -> tuple[str, str]:
    r = slo.replay(SCENARIOS[scenario_id], [])
    fired = {a["name"]: a["fired_after_min"] for a in r["alerts"]}
    facts = (f"Namespace payments, workflow success SLO 99.9%. Failures rose to 8% for {r['duration_min']} minutes and used {r['budget_spent_pct']}% of the 30 day error budget. "
             f"The fast page fired after {fired['page-fast']} minutes.")
    template = (f"Payments workflows failed at 8% for {r['duration_min']} minutes, using {r['budget_spent_pct']}% of the monthly error budget. "
                f"The fast burn-rate page caught it {fired['page-fast']} minutes in.")
    return facts, template


def summary(scenario_id: str, visitor: str) -> dict:
    facts, template = incident_facts(scenario_id)
    reply = llm.chat(llm.SUMMARY_SYSTEM, facts, visitor, 90)
    if reply.text and llm.grounded(reply.text, facts):
        return {"text": reply.text, "label": reply.label, "tier": reply.tier, "facts": facts}
    label = f"{reply.label}: reply rejected (stated a number not in the facts), template shown" if reply.text else f"{reply.label}: deterministic template"
    return {"text": template, "label": label, "tier": "offline", "facts": facts}


def decide(scenario_id: str, raw: object, approver: str, seen_hash: str, decision: str) -> dict:
    sc = SCENARIOS[scenario_id]
    approver = approver.strip()
    if not approver:
        raise Refused("name an approver")
    try:
        rules = R.normalise(raw)
    except R.BadRule as exc:
        raise Refused(str(exc)) from None
    if decision == "approve":
        blocked = R.check(sc, rules)
        if blocked:
            raise Refused("blocked: " + "; ".join(f["why"] for f in blocked))
        if seen_hash != R.rules_hash(scenario_id, rules):
            raise Refused("the rules changed since you reviewed them")
    with _lock:
        prev = _audit[-1]["entry_hash"] if _audit else "0" * 16
        entry = {"n": _audit[-1]["n"] + 1 if _audit else 1, "scenario": scenario_id, "decision": decision, "approver": approver, "rules": rules, "prev": prev}
        entry["entry_hash"] = hashlib.sha256(json.dumps(entry, sort_keys=True).encode()).hexdigest()[:16]
        _audit.append(entry)
        del _audit[:-200]
    return entry


def audit_log() -> list[dict]:
    with _lock:
        return list(_audit[-20:])
