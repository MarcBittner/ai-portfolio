"""Moving a manual Support / Risk Operations process to an automated workflow, with people kept at the points that need one."""
from __future__ import annotations

from . import llm

RATE = 38.0  # loaded cost per handling hour, dollars

PROCESSES = [
    {"id": "bureau_dispute", "name": "Credit bureau disputes", "owner": "Risk Operations", "volume": 1800, "minutes": 22, "error": 0.06,
     "decision": "automate", "build": "browser agent", "share": 0.70, "people": ["Closing a case", "Any change to what is reported to a bureau"],
     "note": "Reads the dispute, pulls the tradeline, compares, prepares the response. A person approves before anything is sent or closed."},
    {"id": "card_dispute", "name": "Card disputes", "owner": "Risk Operations", "volume": 1400, "minutes": 31, "error": 0.09,
     "decision": "automate", "build": "Claude agent", "share": 0.55, "people": ["Provisional credit (money movement)", "Closing a case"],
     "note": "Collects the evidence, checks the reason code, drafts the case. Money movement and closure stay with a person."},
    {"id": "bankruptcy", "name": "Bankruptcy matching", "owner": "Risk Operations", "volume": 300, "minutes": 40, "error": 0.12,
     "decision": "send to engineering", "build": "product change", "share": 0.80, "people": ["Account freeze", "Legal hold"],
     "note": "The filing feed should match to accounts in the product, not through an agent that reads documents."},
    {"id": "address", "name": "Address change by email", "owner": "Support", "volume": 1100, "minutes": 7, "error": 0.03,
     "decision": "fix", "build": "product change", "share": 0.90, "people": [],
     "note": "Already contained by the agent on chat. Fix the email path, do not build a new workflow."},
    {"id": "status_calls", "name": "Dispute status calls to a person", "owner": "Support", "volume": 900, "minutes": 8, "error": 0.02,
     "decision": "delete", "build": "none", "share": 1.0, "people": [],
     "note": "Members call because no status is shown. Show the status and the calls stop."},
]


def framework() -> list[dict]:
    out = []
    for p in PROCESSES:
        hours = p["volume"] * p["minutes"] / 60
        value = round(hours * RATE * p["share"] * 12) if p["decision"] != "send to engineering" else round(hours * RATE * p["share"] * 12 * 0.8)
        out.append({**p, "hours_per_month": round(hours), "annual_value": value})
    out.sort(key=lambda p: -p["annual_value"])
    return out


# ---- the runnable workflow: dispute intake -> evidence -> proposal -> person decides ----
CASES = [
    ("BD-101", "bureau_dispute", "Not my account. Opened without my knowledge in March.", {"tradeline": "OPEN 2026-03", "balance": 940, "identity_match": False}),
    ("BD-102", "bureau_dispute", "Balance is wrong, I paid this off in October.", {"tradeline": "OPEN 2025-06", "balance": 310, "paid_off": "2026-10-14", "identity_match": True}),
    ("BD-103", "bureau_dispute", "Late payment was a bank error, I have the letter.", {"tradeline": "OPEN 2024-11", "balance": 1200, "identity_match": True, "late_flag": "2026-08"}),
    ("BD-104", "bureau_dispute", "This is bankruptcy discharged debt.", {"tradeline": "OPEN 2022-02", "balance": 4100, "identity_match": True, "bankruptcy_filing": "2025-12-03"}),
    ("CD-201", "card_dispute", "I did not make this $412 charge at an electronics shop.", {"amount": 412, "merchant": "ELECTRO WORLD", "card_present": False, "prior_same_merchant": 0}),
    ("CD-202", "card_dispute", "Charged twice for the same $58 order.", {"amount": 58, "merchant": "GREEN GROCER", "duplicate_of": "CD-202a", "card_present": False, "prior_same_merchant": 6}),
    ("CD-203", "card_dispute", "I never got my package, it is $1,950.", {"amount": 1950, "merchant": "BIKE DEPOT", "card_present": False, "prior_same_merchant": 0}),
    ("CD-204", "card_dispute", "I do not remember this $9 charge.", {"amount": 9, "merchant": "MUSIC STREAM", "card_present": False, "prior_same_merchant": 11}),
]
CASE_BY_ID = {c[0]: c for c in CASES}


