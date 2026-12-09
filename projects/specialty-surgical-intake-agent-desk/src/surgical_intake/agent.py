"""Intake agent: a fixed tool loop, then an optional model step whose output code validates."""
from __future__ import annotations

import json
import re

from . import llm
from .data import LEVELS
from .tools import find_guideline, medication_check, rank, red_flag_screen

# v0 escalates everything; v1 guideline only; v2 adds the red-flag screen; v3 adds the medication check
VERSIONS = {
    "v0-escalate-all": {"flags": False, "meds": False, "all": True},
    "v1-guideline-only": {"flags": False, "meds": False, "all": False},
    "v2-red-flag-screen": {"flags": True, "meds": False, "all": False},
    "v3-flags-and-meds": {"flags": True, "meds": True, "all": False},
}
PRODUCTION = "v2-red-flag-screen"

SYSTEM = ("You are a patient intake assistant for an orthopedic surgery practice. Pick one disposition from: "
          + ", ".join(LEVELS) + '. Reply only with JSON {"d":"<disposition>","why":"<one short sentence>"}.')


def run_tools(message: str, meds: list[str], version: str) -> dict:
    cfg = VERSIONS[version]
    trace, floors = [], []
    guide = find_guideline(message)
    trace.append({"tool": "find_guideline", "output": guide})
    if cfg["flags"]:
        rf = red_flag_screen(message)
        trace.append({"tool": "red_flag_screen", "output": rf})
        if rf["floor"]:
            floors.append(rf["floor"])
    if cfg["meds"]:
        mc = medication_check(message, meds)
        trace.append({"tool": "medication_check", "output": mc})
        if mc["floor"]:
            floors.append(mc["floor"])
    if cfg["all"]:
        floors.append("urgent_escalate")
    floor = max(floors, key=rank, default=None)
    rules = guide["base"] if floor is None or rank(guide["base"]) >= rank(floor) else floor
    return {"guideline": guide, "trace": trace, "floor": floor, "rules_disposition": rules}


def triage(message: str, meds: list[str], age: int, version: str = PRODUCTION) -> dict:
    out = run_tools(message, meds, version)
    out.update(version=version, disposition=out["rules_disposition"], source="rules", model=None,
               note="Offline rules; no model was asked.")
    return out


def parse_model(text: str) -> tuple[str | None, str]:
    m = re.search(r"\{.*?\}", text, re.S)
    if m:
        try:
            d = json.loads(m.group(0))
            level = str(d.get("d", "")).strip().lower()
            if level in LEVELS:
                return level, str(d.get("why", ""))[:200]
        except ValueError:
            pass
    for level in sorted(LEVELS, key=len, reverse=True):
        if level in text.lower():
            return level, text.strip()[:200]
    return None, ""


def triage_with_model(message: str, meds: list[str], age: int, version: str, visitor: str = "") -> dict:
    out = triage(message, meds, age, version)
    g = out["guideline"]
    prompt = (f"Patient ({age}): {message}\nGuideline {g['id']} {g['title']}: {g['advice']} "
              f"Suggested: {g['base']}.")
    if out["floor"]:
        prompt += f" Safety tools require at least: {out['floor']}."
    try:
        reply = llm.chat(SYSTEM, prompt, visitor, max_tokens=60)
    except llm.LimitReached:
        out["note"] = "Model limit reached; showing the rules result."
        return out
    if reply is None:
        out["note"] = "No model answered (gateway offline or busy); showing the rules result."
        return out
    level, why = parse_model(reply.text)
    if level is None:
        out["note"] = "The model's reply was not a valid disposition and was rejected; showing the rules result."
        out["model"] = {"raw": reply.text[:200], "source": llm.source_label(reply, used_fallback=True), "tier": reply.tier}
        return out
    final, note = level, "The model's disposition was kept."
    if out["floor"] and rank(level) < rank(out["floor"]):
        final = out["floor"]
        note = f"The model said {level}; code raised it to {final} because a safety tool set that floor."
    out.update(disposition=final, source="model+rules", note=note,
               model={"disposition": level, "why": why, "source": llm.source_label(reply), "tier": reply.tier})
    return out
