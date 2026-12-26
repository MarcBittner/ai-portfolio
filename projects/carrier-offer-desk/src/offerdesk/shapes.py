from typing import Literal

from pydantic import BaseModel, Field, model_validator

Kind = Literal["yes", "ask", "too_low", "no_truck", "unclear", "ignore"]


class Reading(BaseModel):
    kind: Kind
    amount: int | None = Field(None, ge=1, le=99_999)
    ready: int | None = Field(None, ge=0, le=1440)
    quote: str = Field("", max_length=700)
    by: Literal["rules", "model", "person"] = "rules"
    note: str = Field("", max_length=400)
    hold: str | None = Field(None, max_length=400)
    other: "Reading | None" = None

    @model_validator(mode="after")
    def amount_fits(self):
        if self.kind == "ask" and self.amount is None:
            raise ValueError("A carrier's own rate needs an amount.")
        return self


class Carrier(BaseModel):
    name: str = Field(min_length=1, max_length=60)
    authority_days: int = Field(ge=0, le=40_000)
    cargo_cover: int = Field(ge=0, le=10_000_000)


class Reply(BaseModel):
    carrier: Carrier
    offer: int = Field(ge=1, le=99_999)
    text: str = Field(max_length=700)
    reading: Reading
    settled: Reading | None = None
    sample: bool = False


class Load(BaseModel):
    lane: str = Field(min_length=1, max_length=80)
    freight: str = Field("", max_length=120)
    miles: int = Field(ge=1, le=4000)
    start: int = Field(ge=0, le=1439)
    cover_by: int = Field(ge=0, le=1439)
    pickup: int = Field(ge=0, le=1439)
    minutes_per_call: int = Field(ge=5, le=240)
    customer_pays: int = Field(ge=100, le=60_000)
    margin_pct: int = Field(ge=0, le=60)
    miss_cost: int = Field(ge=100, le=99_999)

    @model_validator(mode="after")
    def clock_runs_forward(self):
        if not self.start <= self.cover_by <= self.pickup:
            raise ValueError("The start, the cover-by time and the pickup must follow each other on one day.")
        return self


class State(BaseModel):
    load: Load
    log: str = Field(max_length=12_000)
    replies: list[Reply] = Field(max_length=40)


class Advice(BaseModel):
    kind: Literal["offer", "take", "book", "settle", "missed"]
    offer: int | None = None
    who: str | None = None
    headline: str
    approval: list[str] = []
    yes_chance: float | None = None
    why: list[str] = []


class Effect(BaseModel):
    kind: Kind
    amount: int | None
    effect: str
    blocked: str | None = None
    held: str | None = None
    takeable: bool = False
    price: int | None = None
    rate_after: int
    ordinary_after: float


class Ladder(BaseModel):
    booked: int | None
    who: str | None
    calls: int


class Desk(BaseModel):
    now: int
    calls_left: int
    lane_rate: int
    lane_spread_pct: float
    log_rows: int
    rate: int
    band: tuple[int, int]
    ordinary: float
    truck_share: float
    buy_limit: int
    advice: Advice
    next_offers: list[int]
    cover_chance: float
    expected_cost: int
    lane_only_offer: int | None
    every_no_offer: int | None
    chart_rates: list[int]
    chart_history: list[float]
    chart_today: list[float]
    replies: list[Effect]
    ladder: Ladder | None = None
