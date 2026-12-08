"""Deterministic offline planner: picks tools from the task's first line, no model.

Arguments come from earlier results: the build targets the top candidate, validation
takes the built config, the diagnosis takes the config that failed.
"""

import json
import re

from waf.data import CUSTOMERS
from waf.models import ToolCall, Turn

_FULL = r"end.to.end|full engagement|everything"
_STAGES = [
    ("find_automation_candidates", r"analy[sz]e|candidate|find|what.*automat"),
    ("list_risks", r"analy[sz]e|risk|plan"),
    ("build_integration", r"generate|build|integration|webhook"),
    ("validate_integration", r"generate|validat|diagnos|\bfix\b|\bwhy\b|fail"),
    ("diagnose_failure", r"diagnos|\bfix\b|\bwhy\b|fail"),
    ("measure_payoff", r"pay.?off|measure|before|after"),
]


def customer_of(task: str) -> str | None:
    low = task.lower()
    return next((cid for cid in CUSTOMERS if cid in low), None)


def _instruction(task: str) -> str:
    return task.split("\n", 1)[0].split(":", 1)[0]


def plan_tools(task: str) -> list[str]:
    text = _instruction(task)
    if re.search(_FULL, text, re.I):
        return [name for name, _ in _STAGES]
    return [name for name, pat in _STAGES if re.search(pat, text, re.I)]


def _results(messages: list[dict]) -> list[tuple[str, dict]]:
    out = []
    for m in messages:
        if m["role"] == "tool":
            try:
                out.append((m["name"], json.loads(m["content"])))
            except ValueError:
                out.append((m["name"], {}))
    return out


def _last(results: list[tuple[str, dict]], name: str) -> dict | None:
    return next((r for n, r in reversed(results) if n == name), None)


def _step(results) -> str:
    found = _last(results, "find_automation_candidates")
    return (found or {}).get("top") or ""


def _config(results) -> dict | None:
    built = _last(results, "build_integration")
    return ((built or {}).get("artifact") or {}).get("config")


def _args(name: str, cid: str, task: str, results) -> dict:
    if name == "build_integration":
        return {"customer_id": cid, "step": _step(results)}
    if name in ("validate_integration", "diagnose_failure"):
        return {"customer_id": cid, "config": _config(results) or {}}
    if name == "measure_payoff":
        return {"customer_id": cid, "step": _step(results)}
    return {"customer_id": cid}


def _next_name(task: str, results) -> str | None:
    done = [n for n, _ in results]
    explicit_diagnose = bool(re.search(r"diagnos|\bfix\b|\bwhy\b", _instruction(task), re.I))
    for name in plan_tools(task):
        if name in done:
            continue
        if name == "diagnose_failure":
            validation = _last(results, "validate_integration")
            if validation and validation.get("passed") and not explicit_diagnose:
                continue
        needs_config = name in ("validate_integration", "diagnose_failure")
        if needs_config and not _config(results) and "build_integration" not in done:
            return "build_integration"
        return name
    return None


def _summary(results, cid: str) -> str:
    if not results:
        return ("Nothing to do. Ask to analyze a customer, generate the integration, "
                "diagnose a failure or measure the payoff, naming "
                + ", ".join(CUSTOMERS) + ".")
    parts = []
    for name, r in results:
        if name == "find_automation_candidates":
            top = next((c for c in r["candidates"] if c["automatable"]), None)
            parts.append(f"Top candidate: {top['step']} ({top['hours_per_week']} h/week)."
                         if top else "No step is both repetitive and event-driven.")
        elif name == "list_risks":
            parts.append(f"{len(r['risks'])} risk(s) found in the notes.")
        elif name == "validate_integration":
            parts.append(f"Validation: {r['samples'] - r['failed']}/{r['samples']} "
                         "recorded deliveries pass.")
        elif name == "diagnose_failure":
            parts.append(f"Cause: {r['cause']}; "
                         + ("patch re-validated." if r["fixed"] else "no safe patch."))
        elif name == "measure_payoff":
            parts.append(f"Payoff: {r['verdict']} ({r['reduction']:.0%} fewer human hours).")
    return " ".join(parts)


def next_turn(task: str, messages: list[dict], tool_names: list[str]) -> Turn:
    results = _results(messages)
    cid = customer_of(task)
    if cid is None:
        return Turn(_summary([], ""), [], "offline", "rule-planner")
    name = _next_name(task, results)
    if name and name in tool_names:
        thought = f"Next: {name}."
        call = ToolCall(f"offline-{len(results) + 1}", name, _args(name, cid, task, results))
        return Turn(thought, [call], "offline", "rule-planner")
    return Turn(_summary(results, cid), [], "offline", "rule-planner")
