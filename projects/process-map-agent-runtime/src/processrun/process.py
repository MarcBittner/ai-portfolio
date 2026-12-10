"""One observed business process as a step graph, and what each step does. All data is synthetic."""

from __future__ import annotations

import asyncio
import json
import os
import re
from dataclasses import dataclass

from . import llm
from .store import Store

CASES = {
    "clean": {
        "title": "Invoice that matches its purchase order",
        "from": "billing@northwind-paper.example",
        "email": "Hi, please find invoice INV-20418 for the November paper order, PO-7731. "
                 "Total due: 4,280.00 USD within 30 days. Thanks, Northwind Paper",
    },
    "overbilled": {
        "title": "Invoice that asks for more than was ordered",
        "from": "accounts@cobalt-logistics.example",
        "email": "Attached is INV-5567 against PO-8120. The amount payable is 12,950.00 USD, "
                 "which includes the expedited freight we discussed.",
    },
    "wordy": {
        "title": "Invoice buried in a chatty email",
        "from": "sam@fernhill-catering.example",
        "email": "Hello! Hope the offsite went well, 40 people was a record for us. For our records this is "
                 "invoice INV-0093, it goes with PO-6402, and what is left to pay comes to 1,615.50 USD. Cheers, Sam",
    },
}

VENDORS = {
    "northwind-paper.example": {"vendor": "Northwind Paper", "terms_days": 30},
    "cobalt-logistics.example": {"vendor": "Cobalt Logistics", "terms_days": 15},
    "fernhill-catering.example": {"vendor": "Fernhill Catering", "terms_days": 14},
}

PURCHASE_ORDERS = {
    "PO-7731": {"approved_usd": 4280.00},
    "PO-8120": {"approved_usd": 11200.00},
    "PO-6402": {"approved_usd": 1615.50},
}


@dataclass(frozen=True)
class Step:
    id: str
    label: str
    kind: str  # read | model | rule | write
    needs: tuple[str, ...]
    seconds: float
    observed: str


STEPS = (
    Step("read_email", "Open the invoice email", "read", (), 0.3, "seen 412 times, 20 s by hand"),
    Step("extract_invoice", "Pull out invoice number and amount", "model", ("read_email",), 1.2,
         "seen 412 times, 90 s by hand"),
    Step("find_vendor", "Look up the supplier", "read", ("read_email",), 0.4, "seen 398 times, 35 s by hand"),
    Step("find_order", "Look up the purchase order", "read", ("read_email",), 0.8, "seen 405 times, 60 s by hand"),
    Step("match", "Check the amount against the order", "rule", ("extract_invoice", "find_vendor", "find_order"), 0.3,
         "seen 405 times, 45 s by hand"),
    Step("post_payment", "Schedule the payment", "write", ("match",), 0.7, "seen 371 times, 50 s by hand"),
    Step("reply_supplier", "Reply to the supplier", "write", ("match",), 0.5, "seen 409 times, 75 s by hand"),
    Step("run_note", "Write the audit note", "model", ("post_payment", "reply_supplier"), 0.4,
         "seen 188 times, 40 s by hand"),
)
STEP_IDS = tuple(s.id for s in STEPS)


@dataclass
class Env:
    store: Store
    run_id: str
    case_id: str


def _amount(text: str) -> float:
    return float(text.replace(",", ""))


def rules_extract(email: str) -> dict:
    number = re.search(r"INV-\d+", email)
    amount = re.search(r"([\d,]+\.\d{2})\s*USD", email)
    return {"invoice": number.group(0) if number else None, "amount_usd": _amount(amount.group(1)) if amount else None}


def check_extraction(reply: str, email: str) -> dict:
    """Accept model output only when both values are literally in the email."""
    found = re.search(r"\{.*?\}", reply, re.S)
    if not found:
        raise ValueError("no JSON in the reply")
    data = json.loads(found.group(0))
    invoice, amount = str(data.get("invoice")), _amount(str(data.get("amount_usd")))
    if not re.fullmatch(r"INV-\d+", invoice) or invoice not in email:
        raise ValueError("invoice number is not in the email")
    in_email = {_amount(a) for a in re.findall(r"[\d,]+\.\d{2}", email)}
    if amount not in in_email:
        raise ValueError("amount is not in the email")
    return {"invoice": invoice, "amount_usd": amount}


async def read_email(env: Env, _: dict) -> dict:
    case = CASES[env.case_id]
    return {"from": case["from"], "body": case["email"]}


async def extract_invoice(env: Env, ctx: dict) -> dict:
    body = ctx["read_email"]["body"]
    try:
        answer = await asyncio.to_thread(
            llm.chat, 'Reply with only JSON: {"invoice": "INV-...", "amount_usd": 0.00}', body, env.run_id[:8], 40,
            float(os.environ.get("MODEL_TIMEOUT", "8")))
        return {**check_extraction(answer.text, body), "source": f"model ({answer.label})"}
    except llm.LLMUnavailable as exc:
        reason = str(exc)
    except (ValueError, TypeError) as exc:
        reason = f"model answer refused: {exc}"
    env.store.log(env.run_id, "using rule extraction", "warn", step="extract_invoice", reason=reason)
    return {**rules_extract(body), "source": "rules (fallback)", "fallback_reason": reason}


async def find_vendor(env: Env, ctx: dict) -> dict:
    return VENDORS.get(ctx["read_email"]["from"].split("@")[1], {"vendor": None})


async def find_order(env: Env, ctx: dict) -> dict:
    po = re.search(r"PO-\d+", ctx["read_email"]["body"])
    number = po.group(0) if po else None
    return {"po": number, **PURCHASE_ORDERS.get(number, {"approved_usd": None})}


async def match(env: Env, ctx: dict) -> dict:
    amount, approved = ctx["extract_invoice"]["amount_usd"], ctx["find_order"]["approved_usd"]
    base = {"vendor": ctx["find_vendor"]["vendor"], "invoice": ctx["extract_invoice"]["invoice"],
            "po": ctx["find_order"]["po"], "amount_usd": amount, "approved_usd": approved}
    if not base["vendor"] or approved is None or amount is None:
        return {**base, "decision": "hold", "why": "supplier, order or amount not found"}
    if amount > approved:
        return {**base, "decision": "hold", "why": f"asks {amount:,.2f}, order approved {approved:,.2f}"}
    return {**base, "decision": "pay", "why": "amount is within the approved order"}


async def post_payment(env: Env, ctx: dict) -> dict:
    m = ctx["match"]
    if m["decision"] != "pay":
        return {"posted": False, "why": "held for a person"}
    key = f"{env.run_id}:post_payment"
    new = env.store.write_once(key, env.run_id, "payment", {"invoice": m["invoice"], "amount_usd": m["amount_usd"]})
    return {"posted": True, "key": key, "new": new}


async def reply_supplier(env: Env, ctx: dict) -> dict:
    m = ctx["match"]
    text = (f"{m['invoice']} is scheduled for payment." if m["decision"] == "pay"
            else f"{m['invoice']} is on hold: it {m['why']}. Someone will contact you.")
    key = f"{env.run_id}:reply_supplier"
    new = env.store.write_once(key, env.run_id, "email", {"text": text})
    return {"sent": text, "key": key, "new": new}


async def run_note(env: Env, ctx: dict) -> dict:
    paid = ctx["post_payment"]["posted"]
    return {"note": ("Payment scheduled and supplier told." if paid else
                     "No payment. Supplier told it is on hold; a person needs to review.")}


HANDLERS = {f.__name__: f for f in (read_email, extract_invoice, find_vendor, find_order, match, post_payment,
                                    reply_supplier, run_note)}
