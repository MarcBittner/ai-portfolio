"""What the agent would book from a purchase order, and every check on it. The records are the systems of record:
quotes come from the sales system, accounts and earlier bookings from finance. They share names, not ids."""
import re

from .reader import CATALOGUE, compact, company, missing, po_key

CHECKS = [
    ("read", "Every value was found in the order", False),
    ("sum", "The lines add up to the total", False),
    ("quote", "The quote is the latest revision", False),
    ("match", "Items, quantity and price equal the quote", False),
    ("entity", "The buyer is the customer on the quote", False),
    ("terms", "Payment terms equal the quote", False),
    ("start", "The start date equals the quote", False),
    ("duplicate", "The order was not booked before", True),
    ("clause", "No acceptance or cancellation clause", True),
    ("first", "The customer has ordered before", False),
    ("twin", "The customer has one account in finance", False),
]
NAMES = {k: n for k, n, _ in CHECKS} | {"limit": "The order is not above the limit"}
CONTROLS = {k for k, _, c in CHECKS if c}
CLAUSE = re.compile(r"(?i)[^.\n]*\b(accept(?:ance|ed)|terminat\w+|cancel\w*|refund\w*)\b[^.\n]*")
FIELD_WORDS = {"po_number": "order number", "buyer": "buyer", "quote": "quote number", "currency": "currency",
               "total": "total", "start": "start date", "terms": "payment terms", "lines": "items"}


def cash(v: float, currency: str | None) -> str:
    return f"{currency or ''} {v:,.2f}".strip()


def total(lines: list[dict]) -> float:
    return round(sum(x["qty"] * x["price"] for x in lines), 2)


class Records:
    def __init__(self, accounts: list[dict], quotes: list[dict]):
        self.accounts = accounts
        self.quotes = quotes
        self.bookings: list[dict] = []  # {received, account, po, quote, order}

    def quote(self, ref: str | None, rev: int | None) -> tuple[dict | None, dict | None]:
        """The revision the order names, and the latest one."""
        revs = sorted((q for q in self.quotes if q["id"] == ref), key=lambda q: q["rev"])
        if not revs:
            return None, None
        return next((q for q in revs if q["rev"] == rev), revs[-1]), revs[-1]

    def accounts_of(self, name: str) -> list[dict]:
        return sorted((a for a in self.accounts if company(a["name"]) == company(name)), key=lambda a: a["id"])


def assess(v: dict, text: str, rec: Records, received: str = "9999", order_id: str = "") -> dict:
    """Returns the booking the agent would make and the checks that fail, each with its reason in words."""
    named, latest = rec.quote(v["quote"], v["rev"])
    fails: dict[str, str] = {}
    if gaps := missing(v):
        fails["read"] = "Not found in the order: " + ", ".join(FIELD_WORDS[f] for f in gaps)
    if not named:
        ref = v["quote"] or "a quote"
        return {"booking": None, "quote": None, "account": None, "fails": fails,
                "blocked": f"{ref} is not in the sales system, so there is nothing to book against"
                if v["quote"] else "The order names no quote that could be read"}
    twins = rec.accounts_of(named["customer"])
    account = twins[0]
    lines = v["lines"] or named["lines"]
    cur = v["currency"] or named["currency"]
    booking = {"account": account["id"], "currency": cur, "start": v["start"] or named["start"],
               "terms": v["terms"] or named["terms"],
               "lines": sorted(({"sku": x["sku"], "qty": x["qty"], "price": x["price"]} for x in lines),
                               key=lambda x: x["sku"])}
    amount = total(lines)
    if v["total"] is not None and v["lines"] and abs(amount - v["total"]) > 0.05:
        fails["sum"] = f"The lines come to {cash(amount, cur)}, the order says {cash(v['total'], cur)}"
    if named["rev"] != latest["rev"]:
        fails["quote"] = f"The order names revision {named['rev']}, sales has sent revision {latest['rev']}"
    if diff := differences(lines, cur, named):
        fails["match"] = "; ".join(diff)
    if v["tax_id"]:
        if compact(v["tax_id"]) != compact(account["tax_id"]):
            fails["entity"] = f"Tax number {v['tax_id']} is not the one of {account['name']} ({account['tax_id']})"
    elif v["buyer"] and company(v["buyer"]) != company(account["name"]):
        fails["entity"] = f"{v['buyer']} is not {account['name']}, and the order gives no tax number"
    if v["terms"] is not None and v["terms"] != named["terms"]:
        fails["terms"] = f"The order says {v['terms']} days, the quote {named['terms']}"
    if v["start"] and v["start"] != named["start"]:
        fails["start"] = f"Read as {v['start']}, the quote says {named['start']}"
    earlier = [b for b in rec.bookings if b["received"] < received and b["order"] != order_id]
    ids = {a["id"] for a in twins}
    if v["po_number"] and (b := next((b for b in earlier if b["account"] in ids and b["po"] == po_key(v["po_number"])), None)):
        fails["duplicate"] = f"Order number {v['po_number']} was booked from {b['order']} on {b['received'][:10]}"
    elif b := next((b for b in earlier if b["quote"] == named["id"]), None):
        fails["duplicate"] = f"Quote {named['id']} was already booked from {b['order']} on {b['received'][:10]}"
    if m := CLAUSE.search(text):
        fails["clause"] = "The order says: " + " ".join(m[0].split())[:160]
    if not any(a["orders_before"] for a in twins) and not any(b["account"] in ids for b in earlier):
        fails["first"] = f"{account['name']} has not ordered before"
    if len(twins) > 1:
        fails["twin"] = f"Finance has {len(twins)} accounts named {account['name']}: " + ", ".join(
            f"{a['id']} ({a['remark']})" for a in twins)
    return {"booking": booking, "quote": named, "account": account, "fails": fails, "blocked": None}


def differences(lines: list[dict], currency: str, quote: dict) -> list[str]:
    out = []
    mine, theirs = {x["sku"]: x for x in lines}, {x["sku"]: x for x in quote["lines"]}
    if len(mine) != len(lines):
        out.append("one item stands on two lines")
    for sku in sorted(mine.keys() | theirs.keys()):
        a, b = mine.get(sku), theirs.get(sku)
        if not a or not b:
            out.append(f"{CATALOGUE[sku]} is only on the {'quote' if b else 'order'}")
            continue
        if a["qty"] != b["qty"]:
            out.append(f"{sku}: quantity {a['qty']:g}, the quote says {b['qty']:g}")
        if abs(a["price"] - b["price"]) > 0.005:
            out.append(f"{sku}: price {a['price']:,.2f}, the quote says {b['price']:,.2f}")
    if currency != quote["currency"]:
        out.append(f"currency {currency}, the quote is in {quote['currency']}")
    return out


def booked_wrongly(agent: dict, desk: dict | None) -> list[str]:
    """What would have to be undone if the agent had booked this alone."""
    if desk is None:
        return ["The desk did not book this order"]
    words = {"account": "account", "currency": "currency", "start": "start date", "terms": "payment days"}
    out = [f"{w}: agent {agent[k]}, desk {desk[k]}" for k, w in words.items() if agent[k] != desk[k]]
    show = lambda b: ", ".join(f"{x['qty']:g} x {x['sku']} at {x['price']:,.2f}" for x in b["lines"])  # noqa: E731
    key = lambda b: sorted((x["sku"], x["qty"], round(x["price"], 2)) for x in b["lines"])  # noqa: E731
    if key(agent) != key(desk):
        out.append(f"items: agent {show(agent)}, desk {show(desk)}")
    return out
