"""Deadline and limitation rules. Pure functions; the model never touches these.

The jurisdiction table is illustrative, not legal advice: real answer periods and
limitation periods vary by court, claim type and service method.
"""

from dataclasses import dataclass
from datetime import date, timedelta


@dataclass(frozen=True)
class Jurisdiction:
    code: str
    name: str
    answer_days: int
    sol_years: int


JURISDICTIONS: dict[str, Jurisdiction] = {
    j.code: j
    for j in (
        Jurisdiction("CA", "California", 30, 4),
        Jurisdiction("NY", "New York", 20, 6),
        Jurisdiction("TX", "Texas", 21, 4),
        Jurisdiction("FL", "Florida", 20, 5),
        Jurisdiction("IL", "Illinois", 30, 5),
        Jurisdiction("OH", "Ohio", 28, 6),
        Jurisdiction("GA", "Georgia", 30, 6),
        Jurisdiction("WA", "Washington", 20, 6),
    )
}

SERVICE_EXTRA_DAYS = {"personal": 0, "substitute": 10, "mail": 5, "posting": 10, "unknown": 0}

HOLIDAYS = frozenset(
    date.fromisoformat(d)
    for d in (
        "2026-05-25", "2026-06-19", "2026-07-03", "2026-09-07", "2026-10-12", "2026-11-11",
        "2026-11-26", "2026-12-25", "2027-01-01", "2027-01-18", "2027-02-15", "2027-05-31",
        "2027-06-18", "2027-07-05", "2027-09-06", "2027-10-11", "2027-11-11", "2027-11-25",
        "2027-12-24",
    )
)  # fmt: skip


def is_business_day(d: date) -> bool:
    return d.weekday() < 5 and d not in HOLIDAYS


def next_business_day(d: date) -> date:
    while not is_business_day(d):
        d += timedelta(days=1)
    return d


def answer_deadline(served: date, state: str, method: str) -> tuple[date, int]:
    """Last day to answer and the day count used, rolled past weekends and holidays."""
    j = JURISDICTIONS[state]
    days = j.answer_days + SERVICE_EXTRA_DAYS.get(method, 0)
    return next_business_day(served + timedelta(days=days)), days


def sol_expiry(last_payment: date, state: str) -> date:
    j = JURISDICTIONS[state]
    try:
        return last_payment.replace(year=last_payment.year + j.sol_years)
    except ValueError:
        return last_payment.replace(year=last_payment.year + j.sol_years, day=28)


def sol_expired(last_payment: date, served: date, state: str) -> bool:
    return served > sol_expiry(last_payment, state)
