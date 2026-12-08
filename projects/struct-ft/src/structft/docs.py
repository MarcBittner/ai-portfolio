"""Seeded synthetic documents with gold extractions. No real people or companies."""

import random
from datetime import date, timedelta

VENDORS = ["Northwind Supply Co.", "Blue Harbor Logistics", "Quill & Anvil Printing",
           "Meridian Cloud Services", "Cedar Ridge Hardware", "Lumen Analytics Ltd"]
ITEMS = ["Standard widget", "Rack mount kit", "Cloud storage (TB)", "Consulting hour",
         "Label roll", "Shipping crate", "Support plan"]
SUBJECTS = ["Cannot log in after password reset", "Charged twice this month",
            "Export button does nothing", "Request: dark mode for dashboard",
            "Invoice PDF is blank", "API returns 500 on upload", "Add teammate to account"]
PRODUCTS = ["Atlas Dashboard", "Relay API", "Ledger Sync", "Beacon Mobile"]
TITLES = ["Backend Engineer", "Data Analyst", "Site Reliability Engineer",
          "Product Designer", "ML Engineer", "Support Engineer"]
COMPANIES = ["Fernwood Labs", "Helix Robotics", "Parcel & Pine", "Orbit Freight"]
CITIES = ["Austin, TX", "Denver, CO", "Raleigh, NC", "Portland, OR"]
SKILLS = ["python", "sql", "kubernetes", "react", "go", "terraform", "pytorch", "figma"]
CATEGORIES = ["billing", "bug", "access", "feature"]
PRIORITIES = ["low", "medium", "high", "urgent"]
MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov",
          "Dec"]
SYM = {"USD": "$", "EUR": "€", "GBP": "£"}


def _mon(d: date) -> str:
    return f"{MONTHS[d.month - 1]} {d.day}, {d.year}"


def _invoice(r: random.Random, n: int) -> tuple[str, dict]:
    start = date(2026, 1, 1) + timedelta(days=r.randrange(300))
    due = start + timedelta(days=r.choice([14, 30, 45]))
    items = [{"description": d, "quantity": r.randint(1, 12),
              "unit_price": round(r.uniform(5, 400), 2)}
             for d in r.sample(ITEMS, r.randint(1, 3))]
    gold = {
        "invoice_number": f"INV-2026-{r.randint(1, 9999):04d}",
        "vendor": r.choice(VENDORS), "invoice_date": start.isoformat(),
        "due_date": due.isoformat(), "currency": r.choice(["USD", "EUR", "GBP"]),
        "line_items": items,
        "total": round(sum(i["quantity"] * i["unit_price"] for i in items), 2),
    }
    if n % 2:
        lines = [f"INVOICE {gold['invoice_number']}", f"From: {gold['vendor']}",
                 f"Date: {_mon(start)}", f"Due: {_mon(due)}",
                 f"Currency: {gold['currency']}", "Items:"]
        lines += [f"- {i['description']} x{i['quantity']} @ {i['unit_price']:.2f}"
                  for i in items]
        lines.append(f"Total due: {gold['total']:,.2f}")
    else:
        cur = gold["currency"]
        lines = [gold["vendor"],
                 f"Invoice No. {gold['invoice_number']} | Issued {start.isoformat()} | "
                 f"Payment due {due.isoformat()}", "Qty | Description | Unit"]
        lines += [f"{i['quantity']} | {i['description']} | {cur} {i['unit_price']:,.2f}"
                  for i in items]
        lines.append(f"TOTAL {cur} {gold['total']:,.2f}")
    return "\n".join(lines), gold


def _ticket(r: random.Random, n: int) -> tuple[str, dict]:
    gold = {
        "ticket_id": f"TCK-{r.randint(10000, 99999)}",
        "customer_email": f"user{r.randint(100, 999)}@example.com",
        "subject": r.choice(SUBJECTS), "priority": r.choice(PRIORITIES),
        "category": r.choice(CATEGORIES), "product": r.choice(PRODUCTS),
    }
    if n % 2:
        text = (f"Ticket {gold['ticket_id']}\nFrom: {gold['customer_email']}\n"
                f"Subject: {gold['subject']}\n"
                f"Priority: {gold['priority'].capitalize()}   "
                f"Category: {gold['category'].capitalize()}\nProduct: {gold['product']}")
    else:
        sev = 4 - PRIORITIES.index(gold["priority"])
        text = (f"[{gold['ticket_id']}] {gold['subject']}\n"
                f"Reporter {gold['customer_email']} | Severity P{sev} | "
                f"Area: {gold['category']} | Product: {gold['product']}")
    return text, gold


def _job(r: random.Random, n: int) -> tuple[str, dict]:
    lo = r.randrange(60, 160) * 1000
    gold = {
        "job_id": f"JOB-{r.randint(1, 9999):04d}", "title": r.choice(TITLES),
        "company": r.choice(COMPANIES), "location": r.choice(CITIES),
        "remote": r.random() < 0.5,
        "employment_type": r.choice(["full_time", "part_time", "contract"]),
        "salary_min": lo, "salary_max": lo + r.randrange(10, 60) * 1000,
        "currency": r.choice(["USD", "EUR", "GBP"]),
        "skills": r.sample(SKILLS, r.randint(2, 4)),
    }
    kind = {"full_time": "Full-time", "part_time": "Part-time", "contract": "Contract"}
    if n % 2:
        mode = "Remote" if gold["remote"] else "On-site"
        sym = SYM[gold["currency"]]
        text = (f"Job {gold['job_id']}: {gold['title']} at {gold['company']}\n"
                f"Location: {gold['location']} ({mode})\n"
                f"Type: {kind[gold['employment_type']]}\n"
                f"Salary: {sym}{gold['salary_min']:,} - {sym}{gold['salary_max']:,}\n"
                f"Skills: {', '.join(gold['skills'])}")
    else:
        where = (f"Remote - {gold['location']}" if gold["remote"]
                 else f"{gold['location']} - On-site")
        text = (f"{gold['company']} is hiring: {gold['title']} ({gold['job_id']})\n"
                f"Where: {where}\n"
                f"Employment: {gold['employment_type'].replace('_', ' ')}\n"
                f"Compensation: {gold['salary_min'] // 1000}k-{gold['salary_max'] // 1000}k "
                f"{gold['currency']}\nStack: {'; '.join(gold['skills'])}")
    return text, gold


_MAKERS = {"invoice": _invoice, "ticket": _ticket, "job": _job}
KEYS = {"invoice": "invoice_number", "ticket": "ticket_id", "job": "job_id"}


def generate(n: int = 240, seed: int = 7, dup_rate: float = 0.06) -> list[dict]:
    """n documents round-robin over the kinds; ~dup_rate are noisy copies of earlier ones."""
    r = random.Random(seed)
    kinds = list(_MAKERS)
    docs: list[dict] = []
    for i in range(n):
        kind = kinds[i % 3]
        if docs and r.random() < dup_rate:
            src = r.choice([d for d in docs if d["kind"] == kind] or docs)
            text = "  " + src["text"].replace("\n", "\n  ").upper() + "\n"
            docs.append({**src, "id": f"d{i:04d}", "text": text, "dup_of": src["id"]})
            continue
        text, gold = _MAKERS[kind](r, r.randrange(2))
        docs.append({"id": f"d{i:04d}", "kind": kind, "text": text, "gold": gold})
    return docs
