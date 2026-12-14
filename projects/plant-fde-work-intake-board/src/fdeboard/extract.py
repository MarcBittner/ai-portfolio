"""Rules read a problem report into fixed fields. A model may propose the fields instead; validate() decides whether to accept them."""

from __future__ import annotations

import re

LOSS = {
    "downtime": ["stops", "stoppage", "waiting on maintenance", "line down", "breakdown", "alarm"],
    "changeover": ["changeover", "setup sheet", "color change", "die change"],
    "quality": ["scrap", "rework", "typos", "defect", "offset"],
    "traceability": ["trace", "module lot", "which lot", "lot number", "genealogy", "recall"],
    "manual_entry": ["retype", "re-enter", "spreadsheet", "paper", "binder", "by hand"],
    "material": ["stock", "inventory", "shortage", "runs out"],
}
SYSTEMS = ["MES", "ERP", "CNC", "PLC", "SCADA", "CMMS", "spreadsheet", "paper", "binder", "tester", "controller"]
DIGITAL = {"MES", "ERP", "CNC", "PLC", "SCADA", "CMMS", "spreadsheet", "tester", "controller"}
ORDER = ["traceability", "downtime", "changeover", "quality", "material", "manual_entry"]
FIELDS = {"loss", "hours_per_week", "systems", "data_source_digital", "scope"}


def _hours(text: str) -> float | None:
    low = text.lower()
    m = re.search(r"(\d+(?:\.\d+)?)\s*(?:hours?|hrs?)\s*(?:a|per|each)\s*week", low)
    if m:
        return float(m.group(1))
    m = re.search(r"(\d+(?:\.\d+)?)\s*(?:hours?|hrs?)\s*of\s*line stoppage a week", low)
    if m:
        return float(m.group(1))
    m = re.search(r"about (\d+(?:\.\d+)?) hours a week", low)
    if m:
        return float(m.group(1))
    m = re.search(r"takes (\d+)\s*minutes? per [a-z ]*?change,\s*(\d+) changes a week", low)
    if m:
        return round(int(m.group(1)) * int(m.group(2)) / 60, 1)
    m = re.search(r"scrap about (\d+) [a-z]+ a month", low)
    if m:
        return round(int(m.group(1)) * 0.25 / 4.3, 1)
    return None


def by_rules(text: str) -> dict:
    low = text.lower()
    scores = {k: sum(len(re.findall(rf"\b{re.escape(w)}", low)) for w in ws) for k, ws in LOSS.items()}
    best = [k for k in ORDER if scores[k] == max(scores.values())] if max(scores.values()) else []
    systems = [s for s in SYSTEMS if re.search(rf"\b{re.escape(s.lower())}\b", low)]
    words = len(low.split())
    scope = "whole-plant" if re.search(r"whole plant|from scratch|every line|entire", low) else "single-process"
    return {
        "loss": best[0] if best else None,
        "hours_per_week": _hours(text),
        "systems": systems,
        "data_source_digital": any(s in DIGITAL for s in systems),
        "scope": scope if words > 3 else "single-process",
    }


def validate(plan: object) -> dict | None:
    if not isinstance(plan, dict) or set(plan) - FIELDS:
        return None
    loss, hrs, systems = plan.get("loss"), plan.get("hours_per_week"), plan.get("systems", [])
    if loss is not None and loss not in LOSS:
        return None
    if hrs is not None and (isinstance(hrs, bool) or not isinstance(hrs, int | float) or not 0 <= hrs <= 200):
        return None
    if not isinstance(systems, list) or any(s not in SYSTEMS for s in systems):
        return None
    if plan.get("scope", "single-process") not in ("single-process", "whole-plant"):
        return None
    return {
        "loss": loss,
        "hours_per_week": hrs,
        "systems": systems,
        "data_source_digital": bool(plan.get("data_source_digital", any(s in DIGITAL for s in systems))),
        "scope": plan.get("scope", "single-process"),
    }
