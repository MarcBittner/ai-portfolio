"""One visitor's copy of the rental house. The whole of it is one JSON document."""
from datetime import date, timedelta
from typing import Annotated, Literal

from pydantic import BaseModel, Field, StringConstraints, model_validator

from .catalogue import DEPOTS, ITEMS, TURNAROUND_DAYS, accessories, lane

Qty = Annotated[int, Field(ge=0, le=100_000)]
Text = Annotated[str, StringConstraints(max_length=4000)]
Day = date  # the field `date` below would hide the type
Fault = Literal["none", "lost_reply", "lost_request", "refuse"]


class Booking(BaseModel):
    who: Text
    item: str
    depot: str
    qty: Qty
    start: date
    end: date  # last day the gear is not on the shelf: travel and checking included
    hold: str = ""  # key of the run that holds it, empty once it is firm

    @model_validator(mode="after")
    def known(self):
        if self.item not in ITEMS or self.depot not in DEPOTS or self.end < self.start:
            raise ValueError("unknown item or depot, or dates the wrong way round")
        return self


class Order(BaseModel):
    id: Text
    show: Text
    contact: Text
    depot: str
    prep: date
    load_in: date
    ret: date
    weeks: int = Field(ge=1, le=60)
    discount: int = Field(ge=0, le=90)
    lines: dict[str, Qty]

    @model_validator(mode="after")
    def known(self):
        if self.depot not in DEPOTS or set(self.lines) - set(ITEMS) or not self.prep <= self.load_in <= self.ret:
            raise ValueError("unknown item or depot, or dates the wrong way round")
        return self


class Change(BaseModel):
    op: Literal["add", "remove", "set", "swap", "dates"]
    item: str | None = None
    qty: Annotated[int, Field(ge=1, le=100_000)] | None = None
    all: bool = False
    to_item: str | None = None
    to_qty: Annotated[int, Field(ge=1, le=100_000)] | None = None
    field: Literal["prep", "load_in", "ret"] | None = None
    date: Day | None = None
    quote: Text
    options: list[str] = []
    note: Text = ""


class Reading(BaseModel):
    by: Literal["rules", "model"] = "rules"
    label: Text = ""
    why_rules: Text = ""
    changes: list[Change] = Field(default=[], max_length=40)
    unread: list[Text] = []
    price_asks: list[Text] = []
    bypass_asks: list[Text] = []
    undecided: list[Text] = []
    trace: list[Text] = []
    tokens: int = 0
    seconds: float = 0


class Step(BaseModel):
    system: Literal["Rental system", "Trucking", "Partner rental", "Contract", "Outbox"]
    kind: Literal["hold", "truck", "partner", "amend", "reply"]
    action: Text
    key: Text
    payload: dict = {}
    state: Literal["pending", "sent", "done", "unknown", "refused", "undone"] = "pending"
    result: Text = ""


class Run(BaseModel):
    id: Text
    approved_by: Text
    plan: dict
    steps: list[Step]
    state: Literal["running", "stopped", "done", "undone"] = "running"
    message: Text = ""


class Request(BaseModel):
    id: Text
    order: Text
    sender: Text
    subject: Text
    text: Text
    own: bool = False
    status: Literal["open", "waiting", "running", "done", "handed_over"] = "open"
    reading: Reading = Reading()
    plan: dict = {}
    run: Run | None = None
    past_runs: list[Run] = []


class External(BaseModel):
    """A record in somebody else's system."""
    kind: Literal["truck", "partner"]
    ref: Text
    order: Text
    text: Text
    cost: float
    lines: dict[str, Qty]
    cancelled: bool = False


class Addendum(BaseModel):
    key: Text
    ref: Text
    order: Text
    rows: list[tuple[Text, Text, Text]]
    value: float
    approved_by: Text


class Mail(BaseModel):
    key: Text
    to: Text
    text: Text
    kind: Text


class Limits(BaseModel):
    max_value: int = Field(default=5000, ge=0, le=1_000_000)
    max_cost: int = Field(default=1000, ge=0, le=1_000_000)
    min_margin: int = Field(default=40, ge=0, le=100)
    min_notice: int = Field(default=4, ge=0, le=60)


class World(BaseModel):
    stock: dict[str, dict[str, Qty]]
    bookings: list[Booking] = Field(max_length=2000)
    orders: dict[str, Order]
    requests: list[Request] = Field(max_length=60)
    limits: Limits = Limits()
    fault: Fault = "none"
    closed: list[Text] = []  # lanes and partner items that said no
    external: dict[str, External] = {}
    addenda: list[Addendum] = []
    outbox: list[Mail] = []
    counter: int = 0

    @model_validator(mode="after")
    def linked(self):
        if any(r.order not in self.orders for r in self.requests) or set(self.stock) != set(ITEMS):
            raise ValueError("a request points at no order, or stock is missing")
        return self

    def request(self, rid: str) -> Request | None:
        return next((r for r in self.requests if r.id == rid), None)


def busy(home: str, depot: str, prep: date, ret: date) -> tuple[date, date]:
    """First and last day a unit is off the shelf in `depot` for a show served from `home`."""
    travel = 0 if depot == home else lane(home, depot)[0]
    return prep - timedelta(days=travel), ret + timedelta(days=travel + TURNAROUND_DAYS)


def order(oid: str, show: str, domain: str, depot: str, prep: date, load_in: date, ret: date, weeks: int,
          discount: int, lines: dict[str, int]) -> Order:
    return Order(id=oid, show=show, contact=f"production@{domain}", depot=depot, prep=prep, load_in=load_in, ret=ret,
                 weeks=weeks, discount=discount, lines=lines | accessories(lines))
