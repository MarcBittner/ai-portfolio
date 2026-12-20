"""Synthetic source systems: CRM companies (HubSpot-shaped), support tickets, finance invoices. Seeded, so every run is identical."""

import random

PLANS = ["publisher", "advertiser", "agency"]
WEEKS = 6
PER_WEEK = 40

TEMPLATES = {
    "password_reset": ["I am locked out and need a password reset", "Cannot sign in to the dashboard, login fails after reset"],
    "refund_status": ["Where is my refund? I was charged twice last week", "Asking for the money back, refund still pending"],
    "invoice_question": ["Need a copy of the November invoice", "Billing question: the invoice total does not match my receipt"],
    "attribution_mismatch": ["Conversions in the postback do not reconcile with your attribution report",
                             "Tracking mismatch between our system and the attribution numbers"],
    "partner_payout": ["Where is my commission payout? The statement shows a pending balance",
                       "Publisher payment for the invoice period has not arrived, rev share payout missing",
                       "Payout is late, please check the statement"],
}
NOISE = ["Something is wrong with my account, please help", "Hello, following up on my earlier message"]


def companies(batch: int) -> list[dict]:
    rnd = random.Random(11)
    rows = []
    for i in range(1, 31):
        rows.append({"id": f"C{i:03d}", "name": f"Account {i:03d}", "plan": rnd.choice(PLANS),
                     "owner_email": f"owner{i % 5}@example.com", "updated_at": "2026-10-01"})
    rows[3]["id"] = None
    rows[7]["owner_email"] = "not-an-email"
    if batch >= 2:
        rows += [{"id": "C002", "name": "Account 002", "plan": "agency", "owner_email": "owner9@example.com", "updated_at": "2026-11-15"},
                 {"id": "C005", "name": "Account 005", "plan": "advertiser", "owner_email": "owner2@example.com", "updated_at": "2026-11-20"},
                 {"id": "C031", "name": "Account 031", "plan": "publisher", "owner_email": "owner1@example.com", "updated_at": "2026-11-21"}]
    return rows


def tickets() -> list[dict]:
    rnd = random.Random(7)
    out, n = [], 0
    for week in range(1, WEEKS + 1):
        payout = {5: 10, 6: 16}.get(week, 0)
        for k in range(PER_WEEK):
            n += 1
            if k < payout:
                cat = "partner_payout"
            elif rnd.random() < 0.07:
                cat = rnd.choice(["password_reset", "refund_status", "invoice_question", "attribution_mismatch"])
                out.append(_ticket(n, week, cat, rnd.choice(NOISE), rnd))
                continue
            else:
                cat = rnd.choice(["password_reset", "refund_status", "invoice_question", "attribution_mismatch"])
            out.append(_ticket(n, week, cat, rnd.choice(TEMPLATES[cat]), rnd))
    out.append({"ticket_id": "T9999", "account_id": "C999", "week": 6, "text": "Invoice question from an unknown account", "true_category": "invoice_question"})
    return out


def _ticket(n: int, week: int, cat: str, text: str, rnd: random.Random) -> dict:
    return {"ticket_id": f"T{n:04d}", "account_id": f"C{rnd.randint(1, 30):03d}", "week": week, "text": text, "true_category": cat}


def invoices() -> list[dict]:
    rnd = random.Random(5)
    rows = []
    for i in range(1, 91):
        rows.append({"invoice_id": f"I{i:04d}", "account_id": f"C{rnd.randint(1, 30):03d}", "amount": round(rnd.uniform(200, 9000), 2),
                     "status": rnd.choice(["paid", "paid", "open", "overdue"]), "issued_week": rnd.randint(1, WEEKS)})
    rows[10]["amount"] = -50.0
    return rows
