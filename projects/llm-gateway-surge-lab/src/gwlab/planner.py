"""The model proposes a policy change; this module validates it and re-simulates to judge it."""

import json
import re
from dataclasses import asdict, replace

from . import llm
from .sim import Policy, Scenario, simulate, unit_cost

ALLOWED = {
    "routing": ("cheapest", "fastest", "headroom"),
    "fallback": (True, False),
    "cache": ("off", "exact", "prefix"),
    "priority_queue": (True, False),
    "downshift_agent": (True, False),
}
MAX_RESERVED = 6.0
MAX_COST_GROWTH = 1.6
MAX_ATTEMPTS = 3

SYSTEM = (
    "You tune an LLM gateway. Reply with one JSON object only: "
    '{"changes": {...}, "reason": "one short sentence"}. Settings: '
    "cache (off|exact|prefix; prefix cuts the most load for free), "
    "reserved_capacity (1.0 to 6.0; buys more vendor rate limit, raise it when the queue is "
    "large, about half the surge multiple), priority_queue (true|false), "
    "routing (cheapest|fastest|headroom). Keep fallback true and downshift_agent false. "
    "Fix every SLO breach at the lowest cost."
)


def prompt_for(result: dict) -> str:
    sc, pol = result["scenario"], result["policy"]
    outage = f", vendor {sc['outage_vendor']} down" if sc["outage_vendor"] else ""
    return (f"Surge {sc['surge']}x{outage}. Policy: {json.dumps(pol)}. "
            f"Breaches: {'; '.join(result['breaches']) or 'none'}. "
            f"Queue peak {result['peak_queue_m']}M tokens.")


def parse_reply(text: str) -> tuple[dict, str]:
    match = re.search(r"\{.*\}", text, re.S)
    if not match:
        raise ValueError("no JSON object in the reply")
    data = json.loads(match.group(0))
    if not isinstance(data, dict) or not isinstance(data.get("changes"), dict):
        raise ValueError("reply has no 'changes' object")
    return data["changes"], str(data.get("reason", ""))[:240]


def validate(changes: dict) -> tuple[dict, list[str]]:
    clean, problems = {}, []
    for key, value in changes.items():
        if key == "reserved_capacity":
            if isinstance(value, int | float) and not isinstance(value, bool) \
                    and 1.0 <= value <= MAX_RESERVED:
                clean[key] = float(value)
            else:
                problems.append(f"reserved_capacity {value!r} is outside 1.0 to {MAX_RESERVED}")
        elif key in ALLOWED:
            if any(value is v or (isinstance(v, str) and value == v) for v in ALLOWED[key]):
                clean[key] = value
            else:
                problems.append(f"{key} cannot be {value!r}")
        else:
            problems.append(f"unknown setting {key!r}")
    return clean, problems


def judge(sc: Scenario, current: Policy, changes: dict) -> dict:
    """Code decides: apply the change in the simulator and compare."""
    clean, problems = validate(changes)
    before = simulate(sc, current)
    proposed = replace(current, **clean)
    after = simulate(sc, proposed)
    blocks = list(problems)
    if current.fallback and not proposed.fallback:
        blocks.append("turns off vendor fallback")
    if proposed.downshift_agent and not current.downshift_agent:
        blocks.append("moves agent traffic to a weaker tier; needs a quality evaluation first")
    if len(after["breaches"]) >= len(before["breaches"]) and before["breaches"]:
        blocks.append(f"does not reduce SLO breaches ({len(before['breaches'])} before, "
                      f"{len(after['breaches'])} after)")
    if unit_cost(after) > unit_cost(before) * MAX_COST_GROWTH:
        blocks.append(f"cost per 1M answered tokens grows from ${unit_cost(before):.2f} to "
                      f"${unit_cost(after):.2f}, above the {MAX_COST_GROWTH}x limit")
    if not clean or proposed == current:
        blocks.append("changes nothing")
    return {"changes": clean, "policy": asdict(proposed), "before": before, "after": after,
            "verdict": "blocked" if blocks else "passed", "blocks": blocks}


def rules_plan(sc: Scenario, current: Policy) -> tuple[dict, str]:
    """Offline baseline: greedy search over single changes, cheapest fix first."""
    steps = [{"fallback": True}, {"priority_queue": True}, {"cache": "prefix"},
             {"routing": "headroom"}]
    steps += [{"reserved_capacity": x / 2} for x in range(3, 13)]
    chosen: dict = {}
    for step in steps:
        now = simulate(sc, replace(current, **chosen))
        if not now["breaches"]:
            break
        trial = simulate(sc, replace(current, **{**chosen, **step}))
        better = (len(trial["breaches"]), trial["shed_pct"]) < (len(now["breaches"]),
                                                                now["shed_pct"])
        if better or "reserved_capacity" in step:
            chosen.update(step)
    return chosen, "Greedy search: cheapest settings first, then reserved capacity."


def propose(sc: Scenario, current: Policy, use_model: bool, visitor: str = "") -> dict:
    note, attempts = "", []
    if use_model:
        prompt = prompt_for(simulate(sc, current))
        for _ in range(MAX_ATTEMPTS):
            reply = llm.chat(SYSTEM, prompt, max_tokens=140, visitor=visitor)
            if reply is None:
                note = "The model gateway did not answer"
                break
            try:
                changes, reason = parse_reply(reply.text)
            except ValueError as exc:
                note = f"The model reply was unusable ({exc})"
                break
            result = {**judge(sc, current, changes), "reason": reason, "source": "model",
                      "tier": reply.tier, "label": reply.label, "raw": reply.text[:600]}
            attempts.append({"changes": changes, "verdict": result["verdict"],
                             "blocks": result["blocks"]})
            if result["verdict"] == "passed":
                break
            prompt = (f"{prompt_for(result['before'])} Your change {json.dumps(changes)} was "
                      f"rejected: {'; '.join(result['blocks'])}. Propose a different one.")
        if attempts:
            return {**result, "attempts": attempts, "note": ""}
        note += "; the rule planner was used."
    changes, reason = rules_plan(sc, current)
    return {**judge(sc, current, changes), "reason": reason, "source": "rules", "tier": "offline",
            "label": "deterministic rule planner (no model)", "note": note, "raw": "",
            "attempts": []}
