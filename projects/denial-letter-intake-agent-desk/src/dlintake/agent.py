from __future__ import annotations

import re

from . import ingest
from . import systems as S


def mask(pid: str) -> str:
    return pid[:2] + "***" + pid[-1]


def redact(text: str) -> str:
    text = re.sub(r"\b\d{3}-\d{4}\b", "[phone]", text)
    text = re.sub(r"\b\d{3}-\d{3}-\d{4}\b", "[phone]", text)
    text = re.sub(r"\bP-\d{4}\b", lambda m: mask(m.group()), text)
    return re.sub(r"\b[A-Z]\. [A-Z][a-z]+\b", "[name]", text)


TOOLS = {
    "ehr.get_order": lambda p: S.EHR[p]["order"] | {"dx": S.EHR[p]["dx"]},
    "claims.get_coverage": lambda p: S.CLAIMS[p],
    "pharmacy.get_fill": lambda p: S.PHARMACY[p] | {"pharmacy_address": S.PHARMACY_ADDRESS.get(p)},
    "crm.get_contact": lambda p: {"address": S.CRM[p]["address"], "notes": len(S.CRM[p]["notes"])},
}

ACTIONS = {
    "fix_address": ("crm.add_note", "Add a note so the pharmacy ships to the CRM address and confirm the address with the patient", "care coordinator"),
    "renew_auth": ("claims.request_renewal", "Open a prior-authorization renewal and attach the last visit note, then resubmit the claim", "prior-auth pharmacist"),
    "add_dx": ("ehr.request_order_amendment", "Ask the prescriber to add the diagnosis code to the order, then resubmit the claim", "prescriber"),
    "verify_eligibility": ("claims.request_eligibility_check", "Request an eligibility re-check with the payer and contact the patient about coverage", "benefits specialist"),
    "sign_order": ("ehr.request_signature", "Route the unsigned order to the prescriber for signature", "prescriber"),
}


def diagnose(order: dict, cov: dict, fill: dict, contact: dict) -> tuple[str, str, str | None]:
    if fill["fill"] == "shipped":
        return "already resolved", "The fill shipped and the last claim was paid. The letter is out of date.", None
    if not order["signed"]:
        return "order unsigned", "The order is not signed, so the pharmacy has not started the fill.", "sign_order"
    if not cov["eligible"]:
        return "eligibility lapsed", "The payer reports the member as not eligible; the claim was denied.", "verify_eligibility"
    if cov["auth"]["status"] == "expired":
        return "authorization expired", f"The prior authorization ended {cov['auth']['ended']}; the pharmacy is holding the fill.", "renew_auth"
    if order["dx_on_order"] is None:
        return "diagnosis missing on order", "The order has no diagnosis code, so the claim was rejected even though authorization is active.", "add_dx"
    if fill["pharmacy_address"] and fill["pharmacy_address"] != contact["address"]:
        return "address mismatch", f"Delivery failed: pharmacy has '{fill['pharmacy_address']}', CRM has '{contact['address']}'.", "fix_address"
    return "unknown", "No rule explains the delay; escalate to a human.", None


def investigate(doc_id: str) -> dict:
    kind, text = ingest.DOCS[doc_id]
    ex = ingest.extract(text)
    base = {"doc": doc_id, "kind": kind, "shown": redact(text), "extracted": {k: v for k, v in ex.items() if k != "patient"}}
    if ex["patient"] not in S.EHR or ex["confidence"] != "high":
        return base | {"patient": None, "cause": "unreadable document", "agrees": None, "trace": [], "proposal": None,
                       "why": "The patient id or the reason could not be read with confidence. No system was queried; the page goes to a person."}
    pid = ex["patient"]
    trace, out = [], {}
    for name, fn in TOOLS.items():
        out[name] = fn(pid)
        trace.append({"tool": name, "args": {"patient": mask(pid)}, "result": redact(str(out[name]))})
    cause, why, action = diagnose(*out.values())
    proposal = None
    if action:
        tool, text_, role = ACTIONS[action]
        proposal = {"action": action, "tool": tool, "text": text_, "approver": role}
    return base | {"patient": mask(pid), "pid": pid, "cause": cause, "why": redact(why), "agrees": cause == ex["claimed_cause"], "trace": trace, "proposal": proposal}
