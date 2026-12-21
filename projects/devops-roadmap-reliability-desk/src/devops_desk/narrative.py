"""Rule-written operating brief, optional model wording, and the validator that checks it."""

from __future__ import annotations

import json
import re

from devops_desk import llm

SYSTEM = (
    "You write a short, factual quarterly operating brief for an engineering manager. "
    "Rules: 60 to 120 words. Mention DevOps, Database Engineering and Cloud Security Engineering. "
    "Use only numbers from the facts given; do not invent numbers; do not promise compliance, zero downtime or guarantees."
)
FORBIDDEN = ("guarantee", "guaranteed", "zero downtime", "hipaa compliant", "fully compliant", "eliminate", "100%")
REQUIRED_TERMS = ("devops", "database", "security")


def _numbers(text: str) -> set[str]:
    return set(re.findall(r"\d+(?:\.\d+)?", text))


def rule_brief(plan: dict, card: dict, dora_data: dict) -> str:
    split = plan["discipline_split"]
    metrics = {m["key"]: m for m in dora_data["metrics"]}
    next_q = [r["name"] for r in plan["rows"] if r["outcome"] == "next quarter"]
    rotation_gaps = sum(1 for r in card["rotations"] if r["gap_today"])
    dr = card["dr"]["today"]
    next_text = next_q[0] if next_q else "any unfunded request"
    mttr_before, mttr_after = metrics["mttr"]["before"], metrics["mttr"]["after"]
    mttr_text = f"leaves mean time to restore at {mttr_before}" if mttr_after == mttr_before else f"moves mean time to restore from {mttr_before} to {mttr_after}"
    return (
        f"This quarter commits {plan['spent']:.2f} of {plan['capacity']['strategic']:.2f} strategic engineer-quarters, "
        f"leaving {plan['headroom']:.2f} unallocated, with {split['devops']['count']} DevOps, "
        f"{split['database']['count']} Database Engineering and {split['security']['count']} Cloud Security Engineering initiatives in the plan. "
        f"The reliability desk shows {card['paging']['today']} pages a week against a target of {card['paging']['target']}, "
        f"{rotation_gaps} on-call rotation gaps, {card['follow_through']['unowned']} open action items without an owner, and disaster recovery "
        f"{'ready' if dr['ready'] else 'not ready'} with restore last tested {dr['restore_tested_days_ago']} days ago. "
        f"The funded plan closes {len(card['gaps_closed'])} of {len(card['gaps_today'])} operating gaps, moves change lead time "
        f"from {metrics['lead_time']['before']} to {metrics['lead_time']['after']} and {mttr_text}. "
        f"Next quarter starts with {next_text}."
    )


def allowed_numbers(plan: dict, card: dict, dora_data: dict, rule_text: str) -> set[str]:
    summary = {
        "spent": plan["spent"],
        "headroom": plan["headroom"],
        "capacity": plan["capacity"],
        "split": plan["discipline_split"],
        "pages": card["paging"]["today"],
        "page_target": card["paging"]["target"],
        "pages_after": card["paging"]["after"],
        "rotations": card["rotations"],
        "slo": card["slo"],
        "dr": card["dr"],
        "follow_through": card["follow_through"],
        "dora": dora_data["metrics"],
        "gaps_today": len(card["gaps_today"]),
        "gaps_closed": len(card["gaps_closed"]),
        "gaps_remaining": len(card["gaps_remaining"]),
    }
    return _numbers(rule_text) | _numbers(json.dumps(summary))


def _norm_number(n: str) -> str:
    if "." in n:
        return n.rstrip("0").rstrip(".")
    return n


def validate(text: str, allowed: set[str]) -> tuple[bool, str]:
    words = len(text.split())
    if words < 40 or words > 180:
        return False, f"length {words} words is outside 40-180"
    low = text.lower()
    for term in REQUIRED_TERMS:
        if term not in low:
            return False, f"does not mention {term}"
    for bad in FORBIDDEN:
        if bad in low:
            return False, f"forbidden claim {bad!r}"
    normalized = {_norm_number(a) for a in allowed}
    for num in _numbers(text):
        if _norm_number(num) not in normalized:
            return False, f"number {num} was not computed by the desk"
    return True, ""


def brief(plan: dict, card: dict, dora_data: dict, use_llm: bool, visitor: str = "") -> dict:
    rule_text = rule_brief(plan, card, dora_data)
    allowed = allowed_numbers(plan, card, dora_data, rule_text)
    if not use_llm:
        return {"text": rule_text, "source": "rule-written brief (model not requested)", "used_model": False, "note": ""}
    if not llm.enabled():
        return {"text": rule_text, "source": llm.source_label(None), "used_model": False, "note": "model gateway not configured"}
    try:
        reply = llm.chat(SYSTEM, rule_text + " Write the brief now, 60 to 120 words.", visitor, max_tokens=220)
    except llm.LimitReached:
        return {"text": rule_text, "source": "offline rules (model busy, try again)", "used_model": False, "note": ""}
    if reply is None:
        return {"text": rule_text, "source": llm.source_label(None), "used_model": False, "note": "no model answered"}
    ok, reason = validate(reply.text, allowed)
    if ok:
        return {"text": reply.text, "source": llm.source_label(reply), "used_model": True, "note": ""}
    return {"text": rule_text, "source": llm.source_label(reply, used_fallback=True), "used_model": False, "note": f"model draft rejected: {reason}"}
