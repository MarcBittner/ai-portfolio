"""What the page sends: the exports of three systems, the ledger, and the sync rules under test. Money is in cents."""
from datetime import date
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, PrivateAttr, model_validator

Id = Annotated[str, Field(min_length=1, max_length=60)]
Text = Annotated[str, Field(max_length=120)]
Cents = Annotated[int, Field(ge=-10**11, le=10**11)]
Day = Annotated[date, Field(ge=date(2015, 1, 1), le=date(2045, 12, 31))]
Period = Annotated[str, Field(pattern=r"^20\d\d-(0[1-9]|1[0-2])$")]
Trip = Literal["flight", "hotel", "car"]

SUSPENSE, CLEARING, PREPAID, EQUIPMENT = "9999", "2100", "1400", "1500"
TRIP_ACCOUNT = {"flight": "6210", "hotel": "6220", "car": "6230"}


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Account(Strict):
    id: Id
    name: Text
    kind: Literal["expense", "asset", "clearing"]
    active: bool = True


class Move(Strict):
    """From this day the person belongs to this team, in the HR system."""
    person: Id
    start: Day
    team: Id


class Card(Strict):
    id: Id
    date: Day
    person: Id
    merchant: Id
    kind: Text
    amount: Cents
    team: Id
    """The team that the card tool still has on file."""


class Booking(Strict):
    id: Id
    date: Day
    travel: Day
    person: Id
    supplier: Text
    kind: Trip
    amount: Cents
    cancelled: bool = False
    team: Id


class Line(Strict):
    """One ledger line. ref is the card charge or booking it came from, key the id that stops a second posting."""
    ref: Id
    key: Text
    run: Text
    period: Period
    account: Id
    team: Id
    amount: Cents


class Rules(Strict):
    double: Literal["none", "travel_merchants", "matched"] = "none"
    team: Literal["tool", "hr_today", "hr_on_date"] = "tool"
    key: Literal["none", "source"] = "none"
    cancelled: Literal["ignore", "reverse"] = "ignore"
    later_trips: Literal["expense", "prepaid"] = "expense"
    equipment: Literal["merchant", "limit"] = "merchant"
    """Where a hardware charge goes: by its merchant alone, or to Equipment from the limit up."""
    merchants: dict[Id, Id] = Field(default_factory=dict, max_length=600)


class Book(Strict):
    today: Day
    period: Period
    """The month being closed. Earlier months are locked."""
    accounts: Annotated[list[Account], Field(min_length=1, max_length=200)]
    people: Annotated[list[Move], Field(min_length=1, max_length=2000)]
    cards: Annotated[list[Card], Field(max_length=2000)]
    bookings: Annotated[list[Booking], Field(max_length=1000)]
    ledger: Annotated[list[Line], Field(max_length=9000)]
    equipment_limit: Annotated[int, Field(ge=1, le=10**9)] = 250_000
    live: Rules
    draft: Rules
    # Copies made with model_copy keep it: they may change the ledger or the rules, not the charges or bookings.
    _pairs: dict[str, str] | None = PrivateAttr(None)

    @model_validator(mode="after")
    def fits(self):
        accounts = {a.id for a in self.accounts}
        for need in (SUSPENSE, CLEARING, PREPAID, EQUIPMENT, *TRIP_ACCOUNT.values()):
            if need not in accounts:
                raise ValueError(f"account {need} is missing from the chart of accounts")
        ids = [x.id for x in [*self.cards, *self.bookings]]
        if len(ids) != len(set(ids)):
            twice = next(i for i in ids if ids.count(i) > 1)
            raise ValueError(f"{twice} is there twice among the card charges and bookings")
        if any(x.amount == 0 for x in [*self.cards, *self.bookings]) or any(b.amount < 0 for b in self.bookings):
            raise ValueError("a card charge cannot be 0, and a booking must be more than 0")
        people = {m.person for m in self.people}
        for x in [*self.cards, *self.bookings]:
            if x.person not in people:
                raise ValueError(f"{x.id}: {x.person} is not in the HR export")
            if x.date > self.today:
                raise ValueError(f"{x.id} is dated after today, {self.today}")
        known = set(ids)
        for line in self.ledger:
            if line.account not in accounts:
                raise ValueError(f"ledger line for {line.ref}: account {line.account} is not in the chart of accounts")
            if line.ref not in known:
                raise ValueError(f"ledger line for {line.ref}: no card charge or booking has this id")
        for rules in (self.live, self.draft):
            for merchant, account in rules.merchants.items():
                if account not in accounts:
                    raise ValueError(f"{merchant} is mapped to account {account}, which does not exist")
        return self
