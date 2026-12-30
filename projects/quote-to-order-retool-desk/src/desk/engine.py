"""Workflow ranking, quote-to-order checks with an approval queue, and cited procedure lookup.
Code computes every figure; a model may only rephrase a cited article. All data is made up."""
from __future__ import annotations

import re

# key, name, system, items a month, minutes by hand, minutes after, build weeks, data readiness 1-3, data class
WORKFLOWS = [
    ("quote_order", "Won quote to sales order", "CRM and ERP", 140, 35, 6, 4, 3, "Business"),
    ("ticket_triage", "Support ticket intake and routing", "Ticketing", 620, 7, 2, 3, 3, "Customer"),
    ("status_report", "Weekly project status report", "Reporting", 90, 45, 10, 2, 2, "Business"),
    ("funding_forms", "Funding application paperwork", "Documents", 12, 240, 90, 6, 2, "Public sector"),
    ("renewals", "Licence and warranty renewals", "CRM", 75, 25, 5, 3, 2, "Business"),
    ("device_intake", "Field photos to asset register", "ERP", 200, 9, 3, 5, 1, "Customer"),
]
GOVERNANCE = [
    ("Business", "May go to an approved hosted model", "Manager samples results weekly"),
    ("Customer", "Names and contacts removed first", "A person confirms before the customer sees it"),
    ("Public sector", "Stays inside; no student or resident data to any model", "A person signs every filing"),
]
PRICE_BOOK = {"SW-48P": ("48-port access switch", 2150.0), "AP-6E": ("Wi-Fi 6E access point", 640.0),
              "FW-MID": ("Firewall appliance", 4800.0), "CAB-6A": ("Cat6A cabling, per drop", 185.0),
              "SUP-1Y": ("One year of support", 1200.0)}
CUSTOMERS = {"C-101": ("Maple Valley School District", "net 45", True),
             "C-102": ("Harbor County Library", "net 30", False),
             "C-103": ("Redwood Community College", "net 30", True),
             "C-104": ("Town of Alder Creek", "net 30", False)}
# id, customer, PO number, funding reference, [(sku, qty, unit price)]
QUOTES = [
    ("Q-7001", "C-101", "PO-5521", "FRN-22019", [("SW-48P", 6, 2150.0), ("CAB-6A", 48, 185.0)]),
    ("Q-7002", "C-102", "PO-0884", "", [("AP-6E", 14, 640.0)]),
    ("Q-7003", "C-103", "PO-3310", "", [("FW-MID", 2, 4800.0), ("SUP-1Y", 2, 1200.0)]),
    ("Q-7004", "C-104", "", "", [("SW-48P", 2, 2150.0)]),
    ("Q-7005", "C-101", "PO-5540", "FRN-22031", [("AP-6E", 60, 512.0)]),
    ("Q-7006", "C-102", "PO-0891", "", [("SUP-1Y", 1, 1200.0), ("AP-6E", 3, 640.0)]),
    ("Q-7007", "C-104", "PO-7712", "", [("FW-MID", 1, 4800.0), ("CAB-6A", 24, 185.0)]),
    ("Q-7008", "C-103", "PO-3342", "FRN-23008", [("SW-48P", 40, 2150.0)]),
]
APPROVAL_LIMIT = 50000.0

# id, title, text
ARTICLES = [
    ("P-01", "Price changes on a quote", "A discount or price change below the price book needs written approval from a sales manager before the order is entered."),
    ("P-02", "Purchase order required", "No sales order is released to purchasing without a customer purchase order number."),
    ("P-03", "E-Rate and funded orders", "A funded school or college order must carry the funding reference number on the order and on every invoice."),
    ("P-04", "Large orders", "An order over 50,000 dollars needs a second approval from finance before release."),
    ("P-05", "Returns and warranty", "A warranty return is opened as a ticket with the serial number; the replacement ships once the serial is confirmed."),
    ("P-06", "New user access", "Access to the CRM or ERP is requested by the manager and removed on the last working day."),
]


