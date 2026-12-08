"""Synthetic customer engagements: request, environment, process log, support notes and
recorded webhook deliveries. All names and values are fictional and generated with fixed
seeds so every run (and the eval) is reproducible.
"""

import hashlib
import hmac
import json
import random
from functools import lru_cache

GO_LIVE_WEEK = 5
WEEKS = 8


def canonical(body: dict) -> bytes:
    return json.dumps(body, sort_keys=True, separators=(",", ":")).encode()


def sign(secret: str, body: dict) -> str:
    return hmac.new(secret.encode(), canonical(body), hashlib.sha256).hexdigest()


# Each customer: request, environment, target schema, human process steps, notes.
# `steps[*].outcomes` is the distribution of what the person ends up doing; a step whose
# outcome is nearly always the same is a candidate for automation, a judgement step is not.
CUSTOMERS: dict[str, dict] = {
    "northbound": {
        "name": "Northbound Freight",
        "sector": "regional freight carrier",
        "request": (
            "Dispatchers spend hours every day re-typing delivery confirmations from "
            "the carrier portal into our billing system. Find what is worth "
            "automating and build it."),
        "environment": {
            "source": "carrier portal", "target": "billing system",
            "webhooks": ["shipment.delivered", "shipment.exception"],
            "sig_header": "X-Carrier-Signature", "sig_prefix": "",
            "event": "shipment.delivered"},
        "secret": "whsec_demo_northbound",
        "target_schema": {"shipment_ref": "str", "amount_cents": "int", "currency": "str",
                          "delivered_on": "date", "account": "str"},
        "live_step": "Key delivery confirmation into billing",
        "p_integration_fail": 0.04,
        "steps": [
            {"step": "Key delivery confirmation into billing", "source": "carrier portal",
             "event": "shipment.delivered", "cases_per_week": 140, "mean_min": 4.0,
             "outcomes": {"keyed": 0.97, "corrected": 0.03}, "owner": "dispatch"},
            {"step": "Chase missing proof of delivery", "source": "email",
             "event": None, "cases_per_week": 55, "mean_min": 11.0,
             "outcomes": {"called_driver": 0.35, "called_consignee": 0.3, "wrote_off": 0.2,
                          "reshipped": 0.15}, "owner": "dispatch"},
            {"step": "Approve credit notes", "source": "email",
             "event": None, "cases_per_week": 30, "mean_min": 9.0,
             "outcomes": {"approved": 0.5, "rejected": 0.3, "escalated": 0.2},
             "owner": "finance"},
            {"step": "Assemble weekly lane report", "source": "spreadsheet",
             "event": None, "cases_per_week": 4, "mean_min": 55.0,
             "outcomes": {"sent": 0.9, "redone": 0.1}, "owner": "ops"},
        ],
        "notes": [
            {"id": "N-101", "kind": "call",
             "text": "Billing system API allows 60 requests per minute and returns 429 "
                     "when the rate limit is exceeded; month-end batches hit it."},
            {"id": "N-102", "kind": "ticket",
             "text": "Carrier portal retries a webhook up to five times so the same "
                     "delivery can arrive twice; billing double-charged one account."},
            {"id": "N-103", "kind": "call",
             "text": "Consignee names and street addresses appear in the delivery payload; "
                     "legal wants personal data kept out of logs."},
            {"id": "N-104", "kind": "ticket",
             "text": "Dispatch lead likes the new carrier portal colours and asked for "
                     "a dark mode."},
            {"id": "N-105", "kind": "call",
             "text": "Finance must approve every credit note over 500 dollars before "
                     "it is posted; nothing automatic there."},
        ],
        "labels": {"N-101": ["rate_limit"], "N-102": ["duplicates"], "N-103": ["pii"],
                   "N-104": [], "N-105": ["approval"]},
    },
    "larkspur": {
        "name": "Larkspur Books",
        "sector": "bookkeeping firm for small shops",
        "request": (
            "Our bookkeepers copy every settled card payment from the payments "
            "dashboard into each client's ledger. We want that to stop."),
        "environment": {
            "source": "payments processor", "target": "ledger",
            "webhooks": ["payment.settled", "payment.refunded"],
            "sig_header": "Processor-Signature", "sig_prefix": "sha256=",
            "event": "payment.settled"},
        "secret": "whsec_demo_larkspur",
        "target_schema": {"payment_id": "str", "amount_cents": "int", "currency": "str",
                          "settled_on": "date", "customer_ref": "str"},
        "live_step": "Copy settled payment into ledger",
        "p_integration_fail": 0.03,
        "steps": [
            {"step": "Copy settled payment into ledger", "source": "payments processor",
             "event": "payment.settled", "cases_per_week": 210, "mean_min": 2.5,
             "outcomes": {"posted": 0.96, "corrected": 0.04}, "owner": "bookkeeping"},
            {"step": "Categorise unusual expenses", "source": "email",
             "event": None, "cases_per_week": 90, "mean_min": 6.0,
             "outcomes": {"travel": 0.2, "software": 0.2, "meals": 0.2, "equipment": 0.2,
                          "other": 0.2}, "owner": "bookkeeping"},
            {"step": "Reconcile bank statement", "source": "bank pdf",
             "event": None, "cases_per_week": 12, "mean_min": 40.0,
             "outcomes": {"matched": 0.6, "queried": 0.4}, "owner": "senior"},
        ],
        "notes": [
            {"id": "N-201", "kind": "ticket",
             "text": "Ledger API throttles to 30 calls per minute; the previous script "
                     "was blocked by the quota during tax week."},
            {"id": "N-202", "kind": "call",
             "text": "Clients are in different time zones and the ledger is locked "
                     "during a nightly maintenance window from 01:00 to 02:00 UTC."},
            {"id": "N-203", "kind": "call",
             "text": "A bookkeeper must sign off every manual journal entry; the owner "
                     "asked that refunds never post without that approval."},
            {"id": "N-204", "kind": "ticket",
             "text": "Processor sends duplicate events after an outage; the ledger "
                     "needs an idempotent write keyed on the payment id."},
        ],
        "labels": {"N-201": ["rate_limit"], "N-202": ["maintenance"],
                   "N-203": ["approval"], "N-204": ["duplicates"]},
    },
    "ridgeback": {
        "name": "Ridgeback Support",
        "sector": "software support desk",
        "request": (
            "When a ticket is escalated our agents page the on-call engineer by "
            "hand. An automation was built last quarter but pages still get "
            "missed. Fix it and show us it paid off."),
        "environment": {
            "source": "helpdesk", "target": "paging system",
            "webhooks": ["ticket.escalated", "ticket.closed"],
            "sig_header": "X-Hook-Signature", "sig_prefix": "",
            "event": "ticket.escalated"},
        "secret": "whsec_demo_ridgeback",
        "target_schema": {"ticket_id": "str", "severity": "str", "summary": "str",
                          "account_ref": "str", "escalated_on": "date"},
        "live_step": "Page on-call for escalated ticket",
        "p_integration_fail": 0.55,
        "drift": True,
        "steps": [
            {"step": "Page on-call for escalated ticket", "source": "helpdesk",
             "event": "ticket.escalated", "cases_per_week": 70, "mean_min": 5.0,
             "outcomes": {"paged": 0.95, "paged_twice": 0.05}, "owner": "support"},
            {"step": "Write customer incident summary", "source": "chat",
             "event": None, "cases_per_week": 25, "mean_min": 22.0,
             "outcomes": {"sent": 0.5, "held": 0.2, "rewritten": 0.3}, "owner": "support"},
            {"step": "Triage new tickets", "source": "helpdesk",
             "event": None, "cases_per_week": 180, "mean_min": 3.0,
             "outcomes": {"p1": 0.1, "p2": 0.25, "p3": 0.4, "p4": 0.25}, "owner": "support"},
        ],
        "notes": [
            {"id": "N-301", "kind": "call",
             "text": "After the helpdesk update the escalation webhook payload changed "
                     "shape; the account reference is now nested under an account object."},
            {"id": "N-302", "kind": "ticket",
             "text": "Paging system rate limit is 20 pages per minute per team; a "
                     "burst of escalations was throttled and dropped."},
            {"id": "N-303", "kind": "call",
             "text": "Ticket summaries contain customer emails and phone numbers; "
                     "pages go to personal phones so personal data must be masked."},
            {"id": "N-304", "kind": "ticket",
             "text": "On-call engineers asked for a weekly rota change; unrelated to "
                     "the automation."},
        ],
        "labels": {"N-301": ["schema_drift"], "N-302": ["rate_limit"], "N-303": ["pii"],
                   "N-304": []},
    },
}


