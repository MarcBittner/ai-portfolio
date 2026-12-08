"""Advice, gate, approval and audit. Nothing changes the running policy without a named approver and the hash they saw."""

from __future__ import annotations

import hashlib
import json
import math
import threading
from dataclasses import asdict
from functools import lru_cache

from . import llm
from .guard import BadPolicy, apply_changes, check
from .planner import diff, plan, score
from .scenarios import SCENARIOS, Policy, Scenario
from .sim import simulate

_audit: list[dict] = []
_lock = threading.Lock()


class Refused(Exception):
    pass


@lru_cache(maxsize=16)
def current_result(scenario_id: str) -> dict:
    sc = SCENARIOS[scenario_id]
    return simulate(sc, sc.current)


def policy_hash(scenario_id: str, p: Policy) -> str:
    return hashlib.sha256(json.dumps([scenario_id, asdict(p)], sort_keys=True).encode()).hexdigest()[:16]


def evaluate_changes(sc: Scenario, changes: dict) -> dict:
    try:
        p = apply_changes(sc.current, changes)
    except BadPolicy as exc:
        return {"status": "rejected", "reason": str(exc)}
    blocked = check(sc, p)
    if blocked:
        return {"status": "blocked", "findings": blocked, "diff": diff(sc.current, p)}
    result = simulate(sc, p)
    before = current_result(sc.id)
    status = "better" if score(result) < score(before) else "no-better"
    return {"status": status, "policy": asdict(p), "diff": diff(sc.current, p), "result": result, "hash": policy_hash(sc.id, p)}


def planner_proposal(scenario_id: str) -> dict:
    sc = SCENARIOS[scenario_id]
    p, result = plan(scenario_id)
    missing = [t["name"] for t in result["tenants"] if not t["met"]]
    out = {"policy": asdict(p), "diff": diff(sc.current, p), "result": result, "hash": policy_hash(scenario_id, p), "feasible": not missing and not check(sc, p)}
    if missing:
        out["escalation"] = (f"No policy inside quota {sc.quota} and ${sc.budget_per_hour:.0f}/hour meets the SLO for {', '.join(missing)}. "
                             "Raise the quota, shed or queue the lowest tier, or renegotiate the SLO before approving.")
    return out


def advise(scenario_id: str, goal: str, visitor: str) -> dict:
    sc = SCENARIOS[scenario_id]
    reply = llm.chat(llm.ADVISOR_SYSTEM, llm.advisor_prompt(sc, sc.current, current_result(scenario_id), goal or sc.goal), visitor, 140)
    model = {"tier": reply.tier, "label": reply.label, "reply": reply.text[:600]}
    if not reply.text:
        model.update(status="unavailable", reason=reply.label)
    else:
        try:
            changes, why = llm.parse_changes(reply.text)
            model["why"] = why
            model.update(evaluate_changes(sc, changes))
        except ValueError as exc:
            model.update(status="rejected", reason=str(exc))
    return {"model": model, "planner": planner_proposal(scenario_id)}


def postmortem(scenario_id: str, visitor: str) -> dict:
    facts, template = llm.note_facts(current_result(scenario_id))
    reply = llm.chat(llm.NOTE_SYSTEM, facts[:1500], visitor, 90)
    if reply.text and llm.grounded(reply.text, facts):
        return {"text": reply.text, "tier": reply.tier, "label": reply.label}
    label = f"{reply.label}: reply rejected (stated a number not in the trace), template shown" if reply.text else f"{reply.label}: deterministic template"
    return {"text": template, "tier": "offline", "label": label}


def decide(scenario_id: str, changes: dict, approver: str, seen_hash: str, decision: str) -> dict:
    sc = SCENARIOS[scenario_id]
    approver = approver.strip()
    if not approver:
        raise Refused("name an approver")
    try:
        p = apply_changes(sc.current, changes)
    except BadPolicy as exc:
        raise Refused(str(exc)) from None
    if decision == "approve":
        blocked = check(sc, p)
        if blocked:
            raise Refused("blocked: " + "; ".join(f["why"] for f in blocked))
        if seen_hash != policy_hash(scenario_id, p):
            raise Refused("the policy changed since you reviewed it")
    with _lock:
        prev = _audit[-1]["entry_hash"] if _audit else "0" * 16
        entry = {"n": len(_audit) + 1, "scenario": scenario_id, "decision": decision, "approver": approver, "policy_hash": policy_hash(scenario_id, p),
                 "diff": diff(sc.current, p), "prev": prev}
        entry["entry_hash"] = hashlib.sha256(json.dumps(entry, sort_keys=True).encode()).hexdigest()[:16]
        _audit.append(entry)
        del _audit[:-200]
    return entry


def audit_log() -> list[dict]:
    with _lock:
        return list(_audit[-20:])


def runway(peak: int, quota: int, growth_pct: float, lead_weeks: int) -> dict:
    """Weeks until the compounding peak passes quota, and the last week to order more."""
    if peak >= quota:
        return {"weeks_to_quota": 0, "order_by_week": 0, "late": True}
    if growth_pct <= 0 or peak <= 0:
        return {"weeks_to_quota": None, "order_by_week": None, "late": False}
    weeks = math.ceil(math.log(quota / peak) / math.log(1 + growth_pct / 100))
    return {"weeks_to_quota": weeks, "order_by_week": max(0, weeks - lead_weeks), "late": weeks < lead_weeks}
