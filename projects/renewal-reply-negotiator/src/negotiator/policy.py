"""The price rules. They decide every number; no model is involved here."""
from dataclasses import dataclass, replace
from datetime import date, timedelta

YEARLY_RISE_BP = 500
OFFER_DAYS = 14
MAX_SEAT_GROWTH = 2


@dataclass(frozen=True)
class Step:
    name: str
    condition: str
    max_bp: int
    years: int
    prepay: bool


STEPS = [
    Step("Standard renewal", "1 year, price rises 5%", 0, 1, False),
    Step("Drop the rise", "1 year, same price as today", 0, 1, False),
    Step("Up to 8% off", "1 year, paid up front", 800, 1, True),
    Step("Up to 15% off", "2 years, each paid up front", 1500, 2, True),
]


@dataclass(frozen=True)
class Reading:
    discount_bp: int | None = None
    seats: int | None = None
    price_objection: bool = False
    person: str | None = None


@dataclass(frozen=True)
class Offer:
    rung: int
    discount_bp: int
    years: int
    prepay: bool
    seats: int
    unit_cents: int
    total_cents: int
    valid_until: date
    seats_held: bool = False
    by_person: bool = False


class Handoff(Exception):
    """The agent has to stop. `price` tells whether a one-off price would settle it."""

    def __init__(self, reason: str, price: bool = False):
        super().__init__(reason)
        self.price = price


def percent(bp: int) -> str:
    return f"{bp / 100:g}%"


def unit_price(account: dict, rung: int, bp: int) -> int:
    factor = 10000 + YEARLY_RISE_BP if rung == 0 else 10000 - bp
    return (account["unit_cents"] * factor + 5000) // 10000


def seats_for(account: dict, reading: Reading, current: Offer) -> tuple[int, bool]:
    if reading.seats is None:
        return current.seats, False
    return max(reading.seats, account["active_seats"]), reading.seats < account["active_seats"]


def build(account: dict, rung: int, bp: int, years: int, prepay: bool, seats: int, today: date) -> Offer:
    unit = unit_price(account, rung, bp)
    until = min(today + timedelta(days=OFFER_DAYS), account["renews_on"] - timedelta(days=1))
    return Offer(rung, bp, years, prepay, seats, unit, unit * seats, until)


def next_offer(account: dict, reading: Reading, current: Offer, today: date) -> Offer:
    if reading.person:
        raise Handoff(f"The customer raises {reading.person}. The agent may not answer that.")
    asks_price = reading.price_objection or bool(reading.discount_bp)
    if not asks_price and reading.seats is None:
        raise Handoff("The agent found neither a clear yes nor a request for a price or seats.")

    if current.by_person:
        raise Handoff("A person set the last price, so a person answers this one too.", price=True)
    if reading.seats and reading.seats > MAX_SEAT_GROWTH * account["seats"]:
        raise Handoff(f"The customer asks for {reading.seats} seats, "
                      f"more than twice the {account['seats']} they pay for now.")

    rung, bp = current.rung, current.discount_bp
    if asks_price and not (reading.discount_bp and reading.discount_bp <= bp):
        rung, bp = _move(reading.discount_bp, rung, bp)

    seats, held = seats_for(account, reading, current)
    step = STEPS[rung]
    offer = build(account, rung, bp, step.years, step.prepay, seats, today)
    if offer.unit_cents < account["floor_cents"]:
        raise Handoff(f"{percent(bp)} off would put the seat price under the floor for this account.", price=True)
    return replace(offer, seats_held=held)


def _move(asked: int | None, rung: int, bp: int) -> tuple[int, int]:
    if asked:
        for i in range(rung, len(STEPS)):
            if STEPS[i].max_bp >= asked:
                return i, asked
    if bp < STEPS[rung].max_bp:
        return rung, STEPS[rung].max_bp
    if rung + 1 == len(STEPS):
        raise Handoff("The last step of the price rules is already offered and the customer wants more.", price=True)
    return rung + 1, STEPS[rung + 1].max_bp


def one_off(account: dict, bp: int, years: int, current: Offer, today: date) -> Offer:
    if bp < current.discount_bp:
        raise ValueError(f"{percent(current.discount_bp)} off is already offered in writing. It cannot be made worse.")
    offer = build(account, len(STEPS), bp, years, False, current.seats, today)
    if offer.unit_cents < account["floor_cents"]:
        raise ValueError(f"${offer.unit_cents / 100:,.2f} a seat is under the floor of "
                         f"${account['floor_cents'] / 100:,.2f}. The floor holds for people too.")
    return replace(offer, by_person=True)
