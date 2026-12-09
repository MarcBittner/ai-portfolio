"""The two places a model is used: guessing a net class from names, and explaining a violation. Code checks both."""
from __future__ import annotations

import re

from . import llm
from .board import CLASSES

NAME_RULES = [
    (r"(^|_)(USB|D[PN]$)", "usb_diff"),
    (r"(24|36|48|60)V|(^|_)HV(_|$)", "high_voltage"),
    (r"VBUS|VCC|VDD|3V3|5V|12V|RAIL|PWR", "power_3a"),
]


def by_name(net: str) -> str:
    return next((c for pattern, c in NAME_RULES if re.search(pattern, net.upper())), "signal")


def suggest_class(net: str, neighbours: list[str], visitor: str) -> dict:
    options = "\n".join(f"{k}: {v['label']}" for k, v in CLASSES.items())
    r = llm.chat("You assign PCB net classes. Answer with one class id from the list and nothing else.",
                 f"Classes:\n{options}\n\nNet name: {net}\nOther nets on the board: {', '.join(neighbours)}",
                 visitor, 12)
    named = [k for k in CLASSES if re.search(rf"\b{k}\b", r["text"])]
    rule = by_name(net)
    if len(named) != 1:
        why = r["error"] or "the model did not name exactly one known class"
        return {"class": rule, "source": "name rules", "note": f"Name rules used: {why}.", "tier": r["tier"]}
    if rule == "high_voltage" and named[0] != rule:
        return {"class": rule, "source": "name rules", "tier": r["tier"],
                "note": f"Model said {named[0]}. Overruled: the name states a high voltage."}
    return {"class": named[0], "source": "model", "note": f"Proposed by {r['label'] or 'the model'}.",
            "tier": r["tier"]}


def _numbers(text: str) -> set[float]:
    return {float(x) for x in re.findall(r"(?<![A-Za-z_\d])\d+(?:\.\d+)?(?![A-Za-z_\d])", text)}


def explain(violation: dict, fix: dict, visitor: str) -> dict:
    outcome = f"Verified fix: {fix['summary']}." if fix["ok"] else fix["reason"]
    facts = f"{violation['text']} {outcome}"
    r = llm.chat("Explain a PCB design-rule violation to a hardware engineer in two short sentences: the physical "
                 "risk, then what to do. Use only the facts given. Do not state any other number.",
                 facts, visitor, 90)
    text = r["text"].strip()
    if text and _numbers(text) <= _numbers(facts):
        return {"text": text, "source": "model", "label": r["label"], "tier": r["tier"]}
    why = r["error"] or ("the model stated a number the checker did not measure" if text else "empty answer")
    return {"text": facts, "source": "checker", "label": None, "tier": r["tier"], "note": why}
