"""The claim is decided here, by plain code from the facts. No model is asked."""

from dataclasses import dataclass, field
from datetime import date, timedelta

OPENED = "2027-01-01"


@dataclass(frozen=True)
class Rule:
    id: str
    title: str
    text: str
    source: str
    url: str
    limit: int | None = None
    opened: str = OPENED


_COURTS = "https://selfhelp.courts.ca.gov/guide-security-deposits-california"
_REGZ = "https://www.law.cornell.edu/cfr/text/12/1026.13"

RULES = {
    r.id: r
    for r in (
        Rule("ca_21_days", "21 days to itemize or return",
             "A California landlord has 21 calendar days after the tenant moves out to return the deposit, "
             "or to send an itemized list of deductions with the rest of the money.",
             "California Courts self-help guide, Civil Code 1950.5", _COURTS, limit=21),
        Rule("ca_receipts", "Receipts above $125",
             "If repairs and cleaning together cost more than $125, receipts or invoices go with the list.",
             "California Courts self-help guide, Civil Code 1950.5", _COURTS, limit=12_500),
        Rule("ca_setoff", "A court may still hear the landlord",
             "A landlord who missed the steps in good faith may still ask a court to set off real damage "
             "or unpaid rent.",
             "Granberry v. Islay Investments (1995) 9 Cal.4th 738",
             "https://scocal.stanford.edu/opinion/granberry-v-islay-investments-31631"),
        Rule("ca_weekend", "A last day on a weekend",
             "A last day that falls on a Saturday or holiday can move to the next business day. "
             "Whether that applies here is a legal question.",
             "California Code of Civil Procedure 12a",
             "https://california.public.law/codes/ca_civ_proc_code_section_12a"),
        Rule("z_60_days", "60 days to report a billing error",
             "A written billing error notice must reach the card company within 60 days after it sent the "
             "first statement that shows the error.",
             "Regulation Z, 12 CFR 1026.13(b)", _REGZ, limit=60),
        Rule("z_billing_error", "A charge that should not be there",
             "A charge on a card statement that the holder did not make is a billing error. "
             "A second charge for one purchase is treated that way here.",
             "Regulation Z, 12 CFR 1026.13(a)", _REGZ),
        Rule("z_answer", "What the card company must do",
             "It acknowledges the notice within 30 days and resolves it within two billing cycles, at most "
             "90 days. The disputed amount need not be paid meanwhile.",
             "Regulation Z, 12 CFR 1026.13(c) and (d)", _REGZ),
    )
}

LABELS = {
    "deposit_paid": "Deposit paid",
    "refunded": "Money already returned",
    "keys_returned": "Keys returned",
    "list_sent": "Deductions list sent",
    "cleaning_repairs": "Deducted for cleaning and repairs",
    "receipts_attached": "Receipts attached",
    "statement_sent": "Statement sent",
    "notice_received": "Dispute letter arrived",
    "charge_first": "First charge",
    "charge_second": "Second charge",
    "same_purchase": "Same purchase twice",
}
TYPES = {
    "deposit_paid": "money",
    "refunded": "money",
    "keys_returned": "date",
    "list_sent": "date",
    "cleaning_repairs": "money",
    "receipts_attached": "yesno",
    "statement_sent": "date",
    "notice_received": "date",
    "charge_first": "money",
    "charge_second": "money",
    "same_purchase": "yesno",
}
FIELDS = {
    "deposit": ["deposit_paid", "keys_returned", "list_sent", "refunded", "cleaning_repairs", "receipts_attached"],
    "card": ["statement_sent", "charge_first", "charge_second", "same_purchase", "notice_received"],
}


def cents(text: str) -> int:
    whole, _, part = text.replace(",", "").replace("$", "").strip().partition(".")
    if not whole.isdigit() or (part and not part.isdigit()) or len(part) > 2:
        raise ValueError("not an amount")
    return int(whole) * 100 + int(part.ljust(2, "0") or 0)


def money(value: int) -> str:
    return f"${value // 100:,}.{value % 100:02d}"


def day_text(value: date) -> str:
    return f"{value:%B} {value.day}, {value.year}"


@dataclass
class Claim:
    status: str  # owed | disputed | nothing | too_late | check
    headline: str
    reason: str
    rules: list[str] = field(default_factory=list)
    amount: int = 0
    disputed: int = 0
    days: int | None = None
    limit: int | None = None
    needs: list[str] = field(default_factory=list)