def _body(cid: str, i: int, era: str, rng: random.Random) -> dict:
    day = 1 + i % 27
    ts = f"2026-03-{day:02d}T{9 + i % 9:02d}:{rng.randint(0, 59):02d}:00Z"
    if cid == "northbound":
        return {"event": "shipment.delivered", "id": f"evt_{1000 + i}", "data": {
            "shipment": {"ref": f"SH-{4100 + i}", "delivered_at": ts},
            "charge": {"amount_cents": rng.randint(8000, 90000), "currency": "usd"},
            "consignee": {"account": f"NB-{200 + rng.randint(0, 40)}"}}}
    if cid == "larkspur":
        return {"type": "payment.settled", "id": f"evt_{2000 + i}", "data": {"object": {
            "id": f"py_{7000 + i}", "amount": f"{rng.randint(50, 900)}.{rng.randint(0, 99):02d}",
            "currency": rng.choice(["usd", "usd", "cad"]), "settled": ts,
            "customer": f"cus_{80 + rng.randint(0, 30)}"}}}
    ticket = {"id": f"T-{5000 + i}", "priority": rng.choice(["p1", "p2"]),
              "title": rng.choice(["Checkout fails", "Login loop", "Export stuck"]),
              "escalated_at": ts}
    if era == "live":
        ticket["account"] = {"id": f"RB-{70 + rng.randint(0, 20)}"}
    else:
        ticket["account_ref"] = f"RB-{70 + rng.randint(0, 20)}"
    return {"event": "ticket.escalated", "id": f"evt_{3000 + i}", "ticket": ticket}


