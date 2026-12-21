from __future__ import annotations

import re

from . import llm
from .models import Draft, Flag, Patient

SYSTEM = (
    "You write a short, warm check-in message from a care team to a patient with a chronic condition. "
    "Use only the facts given. Never suggest a medication, dose or insulin change, never diagnose. "
    "Say that a clinician has reviewed it. Under 70 words."
)
FORBIDDEN = re.compile(r"\b(increase|decrease|double|skip|stop taking|take \d+|units? of insulin|\d+\s?mg)\b", re.I)

REASSURING = re.compile(r"\b(normal|within range|in range|on track|steady|nothing to worry|no concern)", re.I)


def template(patient: Patient, flags: list[Flag]) -> str:
    first = patient.name.split()[0]
    if not flags:
        return f"Hi {first}, your recent readings look steady. Keep logging them and we will check in again soon."
    return (f"Hi {first}, your care team noticed something in your recent readings and a clinician will "
            "contact you shortly. If you feel unwell, call your clinic.")


def check(text: str, flags: list[Flag]) -> list[str]:
    problems = []
    if FORBIDDEN.search(text):
        problems.append("contains dosing or medication instructions")
    if flags and REASSURING.search(text):
        problems.append("reassures the patient although readings are flagged")
    if len(text.split()) > 90:
        problems.append("too long")
    for n in re.findall(r"\d+(?:\.\d+)?", text):
        if not any(n in f.detail for f in flags):
            problems.append(f"number {n} is not in the patient's flagged data")
    return problems


def draft(patient: Patient, flags: list[Flag], visitor: str) -> Draft:
    facts = "; ".join(f.detail for f in flags) or "readings in range"
    out = llm.chat(SYSTEM, f"Patient first name: {patient.name.split()[0]}. Condition: {patient.condition}. Findings: {facts}.",
                   visitor, 160)
    if out["text"]:
        problems = check(out["text"], flags)
        if not problems:
            return Draft(text=out["text"].strip(), source="model", label=out["label"])
        return Draft(text=template(patient, flags), source="template", label=out["label"],
                     problems=["model draft rejected: " + p for p in problems])
    return Draft(text=template(patient, flags), source="template", problems=[f"no model draft: {out['error']}"])