def rank(rate: float = 60.0, build_week_cost: float = 4000.0) -> list[dict]:
    rows = []
    for key, name, system, items, before, after, weeks, ready, data in WORKFLOWS:
        hours = items * (before - after) / 60
        value = hours * rate
        rows.append({"key": key, "name": name, "system": system, "hours_saved": round(hours, 1),
                     "monthly_value": round(value), "build_weeks": weeks,
                     "payback_months": round(weeks * build_week_cost / value, 1),
                     "readiness": ready, "data_class": data,
                     "verdict": "Fix the data first" if ready < 2 else "Build"})
    rows.sort(key=lambda r: (r["readiness"] < 2, r["payback_months"]))
    return rows


def check(quote: tuple) -> dict:
    qid, cust, po, funding, lines = quote
    name, terms, funded = CUSTOMERS[cust]
    reasons, total, out = [], 0.0, []
    for sku, qty, price in lines:
        item, book = PRICE_BOOK[sku]
        total += qty * price
        out.append({"sku": sku, "item": item, "qty": qty, "price": price, "book": book})
        if price < book:
            reasons.append(f"{sku} is priced {(1 - price / book) * 100:.0f}% under the price book (P-01)")
    if not po:
        reasons.append("No customer purchase order number (P-02)")
    if funded and not funding:
        reasons.append("Funded customer without a funding reference (P-03)")
    if total > APPROVAL_LIMIT:
        reasons.append("Total is over 50,000 and needs finance approval (P-04)")
    return {"quote": qid, "customer": name, "terms": terms, "po": po, "funding": funding,
            "total": round(total, 2), "lines": out, "reasons": reasons}


class Desk:
    def __init__(self) -> None:
        self.orders: dict[str, dict] = {}
        self.held: dict[str, dict] = {}
        self.log: list[str] = []

    def _post(self, c: dict, by: str) -> None:
        number = f"SO-{4001 + len(self.orders)}"
        self.orders[c["quote"]] = {"order": number, "quote": c["quote"], "customer": c["customer"],
                                   "total": c["total"], "by": by}
        self.log.append(f"{c['quote']} posted to ERP as {number} ({by})")

    def run(self) -> dict:
        posted = held = skipped = 0
        for q in QUOTES:
            if q[0] in self.orders or q[0] in self.held:
                skipped += 1
                continue
            c = check(q)
            if c["reasons"]:
                self.held[q[0]] = c
                self.log.append(f"{q[0]} held: {'; '.join(c['reasons'])}")
                held += 1
            else:
                self._post(c, "rules")
                posted += 1
        return {"posted": posted, "waiting": held, "skipped": skipped, **self.state()}

    def decide(self, qid: str, approve: bool, who: str, note: str) -> dict:
        if qid not in self.held:
            raise KeyError(qid)
        if not who.strip() or len(note.strip()) < 5:
            raise ValueError("Give your name and a reason of at least 5 characters.")
        c = self.held.pop(qid)
        if approve:
            self._post(c, f"approved by {who.strip()}: {note.strip()}")
        else:
            self.held[qid] = {**c, "rejected": True}
            self.log.append(f"{qid} sent back to sales by {who.strip()}: {note.strip()}")
        return self.state()

    def state(self) -> dict:
        return {"orders": list(self.orders.values()), "held": list(self.held.values()), "log": self.log[-40:]}


STOP = set("a an and are be before can do does for from how i if in is it must need needs of on or our the to what when who with without we".split())  # noqa: SIM905


def words(text: str) -> set[str]:
    return {w.rstrip("s") for w in re.findall(r"[a-z0-9]+", text.lower()) if w not in STOP}


def lookup(question: str) -> dict | None:
    asked = words(question)
    score, art = max(((len(asked & words(t + " " + b)), (i, t, b)) for i, t, b in ARTICLES), key=lambda x: x[0])
    return {"id": art[0], "title": art[1], "text": art[2]} if score >= 2 else None
