from __future__ import annotations

import re

from . import systems as S


def mask(pid: str) -> str:
    return pid[:2] + "***" + pid[-1]


def redact(text: str) -> str:
    for address in S.ADDRESSES:
        text = text.replace(address, "[address]")
    text = re.sub(r"\b\d{3}-\d{4}\b", "[phone]", text)
    text = re.sub(r"\bP-\d{4}\b", lambda m: mask(m.group()), text)
    return re.sub(r"\b[A-Z]\. [A-Z][a-z]+\b", "[name]", text)


def get_order(pid: str) -> dict:
    return S.EHR[pid]["order"] | {"dx": S.EHR[pid]["dx"]}


def get_coverage(pid: str) -> dict:
    return S.CLAIMS[pid]


def get_fill(pid: str) -> dict:
    return S.PHARMACY[pid] | {"pharmacy_address": S.PHARMACY_ADDRESS.get(pid)}


def get_contact(pid: str) -> dict:
    c = S.CRM[pid]
    return {"address": c["address"], "notes": len(c["notes"])}


TOOLS = {
    "ehr.get_order": get_order,
    "claims.get_coverage": get_coverage,
    "pharmacy.get_fill": get_fill,
    "crm.get_contact": get_contact,
}

ACTIONS = {
    "fix_address": (
        "crm.add_note",
        "Add a note so the pharmacy ships to the CRM address and confirm the address with the patient",
        "care coordinator",
    ),
    "renew_auth": (
        "claims.request_renewal",
        "Open a prior-authorization renewal and attach the last visit note",
        "prior-auth pharmacist",
    ),
    "add_dx": ("ehr.request_order_amendment", "Ask the prescriber to add the diagnosis code to the order", "prescriber"),
    "verify_eligibility": (
        "claims.request_eligibility_check",
        "Request an eligibility re-check with the payer and contact the patient about coverage",
        "benefits specialist",
    ),
    "sign_order": ("ehr.request_signature", "Route the unsigned order to the prescriber for signature", "prescriber"),
}


def diagnose(order: dict, cov: dict, fill: dict, contact: dict) -> tuple[str, str, str | None]:
    if fill["fill"] == "shipped":
        return "on track", "The fill shipped on time. No action needed.", None
    if not order["signed"]:
        return "order unsigned", "The order is not signed, so the pharmacy has not started the fill.", "sign_order"
    if not cov["eligible"]:
        return "eligibility lapsed", "The payer reports the member as not eligible; the claim was denied.", "verify_eligibility"
    if cov["auth"]["status"] == "expired":
        return (
            "authorization expired",
            f"The prior authorization ended {cov['auth']['ended']}; the pharmacy is holding the fill.",
            "renew_auth",
        )
    if order["dx_on_order"] is None:
        return (
            "diagnosis missing on order",
            "The order has no diagnosis code, so the claim was rejected even though authorization is active.",
            "add_dx",
        )
    if fill["pharmacy_address"] and fill["pharmacy_address"] != contact["address"]:
        return "address mismatch", "Delivery failed: the pharmacy and the CRM hold different delivery addresses.", "fix_address"
    return "unknown", "No rule explains the delay; escalate to a human.", None


def investigate(pid: str) -> dict:
    trace = []
    out = {}
    for name, fn in TOOLS.items():
        res = fn(pid)
        out[name] = res
        trace.append({"tool": name, "args": {"patient": mask(pid)}, "result": redact(str(res))})
    cause, why, action = diagnose(
        out["ehr.get_order"], out["claims.get_coverage"], out["pharmacy.get_fill"], out["crm.get_contact"]
    )
    proposal = None
    if action:
        tool, text, role = ACTIONS[action]
        proposal = {"action": action, "tool": tool, "text": text, "approver": role}
    return {
        "patient": mask(pid),
        "drug": out["ehr.get_order"]["drug"],
        "cause": cause,
        "why": redact(why),
        "trace": trace,
        "proposal": proposal,
    }