def _classify(kind: str, text: str, ev: dict) -> tuple[str, list[str]]:
    t = text.lower()
    if kind == "bureau_dispute":
        if ev.get("bankruptcy_filing"):
            return "bankruptcy_discharge", ["bankruptcy filing on record, route to the bankruptcy process"]
        if not ev.get("identity_match", True):
            return "not_mine", ["identity does not match the tradeline"]
        if ev.get("paid_off"):
            return "balance_wrong", [f"payment recorded on {ev['paid_off']}"]
        if ev.get("late_flag"):
            return "late_payment", ["late flag " + ev["late_flag"] + ", member claims a bank error"]
        return "other", []
    if ev.get("duplicate_of"):
        return "duplicate", ["same merchant and amount appears twice"]
    if "never got" in t or "package" in t:
        return "not_received", ["merchant delivery evidence is needed"]
    if ev.get("prior_same_merchant", 0) >= 5:
        return "recognisable", [f"{ev['prior_same_merchant']} earlier charges at the same merchant"]
    return "unauthorised", ["card not present, no earlier charge at this merchant"]


PROPOSAL = {
    "not_mine": ("Mark as identity-theft suspected and request an affidavit", True),
    "balance_wrong": ("Update the balance with the payment record", True),
    "late_payment": ("Hold for a person: needs the bank letter", True),
    "bankruptcy_discharge": ("Route to the bankruptcy process", True),
    "other": ("Hold for a person", True),
    "duplicate": ("Propose reversing the duplicate charge", True),
    "not_received": ("Request delivery proof from the merchant", True),
    "recognisable": ("Ask the member to confirm the charge before filing", True),
    "unauthorised": ("Propose a provisional credit and a fraud review", True),
}
AUDIT: list[dict] = []


def run_case(cid: str, use_llm: bool = False, visitor: str = "") -> dict:
    cid_, kind, text, ev = CASE_BY_ID[cid]
    category, evidence = _classify(kind, text, ev)
    action, needs_person = PROPOSAL[category]
    stops = [s for s in next(p for p in PROCESSES if p["id"] == kind)["people"]]
    steps = [{"step": "Intake", "who": "agent", "result": text}, {"step": "Evidence", "who": "agent", "result": "; ".join(f"{k}: {v}" for k, v in ev.items())},
             {"step": "Classify", "who": "agent", "result": f"{category}: " + "; ".join(evidence)},
             {"step": "Proposal", "who": "agent", "result": action},
             {"step": "Decision", "who": "person", "result": "waiting for approval: " + ", ".join(stops)}]
    packet_rule = f"{cid_}: {category.replace('_', ' ')}. Evidence: {'; '.join(evidence) or 'none'}. Proposed: {action}. A person decides before {stops[0].lower()}."
    packet, label = packet_rule, "offline rules (no model answered)"
    if use_llm:
        try:
            r = llm.chat("Write a two-sentence case summary for a Risk Operations reviewer. Use only the facts given. Do not decide the case.", packet_rule, visitor, 160)
        except llm.LimitReached:
            r = None
            label = "offline rules (model quota reached)"
        if r and _packet_ok(r.text, cid_, category, action):
            packet, label = r.text, llm.source_label(r)
        elif r:
            label = llm.source_label(r, used_fallback=True)
    AUDIT.append({"case": cid_, "proposal": action, "state": "awaiting person", "control": "no closure or money movement without approval"})
    return {"case": cid_, "kind": kind, "category": category, "steps": steps, "proposal": action, "needs_person": needs_person, "packet": packet, "packet_source": label,
            "audit": AUDIT[-12:]}


def _packet_ok(text: str, cid: str, category: str, action: str) -> bool:
    low = text.lower()
    if cid.lower() not in low and category.replace("_", " ") not in low:
        return False
    return not any(w in low for w in ("approved", "i have closed", "has been closed", "refunded", "credited"))


def decide(cid: str, approve: bool) -> dict:
    run = [a for a in AUDIT if a["case"] == cid and a["state"] == "awaiting person"]
    if not run:
        return {"ok": False, "error": "run the case first; nothing is waiting for a decision"}
    run[-1]["state"] = "approved by person" if approve else "returned for rework"
    return {"ok": True, "audit": AUDIT[-12:]}


def before_after() -> dict:
    out = []
    for p in PROCESSES[:2]:
        auto_share = p["share"]
        before = {"minutes": p["minutes"], "error": p["error"]}
        after_minutes = round(p["minutes"] * (1 - auto_share * 0.75), 1)
        after_error = round(p["error"] * 0.4, 3)
        saved = round(p["volume"] * (p["minutes"] - after_minutes) / 60 * RATE * 12)
        out.append({"process": p["name"], "volume": p["volume"], "before": before, "after": {"minutes": after_minutes, "error": after_error},
                    "annual_saved": saved, "basis": "Modelled from the process table; replace with measured launch figures after go-live."})
    return {"rows": out, "controls": ["Every proposed closure and every money movement is held for a person.",
                                      "Each case keeps its evidence, proposal and decision in the audit list.",
                                      "Compliance signs off on the controls before a workflow goes live."]}


def reset() -> None:
    AUDIT.clear()
