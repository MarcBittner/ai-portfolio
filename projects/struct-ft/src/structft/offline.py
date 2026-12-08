"""Deterministic stand-in for a model: exact regex extraction plus seeded, realistic faults.

This is a SIMULATION, not a language model. ``clean`` parses the synthetic templates
exactly; ``first_attempt`` then corrupts the output in ways small LLMs do (stringified
numbers, wrong enum case, dropped fields, silent wrong values), chosen by a hash of the
document so every run is identical. ``repair`` fixes only the fields the validator named,
at most ``REPAIR_CAPACITY`` per round, mimicking a model that follows error feedback.
"""

import hashlib
import json
import re
from datetime import datetime

REPAIR_CAPACITY = 2
_MON = {m: i + 1 for i, m in enumerate(
    ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"])}
_SYM = {"$": "USD", "€": "EUR", "£": "GBP"}
_PRIO = {1: "urgent", 2: "high", 3: "medium", 4: "low"}


def _iso(s: str) -> str:
    m = re.match(r"([A-Z][a-z]{2}) (\d{1,2}), (\d{4})", s)
    if m:
        return f"{int(m[3]):04d}-{_MON[m[1]]:02d}-{int(m[2]):02d}"
    return s.strip()


def _num(s: str) -> float:
    return round(float(s.replace(",", "")), 2)


def _invoice(t: str) -> dict:
    cur = re.search(r"Currency: (\w{3})", t) or re.search(r"\n(?:\d+ \| .+ \| )(\w{3}) ", t)
    if "INVOICE " in t.split("\n")[0]:
        items = [{"description": m[1], "quantity": int(m[2]), "unit_price": _num(m[3])}
                 for m in re.finditer(r"^- (.+) x(\d+) @ ([\d,.]+)$", t, re.M)]
        return {
            "invoice_number": re.search(r"INVOICE (\S+)", t)[1],
            "vendor": re.search(r"From: (.+)", t)[1].strip(),
            "invoice_date": _iso(re.search(r"Date: (.+)", t)[1]),
            "due_date": _iso(re.search(r"Due: (.+)", t)[1]),
            "currency": cur[1], "line_items": items,
            "total": _num(re.search(r"Total due: ([\d,.]+)", t)[1]),
        }
    items = [{"description": m[2].strip(), "quantity": int(m[1]), "unit_price": _num(m[4])}
             for m in re.finditer(r"^(\d+) \| (.+) \| (\w{3}) ([\d,.]+)$", t, re.M)]
    head = re.search(r"Invoice No\. (\S+) \| Issued (\S+) \| Payment due (\S+)", t)
    return {
        "invoice_number": head[1], "vendor": t.split("\n")[0].strip(),
        "invoice_date": head[2], "due_date": head[3], "currency": cur[1],
        "line_items": items, "total": _num(re.search(r"TOTAL \w{3} ([\d,.]+)", t)[1]),
    }


def _ticket(t: str) -> dict:
    if t.startswith("Ticket "):
        return {
            "ticket_id": re.search(r"Ticket (\S+)", t)[1],
            "customer_email": re.search(r"From: (\S+)", t)[1],
            "subject": re.search(r"Subject: (.+)", t)[1].strip(),
            "priority": re.search(r"Priority: (\w+)", t)[1].lower(),
            "category": re.search(r"Category: (\w+)", t)[1].lower(),
            "product": re.search(r"Product: (.+)", t)[1].strip(),
        }
    head = re.match(r"\[(\S+)\] (.+)", t)
    return {
        "ticket_id": head[1], "customer_email": re.search(r"Reporter (\S+)", t)[1],
        "subject": head[2].strip(),
        "priority": _PRIO[int(re.search(r"Severity P(\d)", t)[1])],
        "category": re.search(r"Area: (\w+)", t)[1],
        "product": re.search(r"Product: (.+)", t)[1].strip(),
    }


def _job(t: str) -> dict:
    if t.startswith("Job "):
        head = re.match(r"Job (\S+): (.+) at (.+)", t)
        loc = re.search(r"Location: (.+) \((Remote|On-site)\)", t)
        sal = re.search(r"Salary: (.)([\d,]+) - .([\d,]+)", t)
        return {
            "job_id": head[1], "title": head[2], "company": head[3].strip(),
            "location": loc[1], "remote": loc[2] == "Remote",
            "employment_type": re.search(r"Type: (.+)", t)[1].lower().replace("-", "_"),
            "salary_min": int(sal[2].replace(",", "")),
            "salary_max": int(sal[3].replace(",", "")), "currency": _SYM[sal[1]],
            "skills": [s.strip() for s in re.search(r"Skills: (.+)", t)[1].split(",")],
        }
    head = re.match(r"(.+) is hiring: (.+) \((\S+)\)", t)
    where = re.search(r"Where: (.+)", t)[1]
    sal = re.search(r"Compensation: (\d+)k-(\d+)k (\w{3})", t)
    return {
        "job_id": head[3], "title": head[2], "company": head[1],
        "location": where.replace("Remote - ", "").replace(" - On-site", ""),
        "remote": where.startswith("Remote"),
        "employment_type": re.search(r"Employment: (.+)", t)[1].replace(" ", "_"),
        "salary_min": int(sal[1]) * 1000, "salary_max": int(sal[2]) * 1000,
        "currency": sal[3], "skills": [s.strip() for s in
                                        re.search(r"Stack: (.+)", t)[1].split(";")],
    }


_CLEAN = {"invoice": _invoice, "ticket": _ticket, "job": _job}


def clean(kind: str, text: str) -> dict:
    """Empty dict when the text matches none of the known templates."""
    try:
        return _CLEAN[kind](text)
    except (AttributeError, TypeError, KeyError, ValueError, IndexError):
        return {}


def _usd_to_us(d: str) -> str:
    return datetime.strptime(d, "%Y-%m-%d").strftime("%m/%d/%Y")


def _swap(o: dict, a: str, b: str) -> None:
    o[a], o[b] = o[b], o[a]


def _drop(key):
    return lambda o: o.pop(key, None)


def _set(key, fn):
    return lambda o: o.__setitem__(key, fn(o[key]))


_TYPE_FAULTS = {
    "invoice": [
        _set("total", lambda v: f"{v:,.2f}"),
        _set("invoice_date", _usd_to_us),
        _drop("vendor"),
        _set("currency", str.lower),
        lambda o: o["line_items"][0].__setitem__("quantity", str(o["line_items"][0]["quantity"])),
        _set("total", lambda v: round(v + 10, 2)),
        lambda o: _swap(o, "invoice_date", "due_date"),
    ],
    "ticket": [
        _set("priority", str.capitalize),
        _drop("category"),
        _set("customer_email", lambda v: f"<{v}>"),
        _set("ticket_id", str.lower),
    ],
    "job": [
        _set("salary_min", lambda v: f"{v // 1000}k"),
        _set("remote", lambda v: "yes" if v else "no"),
        _set("skills", ", ".join),
        lambda o: _swap(o, "salary_min", "salary_max"),
        _set("employment_type", lambda v: v.replace("_", "-").title()),
    ],
}
_SILENT = {
    "invoice": lambda o: o.__setitem__("currency", "EUR" if o["currency"] != "EUR" else "USD"),
    "ticket": lambda o: o.__setitem__(
        "category", "bug" if o["category"] != "bug" else "billing"),
    "job": lambda o: o.__setitem__(
        "employment_type", "contract" if o["employment_type"] != "contract" else "full_time"),
}


def _roll(text: str) -> tuple[int, int]:
    h = int(hashlib.sha256(text.encode()).hexdigest()[:12], 16)
    return h % 100, h // 100


def first_attempt(kind: str, text: str) -> dict:
    """roll <40 clean, <65 one fault, <80 two, <90 three (needs two repair rounds), else a
    schema-valid wrong value that no validator can see."""
    out = json.loads(json.dumps(clean(kind, text)))
    if not out:
        return out
    roll, h = _roll(text)
    if roll >= 90:
        _SILENT[kind](out)
        return out
    count = 0 if roll < 40 else 1 if roll < 65 else 2 if roll < 80 else 3
    faults = _TYPE_FAULTS[kind]
    for i in range(min(count, len(faults))):
        try:
            faults[(h + i * 3) % len(faults)](out)
        except (KeyError, TypeError, AttributeError):
            continue
    return out


def repair(kind: str, text: str, prev: dict, errors: list[dict]) -> dict:
    good = clean(kind, text)
    out = json.loads(json.dumps(prev))
    fixed: list[str] = []
    for e in errors:
        top = e["path"].split(".")[0]
        if top and top not in fixed and len(fixed) < REPAIR_CAPACITY and top in good:
            out[top] = good[top]
            fixed.append(top)
    return out
