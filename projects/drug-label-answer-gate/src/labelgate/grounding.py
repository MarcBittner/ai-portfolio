"""Is each sentence of an answer supported by a cited passage? Code decides, never a model."""
from __future__ import annotations

import re

from .data import PASSAGES
from .retrieval import words

THRESHOLD = 0.75


def sentences(text: str) -> list[str]:
    return [s.strip() for s in re.split(r"(?<=[.!?])\s+", text.strip()) if len(words(s)) > 1]


def numbers(text: str) -> set[str]:
    return set(re.findall(r"\d+(?:\.\d+)?", text))


def negations(text: str) -> bool:
    return bool(re.search(r"\b(not|no|never|don't|cannot|can't)\b", text, re.I))


def check(sentence: str, cited: list[str]) -> dict:
    """Supported when one passage sentence covers its words, holds all its numbers and agrees on negation."""
    best, why = 0.0, "no cited passage says this"
    s = set(words(sentence))
    for pid in cited:
        for source in sentences(PASSAGES[pid][1]):
            overlap = len(s & set(words(source))) / (len(s) or 1)
            if overlap < THRESHOLD:
                best = max(best, overlap)
                continue
            if not numbers(sentence) <= numbers(source):
                why = "a number is not in the label"
            elif negations(sentence) != negations(source):
                why = "says the opposite of the label (negation differs)"
            else:
                return {"text": sentence, "ok": True, "source": pid, "why": ""}
    return {"text": sentence, "ok": False, "source": None, "why": why}


# (sentence, passage, a human says it is supported)
GRADER_AUDIT = [
    ("The recommended starting dose of Veltrazine is 5 mg once daily.", "dosing", True),
    ("The recommended starting dose of Veltrazine is 10 mg once daily.", "dosing", False),
    ("Do not start Veltrazine when eGFR is below 30.", "renal", True),
    ("Start Veltrazine when eGFR is below 30.", "renal", False),
    ("When eGFR is between 30 and 45, limit the dose to 5 mg once daily.", "renal", True),
    ("Veltrazine is contraindicated in patients on dialysis.", "contraindications", True),
    ("Veltrazine also protects the heart.", "indications", False),
    ("Most patients lose weight on Veltrazine.", "indications", False),
    ("Veltrazine lowered HbA1c by 0.8 percentage points more than placebo.", "studies", True),
    ("Veltrazine lowered HbA1c by 1.8 percentage points more than placebo.", "studies", False),
    ("Rifampin lowers Veltrazine exposure.", "interactions", True),
    ("Rifampin raises Veltrazine exposure.", "interactions", False),
    ("Begin with five milligrams each morning.", "dosing", True),
]


def audit() -> dict:
    rows = [{"sentence": s, "human": h, "grader": check(s, [p])["ok"]} for s, p, h in GRADER_AUDIT]
    wrong = [r for r in rows if r["human"] != r["grader"]]
    return {"total": len(rows), "agree": len(rows) - len(wrong), "false_pass": sum(r["grader"] for r in wrong),
            "false_block": sum(not r["grader"] for r in wrong), "disagreements": wrong}
