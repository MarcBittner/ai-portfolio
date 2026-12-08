"""Review gate for model-written partner copy. Code owns the facts; text that states a number the
calculator did not produce, or makes an absolute promise, is rejected and the template is used."""
from __future__ import annotations

import re

BANNED = [r"\bguarantee[sd]?\b", r"\b100\s*%", r"\bnever (fail|lose|lost)", r"\bunbreakable\b",
          r"\bzero (data )?loss\b", r"\bimpossible to\b", r"\bfully (secure|protected)\b", r"\bcertified\b"]


def _numbers(text: str) -> set[float]:
    return {float(x.replace(",", "")) for x in re.findall(r"\d[\d,]*(?:\.\d+)?", text)}


def check(text: str, allowed: set[float], context: str = "") -> dict:
    problems = []
    for pat in BANNED:
        if m := re.search(pat, text, re.I):
            problems.append(f"absolute claim: '{m.group(0)}'")
    stray = sorted(n for n in _numbers(text) - allowed if n not in _numbers(context))
    if stray:
        problems.append("number not produced by the calculator: " + ", ".join(f"{n:g}" for n in stray))
    return {"passed": not problems, "problems": problems}
