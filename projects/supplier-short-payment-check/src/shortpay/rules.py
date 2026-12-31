"""The only place a claim is decided. Amounts are whole cents."""

from dataclasses import dataclass

from .text import day, money, norm_part, plural


@dataclass(frozen=True)
class Limit:
    cents: int
    percent: float

    def allows(self, total_cents):
        return max(self.cents, round(total_cents * self.percent / 100))


@dataclass(frozen=True)
class Fact:
    agreed: bool
    by: str
    on: str
    note: str

    def said(self):
        when = f", came in {day(self.on)}" if self.on else ""
        note = f', note: "{self.note}"' if self.note else ""
        return f"confirmed by {self.by}{when}{note}"


@dataclass(frozen=True)
class Question:
    key: str
    text: str
    yes: str
    no: str
    kind: str
    po: str
    part: str


@dataclass(frozen=True)
class Decision:
    verdict: str  # pay, refuse or person
    cents: int
    reason: str
    question: Question | None = None
    settled_by: tuple = ()


def _gaps(invoice, order, arrivals):
    """Each way a billed line differs from the order or from what arrived, in money."""
    for billed in invoice["lines"]:
        part, npart, unit = billed["part"], norm_part(billed["part"]), billed["unit"]
        qty, price = billed["qty"], billed["cents"]
        matches = [x for x in order["lines"] if norm_part(x["part"]) == npart]
        if not matches:
            yield ("order", npart, qty * price,
                   f"Did we order {plural(qty, unit)} of {part}? Order {order['po']} does not list this part.",
                   "Yes, we ordered it", "No, we did not",
                   f"{part} was not ordered")
            continue
        ordered_qty, agreed_price = sum(x["qty"] for x in matches), matches[0]["cents"]
        if price > agreed_price:
            yield ("price", npart, (price - agreed_price) * qty,
                   (f"Was a price of {money(price)} a {unit} agreed for {part}? "
                    f"Order {order['po']} says {money(agreed_price)}."),
                   "Yes, that price was agreed", "No, the order price holds",
                   f"the higher price for {part} was not agreed")
        unit_price = min(price, agreed_price)
        if qty > ordered_qty:
            yield ("extra", npart, (qty - ordered_qty) * unit_price,
                   f"Did we agree to take {plural(qty, unit)} of {part}? Order {order['po']} is for {ordered_qty}.",
                   "Yes, we agreed", "No, only what we ordered",
                   f"more {part} was billed than ordered")
        if arrivals is None:
            continue
        got = arrivals.get(npart, 0)
        if got < qty:
            short = plural(qty - got, unit)
            yield ("arrival", npart, (qty - got) * unit_price,
                   (f"Did the other {short} of {part} on order {order['po']} arrive? "
                    f"The warehouse sheet shows {got}, the invoice bills {qty}."),
                   "Yes, they arrived", "No, they did not arrive",
                   f"{short} of {part} did not arrive")


def decide(invoice, order, paid_cents, arrivals, limit, facts):
    total = sum(x["qty"] * x["cents"] for x in invoice["lines"])
    number = invoice["no"]
    if paid_cents >= total:
        return Decision("refuse", 0, f"Invoice {number} is already paid in full: {money(paid_cents)} paid "
                                     f"of {money(total)}.")
    po = order["po"]
    open_gaps, not_owed, denied, settled = [], 0, [], []
    for kind, part, cents, text, yes, no, short_reason in _gaps(invoice, order, arrivals):
        fact = facts.get((po, part, kind))
        if fact is None:
            open_gaps.append((cents, Question(f"{kind}:{po}:{part}", text, yes, no, kind, po, part)))
        else:
            settled.append(fact)
            if not fact.agreed:
                not_owed += cents
                denied.append(f"{short_reason} ({fact.said()})")
    allowed = limit.allows(total)
    unsettled = sum(c for c, _ in open_gaps)
    if unsettled > allowed:
        question = max(open_gaps, key=lambda g: g[0])[1]
        return Decision("person", 0, f"The records differ by {money(unsettled)}, more than your limit of "
                                     f"{money(allowed)}.", question, tuple(settled))
    owed = total - not_owed - paid_cents
    because = "; ".join(denied)
    if owed <= 0:
        return Decision("refuse", 0, f"Nothing more is owed: {because}. The {money(paid_cents)} already paid "
                                     "covers the rest.", settled_by=tuple(settled))
    if denied:
        reason = f"{money(owed)} is still owed. The rest is not: {because}."
    else:
        said = " ".join(f"{f.said()[0].upper()}{f.said()[1:]}." for f in settled)
        within = f" They differ by {money(unsettled)}, inside your limit." if unsettled else ""
        lead = f"{said} So the whole invoice is owed:" if settled else "Order, arrival and invoice agree."
        reason = f"{lead} {money(total)} was billed and {money(paid_cents)} paid.{within}".strip()
    return Decision("pay", owed, reason, settled_by=tuple(settled))
