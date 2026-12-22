from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

Zone = Literal["North", "West", "Coast", "South"]
Kind = Literal["hub", "gen", "load"]


class PriceParts(BaseModel):
    """$/MWh. A locational price is energy + congestion + loss; anything else is rejected."""

    model_config = ConfigDict(allow_inf_nan=False)

    lmp: float = Field(ge=-500, le=5000)
    energy: float
    congestion: float
    loss: float

    @model_validator(mode="after")
    def adds_up(self):
        total = self.energy + self.congestion + self.loss
        if abs(total - self.lmp) > 0.02:
            raise ValueError(f"price {self.lmp:.2f} does not equal energy + congestion + loss ({total:.2f})")
        return self


class Reading(PriceParts):
    node_code: str
    ts: datetime


class NodePrice(PriceParts):
    code: str
    kind: Kind
    zone: Zone
    x: float
    y: float
    day_ahead: float
    gap: float
    stale: bool


class Timing(BaseModel):
    query_ms: float
    rows_read: int


class Market(BaseModel):
    at: datetime
    nodes: list[NodePrice]
    rejected: int
    timing: Timing


class Point(PriceParts):
    ts: datetime
    day_ahead: float


class Series(BaseModel):
    code: str
    zone: Zone
    bucket_minutes: int
    points: list[Point]
    timing: Timing


class Break(BaseModel):
    code: str
    zone: Zone
    ts: datetime
    real_time: float
    day_ahead: float
    gap: float
    driver: Literal["congestion", "energy", "loss"]


class RejectedReading(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    ts: datetime
    node_code: str
    reason: str


class Published(BaseModel):
    at: datetime
    accepted: int
    rejected: list[RejectedReading]
