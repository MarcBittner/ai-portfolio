from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

MAX_PILOTS = 14  # the plan tries every combination, and 2^14 still answers at once

Count = Annotated[int, Field(ge=0, le=1_000_000_000)]
People = Annotated[int, Field(ge=1, le=1_000_000_000)]
Money = Annotated[float, Field(ge=0, le=1e11, allow_inf_nan=False)]
Pct = Annotated[float, Field(ge=0, le=100, allow_inf_nan=False)]
Name = Annotated[str, Field(min_length=1, max_length=80)]


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class Economics(Strict):
    order_value: Annotated[float, Field(gt=0, le=1e6, allow_inf_nan=False)]
    product_cost_pct: Pct
    payment_fee_pct: Pct
    shipping_cost: Money

    @property
    def order_margin(self) -> float:
        kept = 1 - (self.product_cost_pct + self.payment_fee_pct) / 100
        return self.order_value * kept - self.shipping_cost

    @model_validator(mode="after")
    def orders_must_earn(self):
        if self.order_margin <= 0:
            raise ValueError("At these costs an order earns nothing, so no pilot that brings orders can pay")
        return self


class Limits(Strict):
    build_weeks: Annotated[float, Field(ge=0, le=1000, allow_inf_nan=False)]
    cash: Money
    rollouts_per_team: Annotated[int, Field(ge=0, le=50)]
    sureness: Literal["95", "80", "middle"] = "95"


class Arm(Strict):
    units: People
    successes: Count
    giveaways: Money = 0

    @model_validator(mode="after")
    def fits(self):
        if self.successes > self.units:
            raise ValueError("more successes than people in the group")
        return self


class Safety(Strict):
    name: Name
    checked: People
    bad: Count
    limit_pct: Annotated[float, Field(gt=0, lt=100, allow_inf_nan=False)]

    @model_validator(mode="after")
    def fits(self):
        if self.bad > self.checked:
            raise ValueError("more bad results than results checked")
        return self


class Pilot(Strict):
    id: Annotated[str, Field(min_length=1, max_length=60, pattern=r"^[a-z0-9-]+$")]
    name: Name
    team: Name
    unit_name: Annotated[str, Field(max_length=80)] = "people"
    success_name: Annotated[str, Field(max_length=80)] = "successes"
    claim: Money = 0
    claim_basis: Annotated[str, Field(max_length=300)] = ""
    comparison: Literal["random", "before", "none"]
    ai: Arm
    control: Arm | None = None
    annual_units: People
    value_kind: Literal["orders", "hours"]
    orders_per_success: Annotated[float, Field(gt=0, le=1000, allow_inf_nan=False)] | None = None
    minutes_per_success: Annotated[float, Field(ge=0, le=10_000, allow_inf_nan=False)] = 0
    hourly_cost: Annotated[float, Field(ge=0, le=10_000, allow_inf_nan=False)] = 0
    budget_cut: Money = 0
    run_cost: Money = 0
    setup_cost: Money = 0
    build_weeks: Annotated[float, Field(ge=0, le=51, allow_inf_nan=False)] = 0
    safety: Safety | None = None
    takes_from: str | None = None

    @field_validator("takes_from")
    @classmethod
    def blank_is_none(cls, v):
        return v or None

    @model_validator(mode="after")
    def complete(self):
        if self.comparison == "random" and self.control is None:
            raise ValueError("a random split needs the numbers of the group without the tool")
        if self.value_kind == "hours" and (self.minutes_per_success <= 0 or self.hourly_cost <= 0):
            raise ValueError("a time saving needs minutes per success and an hourly cost above 0")
        return self


class ReviewRequest(Strict):
    economics: Economics
    limits: Limits
    pilots: Annotated[list[Pilot], Field(max_length=MAX_PILOTS)]
