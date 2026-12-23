"""Property tax billing for an invented county: the system under test.

Two builds exist. The candidate carries two real defects the checks have to find.
"""
from dataclasses import dataclass
from datetime import date
from decimal import ROUND_HALF_UP, Decimal

CANDIDATE, FIXED = "2026.11", "2026.11.1"
BUILDS = (CANDIDATE, FIXED)
CENT = Decimal("0.01")


@dataclass(frozen=True)
class Parcel:
    number: str
    assessed: int
    exemption: int
    millage: str


PARCELS = {
    p.number: p
    for p in (
        Parcel("04-118-220", 312_400, 50_000, "17.2500"),
        Parcel("04-131-007", 184_900, 25_000, "17.2500"),
        Parcel("09-022-415", 529_750, 0, "19.8134"),
        Parcel("11-306-090", 97_300, 50_000, "16.4410"),
    )
}


def money(value: Decimal) -> Decimal:
    return value.quantize(CENT, rounding=ROUND_HALF_UP)


def gross_tax(parcel: Parcel) -> Decimal:
    taxable = max(parcel.assessed - parcel.exemption, 0)
    return money(Decimal(taxable) * Decimal(parcel.millage) / 1000)


def discount_rate(paid: date, build: str) -> Decimal:
    """4% in November falling by 1% a month to face value in March (2026 tax year)."""
    ends = [(date(2026, 11, 30), 4), (date(2026, 12, 31), 3), (date(2027, 1, 31), 2), (date(2027, 2, 28), 1)]
    for end, percent in ends:
        if paid < end or (build == FIXED and paid == end):
            return Decimal(percent) / 100
    return Decimal(0)


def amount_due(parcel: Parcel, paid: date, build: str) -> Decimal:
    return money(gross_tax(parcel) * (1 - discount_rate(paid, build)))


@dataclass(frozen=True)
class Attempt:
    """One message from the card processor. A retry repeats the payment reference under a new message id."""

    message_id: str
    payment_ref: str
    parcel: str
    amount: Decimal


def post(attempts: list[Attempt], build: str) -> list[Attempt]:
    seen, ledger = set(), []
    for attempt in attempts:
        key = attempt.payment_ref if build == FIXED else attempt.message_id
        if key not in seen:
            seen.add(key)
            ledger.append(attempt)
    return ledger


def delinquent(ledger: list[Attempt], paid_on: date) -> list[str]:
    paid: dict[str, Decimal] = {}
    for entry in ledger:
        paid[entry.parcel] = paid.get(entry.parcel, Decimal(0)) + entry.amount
    return [n for n, p in PARCELS.items() if paid.get(n, Decimal(0)) < amount_due(p, paid_on, FIXED)]
