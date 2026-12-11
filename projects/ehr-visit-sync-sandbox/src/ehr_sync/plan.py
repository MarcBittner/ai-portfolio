"""Customer profile to workflow map, plan, risks and escalations. Code builds it; the model words the note."""
from __future__ import annotations

import re
from typing import Any

from . import llm

FLOWS = {
    "fhir": [
        ("EHR", "Appointment subscription", "change notifications for booked, rescheduled and cancelled visits"),
        ("Integration", "OAuth client credentials", "token refresh, scopes limited to Appointment, Patient, Practitioner"),
        ("Integration", "GET Appointment/{id}", "re-read the resource on every notification instead of trusting the push"),
        ("Integration", "field mapping", "participant references to patient and NPI; service type to visit type; times to UTC"),
        ("Platform", "schedule update", "visit upserted by EHR id; dispatch and field app updated once"),
    ],
    "hl7": [
        ("EHR", "SIU^S12 / S13 / S15 messages", "new, rescheduled and cancelled appointments leave the EHR as HL7 v2"),
        ("Interface engine", "MLLP to HTTPS bridge", "ACK after the message is stored, not after it is processed"),
        ("Integration", "segment parser", "SCH timing, PID patient, AIP clinician; zone-less times resolved per agency"),
        ("Integration", "reconciliation job", "nightly compare of platform visits against an EHR schedule export"),
        ("Platform", "schedule update", "visit upserted by EHR id; message control id used for de-duplication"),
    ],
    "hospital": [
        ("Hospital EHR", "visit export", "program visits carry local codes outside the home-health set"),
        ("Integration", "code crosswalk", "local codes mapped to visit types by a person, never guessed"),
        ("Integration", "field mapping", "patient and clinician ids validated; times normalised to UTC"),
        ("Platform", "schedule update", "visit upserted by EHR id"),
        ("Billing", "cancellation feed", "each cancellation delivered exactly once; payloads not logged"),
    ],
}
PHASES = [
    ("Scope and discovery", "Integration engineer", "EHR version, API access, vendor contact and a sample of real messages in hand"),
    ("Build in the vendor sandbox", "Integration engineer", "subscription or feed receives changes; mapper passes the sample"),
    ("Failure testing", "Integration engineer", "stale secret, slow receiver and late retry cases all handled"),
    ("Data validation", "Integration engineer + Professional Services", "a week of real visits reconcile with the EHR schedule"),
    ("Go-live", "Professional Services + Engineering", "production credentials, alerts on feed lag, first 50 visits watched"),
    ("Production support", "Integration engineer", "two weeks of delivery-rate review, runbook handed to support"),
]
RISK_RULES = [
    (r"peak|monday|morning", "Peak load", "Queue changes and size workers for the Monday reschedule burst.", False),
    (r"exactly once|once", "Duplicate side effects", "Receiver must de-duplicate on the event id.", False),
    (r"within minutes|final status", "Status latency", "Alert when the oldest unprocessed change is more than 5 minutes old.", False),
    (r"no time zone|carry no", "Zone-less times", "Resolve times per agency and flag every assumed offset.", False),
    (r"documentation|partly wrong", "Thin vendor documentation", "Ask the vendor for sample messages; record each open question.", False),
    (r"custom visit codes|do not match", "Non-standard mapping",
     "Escalate: the integrations lead confirms the code crosswalk with the vendor.", True),
    (r"non-negotiable|patient data", "Patient data handling", "Do not log payloads; encrypt in transit and at rest; audit access.", False),
]


def _sentences(text: str) -> list[str]:
    return [s.strip() for s in re.split(r"(?<=[.!?])\s+", text) if s.strip()]


def build_plan(c: dict[str, Any]) -> dict[str, Any]:
    risks = []
    for pat, title, action, escalate in RISK_RULES:
        for s in _sentences(c["notes"]):
            if re.search(pat, s, re.I):
                risks.append({"title": title, "quote": s, "action": action, "escalate": escalate})
                break
    if c["volume"] >= 20000:
        risks.append({"title": "High volume", "quote": f"{c['volume']:,} visits a month",
                      "action": "Agree polling and rate limits with the vendor and a retry budget before go-live.", "escalate": False})
    return {
        "customer": c["name"], "flow": c["flow"], "volume": c["volume"],
        "workflow": [{"step": i + 1, "system": s, "call": call, "data": d} for i, (s, call, d) in enumerate(FLOWS[c["flow"]])],
        "phases": [{"phase": p, "owner": o, "exit": e} for p, o, e in PHASES],
        "risks": risks,
        "escalations": [r for r in risks if r["escalate"]],
    }


def kickoff_note(c: dict[str, Any], plan: dict[str, Any], visitor: str = "", use_llm: bool = False) -> dict[str, str]:
    top = [r["title"].lower() for r in plan["risks"][:2]]
    base = (f"Thanks for the kickoff. We will implement the {c['flow']} integration for {c['name']} in six phases, from "
            f"discovery to production support. The first things to settle are: {', '.join(top) or 'none yet'}. "
            f"We expect about {c['volume']:,} visits a month.")
    if not (use_llm and llm.enabled()):
        return {"text": base, "source": llm.source_label(None)}
    reply = llm.chat("Write a three-sentence kickoff follow-up email from an integration engineer. Use only the facts "
                     "given. Mention the integration type and the first risks.",
                     f"Customer: {c['name']}. Integration type: {c['flow']}. Monthly visits: {c['volume']:,}. First risks: "
                     f"{', '.join(top) or 'none'}.", visitor, 130)
    if reply:
        allowed = set(re.findall(r"\d[\d,]*", base))
        nums = set(re.findall(r"\d[\d,]*", reply.text))
        if nums <= allowed and c["flow"] in reply.text.lower():
            return {"text": reply.text, "source": llm.source_label(reply)}
    return {"text": base, "source": llm.source_label(reply, used_fallback=reply is not None)}
