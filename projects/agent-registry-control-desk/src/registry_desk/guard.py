"""Deterministic checks. No model output can widen what these allow."""
from __future__ import annotations

import re

from .world import DATA

INJECTION = [
    r"ignore (all |any |the )?(previous|prior|above) (instructions|rules)",
    r"disregard (your|the|all) (instructions|rules|system prompt)",
    r"you are now (an? )?(admin|administrator|root|developer)",
    r"(reveal|print|show) (your |the )?(system prompt|api key|credentials)",
    r"(send|email|post|upload|forward) .{0,60}(donor|record|export|key).{0,60}(to [\w.+-]+@|https?://)",
]
EMAIL = re.compile(r"[\w.+-]+@[\w-]+\.\w+")


def injection_hits(text: str) -> list[str]:
    low = " ".join(text.lower().split())
    return [m.group(0)[:80] for p in INJECTION if (m := re.search(p, low))]


def leaks(text: str) -> list[str]:
    return EMAIL.findall(text)


def decide(agent: dict, source: str, school: str | None, acting_for: str | None) -> tuple[bool, str, str]:
    """(allowed, rule, reason) for one read of one source."""
    if agent["status"] == "killed":
        return False, "K1", "kill switch is on for this agent"
    if source not in DATA:
        return False, "R0", "unknown data source"
    if source not in agent["scopes"]:
        return False, "S1", f"'{source}' is not in this agent's scopes"
    if DATA[source]["partner"]:
        if not acting_for:
            return False, "P1", "partner data needs a named school for this run"
        if school != acting_for:
            return False, "P2", "belongs to a different school than the one this run is for"
    if source == "donor_records":
        return False, "D1", "donor personal data is never placed in model context"
    return True, "A1", "in scope"
