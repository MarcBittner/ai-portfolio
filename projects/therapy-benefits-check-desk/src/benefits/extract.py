"""Reads the documents, scores each field from the evidence, and decides file or hand to a person."""

from __future__ import annotations

import re

THRESHOLD = 0.85

FIELDS = {
    "member_id": ("Member ID", r"member id:?\s*([A-Z0-9?]{6,})"),
    "status": ("Coverage status", r"coverage status:?\s*(active|inactive|terminated)"),
    "copay": ("Therapy copay ($)", r"(?:therapy visit copay|therapy copay):?\s*\$([\d,]+)"),
    "deductible": ("Deductible remaining ($)", r"deductible remaining:?\s*\$([\d,]+)"),
    "visits": ("Therapy visits remaining", r"visits remaining[^:\n]*:\s*(\d+)"),
    "prior_auth": ("Prior authorization", r"prior authorization:?\s*([^\n]+)"),
    "other_coverage": ("Other coverage", r"(?:covered under|secondary (?:plan|insurance):?)[^\n]*?\b((?:[A-Z][a-z]+ )+Health)\b"),
}
HEDGE = re.compile(r"\b(may|might|varies|call to confirm|subject to|possibly)\b", re.I)
# A card is printed once a year; benefit amounts on it alone are not proof.
CARD_ONLY_STALE = {"copay", "deductible", "visits", "status", "prior_auth"}

QUESTIONS = {
    "member_id": "Can you confirm the member ID, character by character?",
    "status": "Is the plan active on the date of service?",
    "copay": "What is the member's copay for an outpatient therapy visit today?",
    "deductible": "How much of the deductible is still open?",
    "visits": "How many therapy visits are left this benefit year?",
    "prior_auth": "Does this CPT code need prior authorization, and from which visit?",
    "other_coverage": "The family mentions a second plan. Which plan is primary?",
}


def _norm(name: str, raw: str) -> str:
    v = raw.strip().rstrip(".")
    if name == "status":
        return "active" if v.lower() == "active" else "inactive"
    if name == "prior_auth":
        low = v.lower()
        return "not required" if low.startswith("not required") else "required" if low.startswith("required") else v
    return v.replace(",", "")


def _hits(name: str, text: str) -> list[dict]:
    pattern = FIELDS[name][1]
    flags = 0 if name == "other_coverage" else re.I
    out = []
    for line in text.splitlines():
        m = re.search(pattern, line, flags)
        if m:
            out.append({"value": _norm(name, m.group(1)), "line": line.strip()})
    return out


def _field(name: str, value, confidence: float, reason: str, evidence: list[str]) -> dict:
    return {"name": name, "label": FIELDS[name][0], "value": value, "confidence": confidence,
            "reason": reason, "evidence": evidence}


def read_field(name: str, docs: dict[str, str]) -> dict:
    if name == "other_coverage":
        for source, text in docs.items():
            hit = _hits(name, text)
            if hit:
                return _field(name, hit[0]["value"], 0.6, "a second plan is mentioned and not yet verified",
                              [f"{source}: {hit[0]['line']}"])
        return _field(name, "none", 0.9, "no second plan mentioned", [])
    found = {s: _hits(name, t)[0] for s, t in docs.items() if _hits(name, t)}
    evidence = [f"{s}: {h['line']}" for s, h in found.items()]
    if not found:
        return _field(name, None, 0.0, "not stated in any document", [])
    if any(HEDGE.search(h["line"]) for h in found.values()):
        return _field(name, None, 0.4, "the source hedges instead of answering", evidence)
    readable = {s: h for s, h in found.items() if "?" not in h["value"]}
    if not readable:
        return _field(name, next(iter(found.values()))["value"], 0.3, "part of it cannot be read", evidence)
    values = {h["value"] for h in readable.values()}
    if len(values) > 1:
        said = ", ".join(f"{s} says {h['value']}" for s, h in readable.items())
        return _field(name, None, 0.35, f"sources disagree: {said}", evidence)
    value = values.pop()
    if len(readable) > 1:
        return _field(name, value, 0.98, "two sources agree", evidence)
    if "insurer page" in readable:
        return _field(name, value, 0.92, "stated on the insurer page", evidence)
    if name in CARD_ONLY_STALE:
        return _field(name, value, 0.6, "only on the card, which may be out of date", evidence)
    return _field(name, value, 0.88, "read clearly from the card", evidence)


def documents(case: dict) -> dict[str, str]:
    return {"card": case.get("card", ""), "insurer page": case.get("page", ""), "intake note": case.get("intake", "")}


def read_v2(case: dict) -> list[dict]:
    docs = documents(case)
    return [read_field(n, docs) for n in FIELDS]


def read_v1(case: dict) -> list[dict]:
    """The naive baseline kept for comparison: take the first match and trust it."""
    docs = documents(case)
    out = []
    for name in FIELDS:
        hit = next((h for t in docs.values() for h in _hits(name, t)), None)
        if name == "other_coverage" and not hit:
            out.append(_field(name, "none", 0.9, "first match", []))
        else:
            out.append(_field(name, hit["value"] if hit else None, 0.9 if hit else 0.0, "first match",
                              [hit["line"]] if hit else []))
    return out


def decide(fields: list[dict], case: dict) -> dict:
    by = {f["name"]: f for f in fields}
    low = [f for f in fields if f["confidence"] < THRESHOLD]
    ended = by["status"]["value"] == "inactive" and by["status"]["confidence"] >= THRESHOLD
    if ended:
        low = [f for f in low if f["name"] == "other_coverage"]
    route = "person" if low or ended else "file"
    questions = [QUESTIONS[f["name"]] for f in low]
    steps = []
    if ended:
        steps.append("Do not bill the plan on the card: it has ended.")
        if by["other_coverage"]["value"] != "none":
            steps.append(f"Possible coverage found: {by['other_coverage']['value']}. Verify it before the first visit.")
    if route == "person":
        steps.append(f"Hand to a person with {len(questions)} question(s) for the insurer or family." if questions
                     else "Hand to a person to collect a current plan.")
    else:
        steps.append("File the benefits to the patient record.")
    auth = None
    if by["prior_auth"]["value"] == "required" and not ended:
        docs = re.search(r"documents required:\s*([^\n]+)", case.get("page", ""), re.I)
        needed = [d.strip() for d in docs.group(1).split(",")] if docs else []
        attached = re.search(r"attached:\s*([^\n]+)", case.get("intake", ""), re.I)
        have = attached.group(1).lower() if attached else ""
        auth = [{"document": d, "attached": d.lower() in have} for d in needed]
        missing = [a["document"] for a in auth if not a["attached"]]
        steps.append("Prior authorization packet opened. " + (f"Still missing: {', '.join(missing)}." if missing else "All documents attached."))
    return {"route": route, "open": [f["name"] for f in low], "questions": questions, "steps": steps, "prior_auth_packet": auth}
