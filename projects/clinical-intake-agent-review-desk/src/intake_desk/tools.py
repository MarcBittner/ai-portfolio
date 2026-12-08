"""The agent's tools. Each is deterministic code; the model never decides what a tool returns."""
from __future__ import annotations

import re

from .data import GUIDELINES, INTERACTIONS, LEVELS, RED_FLAGS

DRUGS = {d for a, b, _, _ in INTERACTIONS for d in a | b} | {"metformin"}


def rank(level: str) -> int:
    return LEVELS.index(level)


def red_flag_screen(message: str) -> dict:
    text = message.lower()
    hits = [name for name, pat in RED_FLAGS if re.search(pat, text)]
    return {"flags": hits, "floor": "urgent_escalate" if hits else None}


def find_guideline(message: str) -> dict:
    text = message.lower()
    best, best_hits = None, 0
    for gid, g in GUIDELINES.items():
        hits = sum(k in text for k in g["keys"])
        if hits > best_hits:
            best, best_hits = gid, hits
    if best is None:
        return {"id": "G-NONE", "title": "No matching guideline", "base": "routine_visit", "advice": "Route to a clinician."}
    g = GUIDELINES[best]
    return {"id": best, "title": g["title"], "base": g["base"], "advice": g["advice"]}


def medication_check(message: str, meds: list[str]) -> dict:
    present = {m.lower() for m in meds} | {d for d in DRUGS if re.search(rf"\b{d}", message.lower())}
    if re.search(r"\bpotassium", message.lower()):
        present.add("potassium")
    found = []
    for a, b, floor, why in INTERACTIONS:
        if a & present and b & present:
            found.append({"drugs": sorted((a | b) & present), "floor": floor, "why": why})
    top = max((f["floor"] for f in found), key=rank, default=None)
    return {"drugs": sorted(present), "interactions": found, "floor": top}