def _open(needs: list[str]) -> Claim:
    names = ", ".join(LABELS[n].lower() for n in needs)
    return Claim("check", "A person checks this first", f"Not yet known: {names}.", needs=needs)


def _missing(values: dict, names: list[str]) -> list[str]:
    return [n for n in names if values.get(n) is None]


def _deposit(v: dict) -> Claim:
    if needs := _missing(v, ["deposit_paid", "keys_returned", "list_sent", "refunded"]):
        return _open(needs)
    keys, sent = date.fromisoformat(v["keys_returned"]), date.fromisoformat(v["list_sent"])
    limit = RULES["ca_21_days"].limit
    days = (sent - keys).days
    left = cents(v["deposit_paid"]) - cents(v["refunded"])
    timing = f"The deductions list was sent on day {days} after the keys went back. The rule allows {limit}."
    if days < 0 or left < 0:
        why = "The list is dated before the keys went back." if days < 0 else "More came back than was paid."
        return Claim("check", "A person checks this first", why, days=days, limit=limit)
    if days > limit:
        deadline = keys + timedelta(days=limit)
        next_business = deadline + timedelta(days={5: 2, 6: 1}.get(deadline.weekday(), 0))
        if next_business != deadline and sent <= next_business:
            return Claim("check", "A person checks this first",
                         f"Day {limit} was a {deadline:%A}. The list went out on day {days}, the next business day "
                         "or before it.", ["ca_21_days", "ca_weekend"], days=days, limit=limit)
        if left == 0:
            return Claim("nothing", "Nothing is owed: the deposit already came back",
                         timing, ["ca_21_days"], days=days, limit=limit)
        return Claim("owed", f"Likely owed: {money(left)}", timing, ["ca_21_days", "ca_setoff"],
                     amount=left, days=days, limit=limit)
    if needs := _missing(v, ["cleaning_repairs"]):
        return _open(needs)
    spent, above = cents(v["cleaning_repairs"]), RULES["ca_receipts"].limit
    if spent > above:
        if needs := _missing(v, ["receipts_attached"]):
            return _open(needs)
        if v["receipts_attached"] == "no":
            disputed = min(spent, left)
            if disputed:
                return Claim("disputed", f"Ask for receipts: {money(disputed)} is in dispute",
                             f"The list was on time (day {days} of {limit}), but {money(spent)} for cleaning and "
                             f"repairs came with no receipts. Above {money(above)} they are required.",
                             ["ca_receipts", "ca_21_days"], disputed=disputed, days=days, limit=limit)
    proof = "with receipts" if spent > above else f"{money(spent)}, and receipts are not needed up to {money(above)}"
    return Claim("nothing", "Nothing owed under these two rules",
                 f"The list was on time: day {days} of {limit}. Cleaning and repairs: {proof}. Whether each "
                 "deduction is fair is not judged here.", ["ca_21_days", "ca_receipts"], days=days, limit=limit)


def _card(v: dict) -> Claim:
    if needs := _missing(v, FIELDS["card"]):
        return _open(needs)
    sent, got = date.fromisoformat(v["statement_sent"]), date.fromisoformat(v["notice_received"])
    limit = RULES["z_60_days"].limit
    days = (got - sent).days
    if days < 0:
        return Claim("check", "A person checks this first", "The letter arrived before the statement was sent.",
                     days=days, limit=limit)
    if v["same_purchase"] != "yes" or cents(v["charge_first"]) != cents(v["charge_second"]):
        return Claim("nothing", "No double charge found", "The two lines are not the same purchase.",
                     ["z_billing_error"], days=days, limit=limit)
    timing = f"The letter reached the card company on day {days} after the statement. The rule allows {limit}."
    if days > limit:
        return Claim("too_late", "Too late for this rule: $0.00", timing + " Other routes may exist: ask a person.",
                     ["z_60_days"], days=days, limit=limit)
    amount = cents(v["charge_second"])
    return Claim("owed", f"Likely owed: {money(amount)}", "One purchase was charged twice. " + timing,
                 ["z_billing_error", "z_60_days", "z_answer"], amount=amount, days=days, limit=limit)


def decide(kind: str, values: dict) -> Claim:
    return {"deposit": _deposit, "card": _card}[kind](values)
