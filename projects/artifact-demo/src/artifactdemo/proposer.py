"""Fix proposals. The rules engine proposes by default; an optional model answer is accepted only if the checks pass."""

from __future__ import annotations

import json
import re

from . import llm, physics

SYSTEM = (
    "You are an electronics design reviewer. Reply with one line of JSON and nothing else. "
    "Copy the template you are given, replacing VALUE with your chosen value and WHY with one short sentence."
)


def ask(design: dict, finding: dict) -> str:
    rule, ref = finding["rule"], finding["ref"]
    change, hint = {"action": "set_value", "ref": ref}, "a standard resistor value such as 330 or 2k2"
    if rule == "decoupling":
        change = {"action": "add_decoupling", "ref": ref, "net": finding["net"]}
        hint = "the usual decoupling capacitor value, such as 100nF"
    elif rule == "capacitor-derating":
        change = {"action": "set_field", "ref": ref, "field": "VoltageRating"}
        hint = "a higher voltage rating such as 25V"
    elif rule == "regulator-thermal":
        change = {"action": "set_field", "ref": ref, "field": "ThetaJA"}
        hint = "the thermal resistance in C/W of a better package, a bare number lower than now"
    template = json.dumps(change | {"value": "VALUE", "reason": "WHY"})
    part = design["parts"].get(ref, {})
    return (f"Problem: {finding['detail']}\nPart {ref} now: value={part.get('value')!r} "
            f"fields={json.dumps(part.get('fields', {}))}\nVALUE must be {hint}.\nTemplate: {template}")


E12 = ["220", "330", "470", "680", "1k", "1k5", "2k2", "3k3", "4k7", "6k8", "10k"]
RATINGS = ["10V", "16V", "25V", "35V", "50V"]
PACKAGES = ["60", "45", "35", "25"]


def rule_fix(design: dict, finding: dict) -> dict | None:
    rule, ref = finding["rule"], finding["ref"]
    if rule == "decoupling":
        options = [{"action": "add_decoupling", "ref": ref, "net": finding["net"], "value": "100nF"}]
    elif rule == "capacitor-derating":
        options = [{"action": "set_field", "ref": ref, "field": "VoltageRating", "value": v} for v in RATINGS]
    elif rule == "regulator-thermal":
        options = [{"action": "set_field", "ref": ref, "field": "ThetaJA", "value": v} for v in PACKAGES]
    elif ref in design["parts"]:
        values = E12 if rule == "led-current" else ["2k2", "3k3", "1k5", "4k7"]
        options = [{"action": "set_value", "ref": ref, "value": v} for v in values]
    else:
        return None
    for change in options:
        if physics.verify(design, finding["id"], change)[0]:
            return change
    return None


def _extract(text: str) -> dict | None:
    m = re.search(r"\{.*\}", text, re.S)
    if not m:
        return None
    try:
        d = json.loads(m.group(0))
    except ValueError:
        return None
    return d if isinstance(d, dict) else None


RULES_LABEL = "Rules engine (no model)"
MODEL_LABEL = "Model proposal, re-checked by the rules engine"


def propose(design: dict, finding: dict, use_model: bool = False, visitor: str = "anon") -> dict:
    note = None
    if use_model:
        answer = llm.chat(SYSTEM, ask(design, finding), visitor, 90)
        if answer["text"]:
            change = _extract(answer["text"])
            if change is None:
                note = "The model did not answer with a change, so the rules engine proposed instead."
            else:
                reason = str(change.pop("reason", ""))[:240]
                ok, why = physics.verify(design, finding["id"], change)
                if ok:
                    return {"source": "model", "label": MODEL_LABEL, "change": change, "reason": reason,
                            "verified": True, "check": why, "note": None}
                note = f"The model's answer was thrown away ({why}); the rules engine proposed instead."
        else:
            note = f"No model answer ({answer['error'] or 'empty'}); the rules engine proposed instead."
    change = rule_fix(design, finding)
    if change is None:
        return {"source": "rules", "label": RULES_LABEL, "change": None, "reason": "", "verified": False,
                "check": "no single part change clears this safely; it needs an engineer", "note": note}
    return {"source": "rules", "label": RULES_LABEL, "change": change,
            "reason": "Smallest standard value that passes every check.", "verified": True,
            "check": physics.verify(design, finding["id"], change)[1], "note": note}
