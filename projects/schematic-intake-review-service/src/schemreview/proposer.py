"""Fix proposals: a model suggests, the checker decides whether the suggestion may be approved."""

from __future__ import annotations

import json
import re
import time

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


def propose(design: dict, finding: dict, visitor: str) -> dict:
    started = time.monotonic()
    answer = llm.chat(SYSTEM, ask(design, finding), visitor, 90)
    seconds = round(time.monotonic() - started, 2)
    model = {"tier": answer["tier"], "label": answer["label"], "seconds": seconds, "rejected": None}
    if answer["text"]:
        change = _extract(answer["text"])
        if change is None:
            model["rejected"] = {"why": "the model did not answer with a change"}
        else:
            reason = str(change.pop("reason", ""))[:240]
            ok, why = physics.verify(design, finding["id"], change)
            if ok:
                return {"source": "model", "change": change, "reason": reason, "verified": True,
                        "check": why, "model": model}
            model["rejected"] = {"change": change, "why": why}
    else:
        model["rejected"] = {"why": answer["error"] or "empty answer"}
    change = rule_fix(design, finding)
    if change is None:
        return {"source": "rules", "change": None, "reason": "", "verified": False,
                "check": "no single part change clears this safely; it needs an engineer", "model": model}
    return {"source": "rules", "change": change, "reason": "Smallest standard value that passes every check.",
            "verified": True, "check": physics.verify(design, finding["id"], change)[1], "model": model}
