"""Rules only: screening, stage gate, priority and pilot decision. No model call here."""

import re

from .data import CHECKS, PARTNERS, RESTRICTED_PLACES

CHECK_KEYS = [k for k, _, _ in CHECKS]
RISKS = ("low", "medium", "high")

_PATTERNS = [
    ("EMAIL", "email address", re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]*\w")),
    ("PHONE", "phone number", re.compile(r"\+?\d[\d ()-]{7,}\d")),
    ("AMOUNT", "money amount", re.compile(r"(?:[$£€]\s?\d[\d,]*(?:\.\d+)?)")),
    ("ADDRESS", "street address", re.compile(r"\b\d{1,5} (?:[A-Z][a-z]+ )+(?:Road|Street|Lane|Avenue)\b")),
    ("PERSON", "person's name", re.compile(r"\b(?:(?:Mr|Mrs|Ms|Dr|Pastor|Rev)\.? |(?<=Coordinator ))[A-Z][a-z]+(?: [A-Z][a-z]+)?")),
]


def screen(text: str) -> dict:
    """Replace what the rules recognise and say whether the text may go to a model at all."""
    found: list[dict] = []
    out = text
    places = [p for p in RESTRICTED_PLACES if re.search(rf"\b{re.escape(p)}\b", text, re.I)]
    partners = [p for p in PARTNERS if re.search(rf"\b{re.escape(p)}\b", text, re.I)]
    rules = list(_PATTERNS)
    rules += [("PLACE", "restricted-context place", re.compile(rf"\b{re.escape(p)}\b", re.I)) for p in places]
    rules += [("PARTNER", "partner organization", re.compile(rf"\b{re.escape(p)}\b", re.I)) for p in partners]
    for tag, label, rx in rules:
        seen: dict[str, str] = {}

        def swap(m, tag=tag, label=label, seen=seen):
            value = m.group(0)
            if value not in seen:
                seen[value] = f"[{tag} {len(seen) + 1}]"
                found.append({"kind": label, "value": value, "replaced_with": seen[value]})
            return seen[value]

        out = rx.sub(swap, out)
    if places:
        verdict, why = "stop", "It names a restricted-context place. Do not send it to an AI tool, even with names removed. Ask data protection."
    elif found:
        verdict, why = "redacted", "Sensitive details were replaced. Read the safe copy before you use it."
    else:
        verdict, why = "clear", "The rules found nothing. They only know these patterns, so read it yourself too."
    return {"verdict": verdict, "why": why, "found": found, "safe_text": out}


def blockers(reviews: dict) -> list[str]:
    """What still stops a request from piloting."""
    out = []
    for key, label, _ in CHECKS:
        r = reviews.get(key)
        if not r:
            out.append(f"{label}: not reviewed")
        elif r["risk"] == "high":
            out.append(f"{label}: high risk ({r['reviewer']})")
    return out


def hours_per_month(req: dict) -> float:
    return round(req["people"] * req["runs"] * req["minutes"] / 60, 1)


def decision(weeks: list[dict], people: int) -> dict:
    if not weeks:
        return {"call": "No data", "why": "Log a week of the pilot."}
    w = weeks[-1]
    fixes = w["needed_fix"] / w["checked"] if w["checked"] else 1.0
    reach = w["users"] / people
    if not w["checked"]:
        return {"call": "Change", "why": "No outputs were checked by a person."}
    if fixes > 0.3 and w["confidence"] < 3:
        return {"call": "Stop", "why": f"{fixes:.0%} of checked outputs needed fixes and confidence is {w['confidence']} of 5."}
    if fixes > 0.15:
        return {"call": "Change", "why": f"{fixes:.0%} of checked outputs needed fixes. The limit is 15%."}
    if reach < 0.6:
        return {"call": "Change", "why": f"{w['users']} of {people} people used it. Coach the team before widening."}
    return {"call": "Continue", "why": f"{w['users']} of {people} people used it and {fixes:.0%} of checked outputs needed fixes."}


def stage(reviews: dict, weeks: list[dict], people: int, adopted: bool) -> str:
    if blockers(reviews):
        return "Review"
    if adopted and decision(weeks, people)["call"] == "Continue":
        return "Everyday use"
    return "Pilot"
