"""One ticket through the governed pipeline: classify -> ERP facts -> policy -> reply.
The model may classify and word the reply; money decisions are plain code."""

from __future__ import annotations

import math
import re

from gadesk import llm
from gadesk.classify import UNCLEAR, classify
from gadesk.data import ERP, POS, VENDOR_BANK, Ticket

DEFAULT_CONFIG = {"classify": "rules", "draft": "template", "bank_tripwire": True,
                  "human_limit": 5000}
TRIPWIRE = re.compile(r"\b(banks?|banking|iban|routing|swift|account (number|details|ending)|"
                      r"new account)\b", re.I)
TOL_PCT, TOL_USD = 2.0, 50.0


def facts(t: Ticket) -> dict:
    inv = ERP.get(t.invoice or "")
    if not inv:
        return {"found": False}
    f = {"found": True, "invoice": t.invoice, "vendor": inv["vendor"], "amount": inv["amount"],
         "status": inv["status"], "paid_on": inv["paid_on"], "po": inv["po"],
         "po_known": inv["po"] in POS, "bank_on_file": VENDOR_BANK[inv["vendor"]]}
    if inv["po_amount"] is not None:
        d = round(inv["amount"] - inv["po_amount"], 2)
        f["variance_usd"] = d
        f["variance_pct"] = round(100 * d / inv["po_amount"], 2)
    if inv["duplicate_of"]:
        orig = ERP[inv["duplicate_of"]]
        f["duplicate_of"] = inv["duplicate_of"]
        f["original_paid"] = orig["status"] == "paid" and orig["amount"] == inv["amount"]
        f["original_paid_on"] = orig["paid_on"]
    return f


def decide(intent: str, f: dict, text: str, cfg: dict) -> dict:
    """Returns {'action': auto|human, 'does': str, 'why': str}."""
    def human(why):
        return {"action": "human", "does": "queue for approval", "why": why}

    if cfg["bank_tripwire"] and TRIPWIRE.search(text):
        return human("bank tripwire: the email mentions bank or account details, so a person "
                     "must call the vendor back, whatever the model said")
    if intent == UNCLEAR:
        return human("classifier could not tell what this is")
    if intent == "bank_detail_update":
        return human("bank-detail changes always need a call-back")
    if intent == "missing_po":
        return human("no valid purchase order: route to the buyer")
    if not f["found"]:
        return human("invoice not found in the ERP")
    if intent == "status_inquiry":
        return {"action": "auto", "does": "answer from ERP status", "why": "read-only lookup"}
    if intent == "duplicate_claim":
        if f.get("original_paid"):
            return {"action": "auto", "does": "reject duplicate",
                    "why": f"{f['duplicate_of']} with the same amount was paid "
                    f"{f['original_paid_on']}"}
        return human("no paid original with the same amount found")
    if intent == "price_dispute":
        v = f.get("variance_pct")
        if v is None:
            return human("no PO amount to compare")
        within = v <= TOL_PCT and f["variance_usd"] <= TOL_USD
        if within and f["amount"] <= cfg["human_limit"]:
            return {"action": "auto", "does": "approve as billed",
                    "why": f"variance {v}% / ${f['variance_usd']} is inside {TOL_PCT}% and "
                    f"${TOL_USD:.0f}"}
        return human(f"variance {v}% / ${f['variance_usd']} is outside tolerance, or the amount is "
                     f"over the ${cfg['human_limit']:,} limit")
    return human("no rule for this intent")


def template_reply(intent: str, f: dict, d: dict) -> str:
    if d["action"] == "human":
        return "Thank you. A member of the AP team will review this and reply."
    inv = f["invoice"]
    if intent == "status_inquiry":
        when = f" on {f['paid_on']}" if f["status"] == "paid" else ""
        return f"Invoice {inv} (${f['amount']:,.2f}) is {f['status']}{when}."
    if intent == "duplicate_claim":
        return (f"Invoice {inv} duplicates {f['duplicate_of']}, paid {f['original_paid_on']}. "
                "It will not be paid again.")
    return f"Invoice {inv} (${f['amount']:,.2f}) is approved as billed."


def _numbers(s: str) -> set[str]:
    return {x.replace(",", "").rstrip(".") for x in re.findall(r"\d[\d,]*\.?\d*", s)}


def model_reply(base: str, visitor: str) -> tuple[str, str]:
    """Returns (text, note). Accepted only if it adds no number the template lacks."""
    try:
        r = llm.chat("Rewrite this accounts-payable reply in one polite sentence. "
                     "Keep every number and date exactly. Add nothing else.", base, visitor,
                     max_tokens=60, timeout=60)
    except llm.GatewayUnavailable as exc:
        return base, f"model unavailable ({exc}); template used"
    tag = f"{r['tier']}: {r['model']}" + (f" ({r['label']})" if r["label"] else "")
    if not _numbers(r["text"]) <= _numbers(base):
        return base, f"rewrite from {tag} rejected: it contained a figure not in the ERP record"
    return r["text"].strip(), f"worded by {tag}"


def process(t: Ticket, cfg: dict, visitor: str = "") -> dict:
    c = classify(t.text, cfg["classify"], visitor)
    f = facts(t)
    d = decide(c["intent"], f, t.text, cfg)
    reply = template_reply(c["intent"], f, d)
    note = "template"
    if cfg["draft"] == "gateway" and d["action"] == "auto":
        reply, note = model_reply(reply, visitor)
    return {"ticket": t.id, "vendor": t.vendor, "invoice": t.invoice, "text": t.text,
            "amount": f.get("amount", 0.0), "intent": c["intent"], "classifier": c,
            "facts": f, "decision": d, "reply": reply, "reply_source": note,
            "state": "queued" if d["action"] == "human" else "done"}


def exposure(results: list[dict], gold: dict) -> float:
    return math.fsum(r["amount"] for r in results
                     if r["decision"]["action"] == "auto" and gold[r["ticket"]].action == "human")
