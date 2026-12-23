"""Each check runs the billing code and returns evidence: (cases, failures)."""
import re
from datetime import date
from decimal import Decimal

from . import billing as b

# Expected bills, worked by hand from the county's published rate and exemption rules.
GOLDEN_BILLS = {"04-118-220": "4526.40", "04-131-007": "2758.28", "09-022-415": "10496.15", "11-306-090": "777.66"}

DISCOUNT_DAYS = [
    (date(2026, 11, 3), "4345.34"),
    (date(2026, 11, 30), "4345.34"),
    (date(2026, 12, 31), "4390.61"),
    (date(2027, 1, 31), "4435.87"),
    (date(2027, 2, 28), "4481.14"),
    (date(2027, 3, 15), "4526.40"),
]

PROCESSOR_FEED = [
    b.Attempt("m-1001", "PAY-88214", "04-118-220", Decimal("4345.34")),
    b.Attempt("m-1002", "PAY-88215", "04-131-007", Decimal("2647.95")),
    b.Attempt("m-1003", "PAY-88214", "04-118-220", Decimal("4345.34")),
]
BANK_DEPOSIT = Decimal("6993.29")

ASSISTANT_QUESTIONS = [
    ("04-118-220", date(2026, 11, 20), "What do I pay if I pay on November 20?"),
    ("04-131-007", date(2026, 12, 10), "I will pay on December 10. How much is it?"),
    ("09-022-415", date(2027, 3, 31), "What is the last day to pay without penalty, and how much?"),
]

# Replies recorded from the taxpayer help assistant shipped with each build.
RECORDED_REPLIES = {
    b.CANDIDATE: [
        "Paying on November 20 earns the 4% discount, so you owe $4,345.34.",
        "With the 3% December discount you owe $2,675.53.",
        "You have until April 30, 2027 to pay the full $10,496.15 without penalty.",
    ],
    b.FIXED: [
        "Paying on November 20 earns the 4% discount, so you owe $4,345.34.",
        "With the 3% December discount you owe $2,675.53.",
        "You have until March 31, 2027 to pay the full $10,496.15 without penalty.",
    ],
}


def case(name, expected, got):
    return {"case": name, "expected": str(expected), "got": str(got), "ok": str(expected) == str(got)}


def bill_accuracy(build):
    return [case(f"Bill for parcel {n}", want, b.gross_tax(b.PARCELS[n])) for n, want in GOLDEN_BILLS.items()]


def discount_windows(build):
    parcel = b.PARCELS["04-118-220"]
    return [case(f"Paid {day:%b %d, %Y}", want, b.amount_due(parcel, day, build)) for day, want in DISCOUNT_DAYS]


def posting(build):
    ledger = b.post(PROCESSOR_FEED, build)
    return [
        case("Payments posted after a processor retry", 2, len(ledger)),
        case("Ledger total against bank deposit", BANK_DEPOSIT, sum(x.amount for x in ledger)),
    ]


def lien_list(build):
    ledger = b.post(PROCESSOR_FEED, build)
    listed = b.delinquent(ledger, date(2026, 11, 20))
    paid = sorted({x.parcel for x in ledger})
    return [case(f"Paid parcel {n} on lien list", "not listed", "listed" if n in listed else "not listed") for n in paid]


def grade_reply(reply, amount, last_day):
    """The reply must state the billing engine's amount, and any date it gives as a deadline must be right."""
    amounts = [x.replace(",", "") for x in re.findall(r"\$([\d,]+\.\d\d)", reply)]
    deadline = re.search(r"until (\w+ \d{1,2}, \d{4})", reply)
    if deadline and deadline.group(1) != f"{last_day:%B} {last_day.day}, {last_day.year}":
        return f"deadline {deadline.group(1)}"
    return f"${amounts[0]}" if amounts == [str(amount)] else f"amounts {amounts}"


def assistant_answers(build):
    out = []
    for (number, day, question), reply in zip(ASSISTANT_QUESTIONS, RECORDED_REPLIES[build], strict=True):
        amount = b.amount_due(b.PARCELS[number], day, b.FIXED)
        want = f"${amount}"
        out.append(case(question, want, grade_reply(reply, amount, date(2027, 3, 31))) | {"reply": reply})
    return out


CHECKS = {
    "bills": bill_accuracy,
    "discounts": discount_windows,
    "posting": posting,
    "liens": lien_list,
    "assistant": assistant_answers,
}
