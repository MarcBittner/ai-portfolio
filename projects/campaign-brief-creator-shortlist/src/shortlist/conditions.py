"""The plain conditions a brief is turned into. The same object comes from a model, the rules or the visitor."""

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from .content import NICHES, RIVAL
from .data import COUNTRIES

TOPICS = list(NICHES)
RIVALS = list(RIVAL.values())
LEAVE_OUT = ["alcohol", "gambling", "diet products"]
MAX_BRIEF = 1500
MAX_LOOKING = 250


class Conditions(BaseModel):
    model_config = ConfigDict(extra="forbid")

    country: Literal["US", "GB", "CA", "AU", "DE"] | None = None
    min_share: int = Field(0, ge=0, le=90)
    topic: Literal[tuple(TOPICS)] | None = None
    max_fee: int | None = Field(None, ge=0, le=1_000_000)
    rival: Literal[tuple(RIVALS)] | None = None
    leave_out: list[Literal[tuple(LEAVE_OUT)]] = Field(default_factory=list, max_length=3)
    min_adults: int = Field(0, ge=0, le=95)
    looking_for: str = Field("", max_length=MAX_LOOKING)


__all__ = ["COUNTRIES", "Conditions", "LEAVE_OUT", "MAX_BRIEF", "MAX_LOOKING", "RIVALS", "TOPICS"]
