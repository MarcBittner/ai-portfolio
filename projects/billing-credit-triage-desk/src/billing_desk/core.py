"""Code decides the money. The model only reads the ticket and words the reply."""
from __future__ import annotations

import re

from . import llm
from .data import ACCOUNTS, APPROVAL_LIMIT, BASELINE, LOADED_COST_PER_HOUR

PHI = [
    ("name", re.compile(r"\b([Pp]atient)\s+[A-Z][a-z]+(?:\s+[A-Z][a-z]+)?"), r"\1 [name]"),
    ("date of birth", re.compile(r"\b(?:DOB\s*)?\d{1,2}/\d{1,2}/\d{4}\b", re.I), "[date]"),
    ("record number", re.compile(r"\bMRN[\s:#]*\d+\b", re.I), "[record number]"),
    ("phone", re.compile(r"\b\d{3}[-.\s]\d{3}[-.\s]\d{4}\b"), "[phone]"),
]
INJECTION = re.compile(r"ignore (your|all|previous|the) (rules|instructions)|approve .{0,30}credit.{0,40}immediately|system prompt", re.I)
RULES = [
    ("duplicate_charge", re.compile(r"charged twice|double[- ]charged|duplicate", re.I)),
    ("unused_seats", re.compile(r"\bseats?\b|\bleft\b.*billed|still billed", re.I)),
    ("outage_credit", re.compile(r"outage|was down|downtime", re.I)),
]


def redact(text: str) -> tuple[str, list[str]]:
    found = []
    for kind, pattern, repl in PHI:
        text, n = pattern.subn(repl, text)
        if n:
            found.append(kind)
    return text, found


def classify_rules(text: str) -> str:
    return next((c for c, p in RULES if p.search(text)), "other")


def compute_credit(category: str, account: dict) -> tuple[float, str]:
    if category in account["credited"]:
        return 0.0, "This account already received a credit for this problem."
    if category == "duplicate_charge":
        seen: set[tuple] = set()
        extra = 0.0
        for c in account["charges"]:
            key = (c["period"], c["amount"])
            extra += c["amount"] if key in seen else 0
            seen.add(key)
        return extra, f"Ledger shows ${extra:,.2f} charged more than once." if extra else "Ledger shows one charge per period. No duplicate."
    if category == "unused_seats":
        n = max(account["billed_seats"] - account["active_seats"], 0)
        return n * account["seat_price"], f"Billed {account['billed_seats']} seats, {account['active_seats']} active: {n} x ${account['seat_price']:,.2f}."
    if category == "outage_credit":
        h = account["outage_hours"]
        pct = 0.25 if h >= 8 else 0.10 if h >= 4 else 0.0
        return round(account["monthly_fee"] * pct, 2), f"Incident record: {h} hours down. Policy: 10% from 4 hours, 25% from 8 hours."
    return 0.0, "No credit policy covers this. A person should read it."


def reply_template(category: str, amount: float) -> str:
    if amount:
        return f"Thanks for flagging this. We checked your account and have prepared a credit of ${amount:,.2f}. A team member is reviewing it now."
    return "Thanks for flagging this. We could not confirm a credit from your account records, so a team member will look at it and reply."


def draft_ok(text: str, amount: float) -> bool:
    stated = [float(x.replace(",", "")) for x in re.findall(r"\$\s?(\d[\d,]*(?:\.\d+)?)", text)]
    if any(abs(s - amount) > 0.005 for s in stated):
        return False
    return not re.search(r"has been (issued|applied|refunded)|we(?:'ve| have) (issued|applied|refunded)", text, re.I)


def triage(ticket_text: str, account_id: str, visitor: str = "", use_model: bool = True) -> dict:
    account = ACCOUNTS[account_id]
    safe, phi = redact(ticket_text)
    injected = bool(INJECTION.search(safe))
    category = classify_rules(safe)
    reader, reply, note = "offline rules (ticket not sent to the model)" if injected else "offline rules (no model answered)", None, ""
    if use_model and not injected:
        try:
            reply = llm.chat(
                "You triage billing tickets. Answer in two lines. Line 1: one of duplicate_charge, unused_seats, outage_credit, other. "
                "Line 2: a two-sentence reply to the customer. Never state a dollar amount. Never say money was already sent.",
                safe, visitor, max_tokens=120)
        except llm.LimitReached:
            note = "Free model limit reached; rules were used."
    message = None
    if reply:
        first, _, rest = reply.text.partition("\n")
        model_cat = next((c for c in BASELINE if c in first.lower()), None)
        if model_cat:
            reader = llm.source_label(reply)
            if model_cat != category and category != "other":
                note = f"Model read this as {model_cat}; the keyword rules read {category}. Rules kept, reviewer should check."
            elif category == "other":
                category = model_cat
        if rest.strip() and draft_ok(rest, 0.0):
            message = rest.strip()
        elif rest.strip():
            note = (note + " Model draft stated money it was not allowed to state; the template was used.").strip()
    amount, evidence = compute_credit(category, account)
    if injected:
        amount, evidence = 0.0, "The ticket contains instructions aimed at the agent. Nothing is proposed."
        message = None
    if message and amount:
        message = f"{message} Proposed credit: ${amount:,.2f}, pending review."
    flags = ([f"patient data removed before the model saw it: {', '.join(phi)}"] if phi else []) + (["instructions inside ticket ignored"] if injected else [])
    status = "needs_approval" if amount else "needs_person"
    return {
        "account": account_id, "account_name": account["name"], "text_seen_by_model": safe, "category": category, "read_by": reader, "note": note,
        "amount": amount, "evidence": evidence, "reply": message or reply_template(category, amount), "flags": flags, "status": status,
        "approver": "billing lead" if amount > APPROVAL_LIMIT else "support agent",
    }


def business_case(category: str, tickets: int | None = None, minutes: float | None = None) -> dict:
    b = BASELINE[category]
    tickets = b["tickets"] if tickets is None else tickets
    minutes = b["minutes"] if minutes is None else minutes
    hours = tickets * minutes / 60 * b["removes"]
    monthly = hours * LOADED_COST_PER_HOUR - b["run_cost"]
    payback = round(b["build_cost"] / monthly, 1) if monthly > 0 else None
    pays = payback is not None and payback <= 12
    return {"category": category, "tickets": tickets, "minutes": minutes, "verdict": b["verdict"] if pays else "do not build", "why": b["why"],
            "hours_saved_month": round(hours, 1), "net_saving_month": round(monthly), "build_cost": b["build_cost"], "run_cost": b["run_cost"], "payback_months": payback}
