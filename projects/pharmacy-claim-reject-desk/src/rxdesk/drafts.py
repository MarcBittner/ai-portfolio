"""The model writes the outgoing message; the checker decides whether it may be used."""
from __future__ import annotations

import re

from rxdesk import llm
from rxdesk.data import ALL_DRUGS
from rxdesk.resolver import Fix

SYSTEM = (
    "You write one short message for a pharmacy. Use only the facts given. Include the reference number. "
    "No greeting names, no medical advice, no promises about coverage or approval. Under 45 words."
)
BANNED = {
    "gives medical advice": r"\b(you should (take|stop|double|skip)|stop taking|double (the|your) dose|it is safe)\b",
    "promises an outcome": (
        r"\b(has been approved|is approved|guarantee\w*|will be covered|is now covered|free of charge)\b"
    ),
}


def _drug_names(text: str) -> set[str]:
    return {d for d in ALL_DRUGS if re.search(rf"\b{re.escape(d.split()[0])}\b", text, re.I)}


def facts_for(claim: dict, fix: Fix) -> list[str]:
    lines = [f"Reference {claim['ref']}", f"Request: {fix.title}"]
    if fix.audience == "patient":
        lines += [f"Pharmacy: {claim['pharmacy']}", "Ask the patient to call the pharmacy."]
        if fix.send_on:
            lines.append(f"Refill date {fix.send_on}")
        if fix.action == "refill_reminder":
            lines.append(f"Their refill was due {fix.changes['due']}")
        if fix.action == "quote_cash":
            lines.append(f"Cash price ${claim['facts']['cash_price']}")
        if fix.action == "reduce_quantity":
            lines.append(f"Plan covers {fix.changes['qty']} units per fill")
        # Texts to patients never name the medicine.
        lines[1] = "Request: please call us about your prescription"
        return lines
    lines += [f"Pharmacy: {claim['pharmacy']}", f"Patient: {claim['patient']}", f"Medicine: {claim['drug']}",
              f"Plan: {claim['plan']}"]
    return lines + [e for e in fix.evidence if not e.startswith("Counter note")]


def template(claim: dict, fix: Fix) -> str:
    ref, who = claim["ref"], claim["pharmacy"]
    if fix.audience == "patient":
        extra = ""
        if fix.send_on:
            extra = f" We can fill it again on {fix.send_on}."
        elif fix.action == "refill_reminder":
            extra = f" Your refill was due {fix.changes['due']}."
        elif fix.action == "quote_cash":
            extra = f" Your plan did not pay for it; the cash price is ${claim['facts']['cash_price']}."
        elif fix.action == "reduce_quantity":
            extra = f" Your plan covers {fix.changes['qty']} units per fill."
        elif fix.action == "request_card":
            extra = " Please bring your current insurance card."
        return f"{who}: we have an update on your prescription.{extra} Please call us and mention {ref}."
    facts = "; ".join(e.rstrip(".") for e in fix.evidence if not e.startswith("Counter note"))
    return (f"{who}, ref {ref}. {fix.title}. Patient: {claim['patient']}. Medicine: {claim['drug']}. "
            f"Plan: {claim['plan']}. {facts}.")


def check(text: str, claim: dict, fix: Fix) -> list[str]:
    """Reasons the draft cannot be sent. Empty means it passes."""
    problems = []
    if claim["ref"].lower() not in text.lower():
        problems.append("missing the reference number")
    if len(text) > 700:
        problems.append("too long")
    source = " ".join(facts_for(claim, fix) + [template(claim, fix), claim["ref"], fix.title, *fix.evidence])
    known = set(re.findall(r"\d+", source))
    invented = sorted({n for n in re.findall(r"\d+", text) if n not in known and n.lstrip("0") not in known})
    if invented:
        problems.append("contains numbers that are not in the record: " + ", ".join(invented))
    named = _drug_names(text)
    if fix.audience == "patient" and named:
        problems.append("names a medicine in a patient text: " + ", ".join(sorted(named)))
    elif named - _drug_names(source):
        problems.append("names a medicine that is not on this claim: " + ", ".join(sorted(named - _drug_names(source))))
    for why, pattern in BANNED.items():
        if re.search(pattern, text, re.I):
            problems.append(why)
    return problems


def draft(claim: dict, fix: Fix, visitor: str = "") -> dict:
    to = {"patient": "a text message to the patient", "prescriber": "a fax to the prescriber",
          "payer": "a note to the insurer help desk", "pharmacist": "a note for the pharmacy file"}[fix.audience]
    reply = llm.chat(SYSTEM, f"Write {to}.\n" + "\n".join(facts_for(claim, fix)), visitor)
    if reply is None:
        return {"text": template(claim, fix), "source": "built-in template (no model answered)", "rejected": None}
    problems = check(reply.text, claim, fix)
    if problems:
        return {"text": template(claim, fix), "source": "built-in template (model draft was rejected)",
                "rejected": {"text": reply.text, "problems": problems, "model": reply.label}}
    return {"text": reply.text, "source": reply.label, "rejected": None}
