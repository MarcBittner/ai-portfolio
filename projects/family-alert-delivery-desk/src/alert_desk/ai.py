"""The two model jobs, each checked by code: propose a fix, and brief a superintendent."""

from __future__ import annotations

import json
import re

from . import llm, planner, sim

PROPOSE_SYSTEM = (
    "You are on call for a school alert system. Pick the FEWEST changes that fix the "
    'problem. Answer with JSON only: {"changes": [ids], "reason": "one sentence"}.'
)
BRIEF_SYSTEM = (
    "Write three short sentences for a school superintendent about this alert. Plain "
    "words, no technical terms. Use only numbers that appear in the facts."
)


def symptoms(scenario_id: str) -> str:
    sc = sim.SCENARIOS[scenario_id]
    s = sim.summary(sim.run(scenario_id))
    lines = [
        f"Families reached within 5 minutes: {s['on_time_pct']}% (target 99%).",
        f"Newsletter messages queued ahead of the alert: {sc.backlog}.",
        f"Text carrier rate: {sc.text_rate} per tick (normal {sim.RATES['text']}).",
        f"App notification provider: {'rejecting every send' if sc.app_down else 'healthy'}.",
    ]
    ids = "\n".join(f"- {k}: {v}" for k, v in sim.CHANGES.items())
    return "\n".join(lines) + "\nAllowed change ids:\n" + ids


def parse_changes(text: str) -> tuple[list[str], str] | None:
    m = re.search(r"\{.*\}", text, re.S)
    if not m:
        return None
    try:
        d = json.loads(m.group(0))
        changes = d["changes"]
    except (ValueError, KeyError, TypeError):
        return None
    if not isinstance(changes, list) or any(c not in sim.CHANGES for c in changes):
        return None
    return changes, str(d.get("reason", ""))[:300]


def propose(scenario_id: str, visitor: str = "") -> dict:
    try:
        out = llm.chat(PROPOSE_SYSTEM, symptoms(scenario_id), visitor)
    except llm.GatewayUnavailable as exc:
        return {"ok": False, "note": f"No model answer ({exc}). The recommendation above "
                                     "comes from the simulation and does not need one."}
    parsed = parse_changes(out["text"])
    if parsed is None:
        return {"ok": False, "tier": out["tier"], "model": out["model"],
                "note": "The model's answer was not a valid plan, so code discarded it."}
    changes, reason = parsed
    return {"ok": True, "tier": out["tier"], "model": out["model"], "reason": reason,
            **planner.judge(scenario_id, changes)}


def facts(scenario_id: str) -> dict:
    before = sim.summary(sim.run(scenario_id))
    best = planner.recommend(scenario_id)["plan"]
    return {"before": before, "after": best,
            "actions": [sim.CHANGES[c] for c in best["changes"]]}


def template_brief(scenario_id: str) -> str:
    f = facts(scenario_id)
    b, a = f["before"], f["after"]
    if not f["actions"]:
        return (f"The alert reached {b['on_time_pct']}% of families within 5 minutes. "
                "That meets our 99% promise. No change is needed.")
    fix = " and ".join(x[0].lower() + x[1:] for x in f["actions"])
    return (
        f"As set up today, this alert reaches only {b['on_time_pct']}% of families within "
        f"5 minutes; our promise is 99%. The fix is to {fix}. With that change it reaches "
        f"{a['on_time_pct']}%, and {a['call']} families with no working contact need a call "
        "from the school office."
    )


def numbers(text: str) -> set[str]:
    return {n.rstrip(".").removesuffix(".0") for n in
            re.findall(r"\d+(?:\.\d+)?", text.replace(",", ""))}


def brief(scenario_id: str, visitor: str = "") -> dict:
    base = template_brief(scenario_id)
    try:
        out = llm.chat(BRIEF_SYSTEM, "Facts: " + base, visitor)
    except llm.GatewayUnavailable as exc:
        return {"text": base, "source": f"written by code (no model answer: {exc})"}
    text = out["text"].strip()
    invented = numbers(text) - numbers(base)
    if invented or not text:
        why = f"it used numbers not in the facts: {', '.join(sorted(invented))}" if invented \
            else "it was empty"
        return {"text": base, "source": f"written by code; the model draft was rejected "
                                        f"because {why}"}
    return {"text": text, "source": f"written by {out['model']} ({out['tier']} tier); "
                                    "every number checked against the simulation"}