def _expected(cid: str, body: dict) -> dict:
    if cid == "northbound":
        d = body["data"]
        return {"shipment_ref": d["shipment"]["ref"], "amount_cents": d["charge"]["amount_cents"],
                "currency": d["charge"]["currency"].upper(),
                "delivered_on": d["shipment"]["delivered_at"][:10],
                "account": d["consignee"]["account"]}
    if cid == "larkspur":
        o = body["data"]["object"]
        dollars, cents = o["amount"].split(".")
        return {"payment_id": o["id"], "amount_cents": int(dollars) * 100 + int(cents),
                "currency": o["currency"].upper(), "settled_on": o["settled"][:10],
                "customer_ref": o["customer"]}
    t = body["ticket"]
    return {"ticket_id": t["id"], "severity": t["priority"].upper(), "summary": t["title"],
            "account_ref": t.get("account_ref") or t["account"]["id"],
            "escalated_on": t["escalated_at"][:10]}


@lru_cache(maxsize=None)
def samples(cid: str) -> list[dict]:
    """Recorded deliveries: the first six are the sender's documented examples ('spec'),
    the rest are captured from production ('live')."""
    c = CUSTOMERS[cid]
    env = c["environment"]
    rng = random.Random(f"{cid}-samples")
    out = []
    for i in range(10):
        era = "spec" if i < 6 else "live"
        body = _body(cid, i, era if c.get("drift") else "spec", rng)
        out.append({
            "id": f"{cid}-{i + 1}", "era": era, "body": body,
            "headers": {env["sig_header"]: env["sig_prefix"] + sign(c["secret"], body),
                        "Content-Type": "application/json"},
            "expected": _expected(cid, body)})
    return out


@lru_cache(maxsize=None)
def process_log(cid: str) -> list[dict]:
    """One row per human or automated handling of a case, weeks 1..8; the automation for
    `live_step` goes live in week 5."""
    c = CUSTOMERS[cid]
    rng = random.Random(f"{cid}-log")
    rows = []
    for week in range(1, WEEKS + 1):
        for s in c["steps"]:
            n = max(1, int(s["cases_per_week"] * rng.uniform(0.9, 1.1)))
            outcomes, weights = zip(*s["outcomes"].items())
            for k in range(n):
                row = {"week": week, "case": f"{cid[:2]}{week}-{s['step'][:3]}{k}",
                       "step": s["step"], "source": s["source"]}
                automated = s["step"] == c["live_step"] and week >= GO_LIVE_WEEK
                if automated and rng.random() >= c["p_integration_fail"]:
                    row.update(actor="automation", minutes=0.1, outcome="auto",
                               reason="")
                elif automated:
                    row.update(actor="human", reason="integration_error",
                               minutes=round(s["mean_min"] * rng.uniform(1.0, 1.4), 1),
                               outcome="manual_rework")
                else:
                    row.update(actor="human", reason="",
                               minutes=round(max(0.5, rng.gauss(s["mean_min"],
                                                                s["mean_min"] * 0.25)), 1),
                               outcome=rng.choices(outcomes, weights)[0])
                rows.append(row)
    return rows
