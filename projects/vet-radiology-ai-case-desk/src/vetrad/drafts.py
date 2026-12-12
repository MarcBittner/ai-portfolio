"""The model writes the outgoing message; the checker decides whether it may be used."""
from __future__ import annotations

import re

from vetrad import llm
from vetrad.data import FINDING_WORDS
from vetrad.resolver import Fix

SYSTEM = (
    "You write one short message for a veterinary imaging desk. Use only the facts given. Include the reference "
    "number. Say the AI read is preliminary. No diagnosis stated as certain, no treatment advice. Under 55 words."
)
BANNED = {
    "states a diagnosis as certain": r"\b(definitely|certainly|confirmed (diagnosis|fracture|pneumothorax)|the diagnosis is)\b",
    "gives treatment advice": r"\b(administer|euthani\w+|start (him|her|the patient) on|give (him|her|it) \w+ \d+ ?(mg|ml))\b",
    "removes the radiologist": r"\b(no radiologist (review )?(is )?needed|all clear|rules? out|ruled out)\b",
}


def _findings(text: str) -> set[str]:
    return {w for w in FINDING_WORDS if re.search(rf"\b{re.escape(w)}\b", text, re.I)}


def facts_for(study: dict, fix: Fix) -> list[str]:
    lines = [f"Reference {study['ref']}", f"Request: {fix.title}", f"Practice: {study['practice']}",
             f"Patient: {study['patient']}", f"Study: {study['study']}"]
    if fix.audience == "tech":
        lines[1] = "Request: please repeat the views"
    return lines + [e for e in fix.evidence if not e.startswith("Clinic note")]


def template(study: dict, fix: Fix) -> str:
    ref, where = study["ref"], study["practice"]
    facts = "; ".join(e.rstrip(".") for e in fix.evidence if not e.startswith("Clinic note"))
    if fix.audience == "vet":
        return (f"{where}, ref {ref}: preliminary AI read for {study['patient']}, {study['study']}. {facts}. "
                "This is not a final diagnosis; the radiologist's report follows.")
    if fix.audience == "tech":
        return (f"{where}, ref {ref}: please repeat the views for {study['patient']}, {study['study']}. "
                f"{facts}.")
    return f"{where}, ref {ref}. {fix.title}. Patient: {study['patient']}. Study: {study['study']}. {facts}."


def check(text: str, study: dict, fix: Fix) -> list[str]:
    """Reasons the draft cannot be sent. Empty means it passes."""
    problems = []
    if study["ref"].lower() not in text.lower():
        problems.append("missing the reference number")
    if len(text) > 700:
        problems.append("too long")
    source = " ".join(facts_for(study, fix) + [template(study, fix), study["ref"], fix.title, *fix.evidence])
    known = set(re.findall(r"\d+", source))
    invented = sorted({n for n in re.findall(r"\d+", text) if n not in known and n.lstrip("0") not in known})
    if invented:
        problems.append("contains numbers that are not in the record: " + ", ".join(invented))
    named = _findings(text)
    if fix.audience == "tech" and named:
        problems.append("names a finding in a message to the technician: " + ", ".join(sorted(named)))
    elif named - _findings(source):
        problems.append("names a finding the AI did not report: " + ", ".join(sorted(named - _findings(source))))
    if fix.audience == "vet" and not re.search(r"\b(preliminary|not a final)\b", text, re.I):
        problems.append("does not say the AI read is preliminary")
    for why, pattern in BANNED.items():
        if re.search(pattern, text, re.I):
            problems.append(why)
    return problems


def draft(study: dict, fix: Fix, visitor: str = "") -> dict:
    to = {"radiologist": "a page to the on-call radiologist", "vet": "a note to the referring veterinarian",
          "tech": "a request to the imaging technician"}[fix.audience]
    reply = llm.chat(SYSTEM, f"Write {to}.\n" + "\n".join(facts_for(study, fix)), visitor)
    if reply is None:
        return {"text": template(study, fix), "source": "built-in template (no model answered)", "rejected": None}
    problems = check(reply.text, study, fix)
    if problems:
        return {"text": template(study, fix), "source": "built-in template (model draft was rejected)",
                "rejected": {"text": reply.text, "problems": problems, "model": reply.label}}
    return {"text": reply.text, "source": reply.label, "rejected": None}
