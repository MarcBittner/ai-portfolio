from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

MAX_SOW = 12_000


class Step(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)
    id: str = Field(min_length=1, max_length=30, pattern=r"^[A-Za-z0-9_-]+$")
    name: str = Field(min_length=3, max_length=80)
    volume: int = Field(ge=0, le=1_000_000, description="cases a month")
    minutes: float = Field(ge=0, le=600, description="minutes of manual work per case today")
    consequence: Literal["reversible", "costly", "irreversible"]
    access: Literal["api", "export", "screen", "none"]
    labelled: int = Field(ge=0, le=1_000_000, description="cases with a known right answer")
    spike_accuracy: float = Field(ge=0, le=1, description="share correct in the prototype")
    keywords: list[str] = Field(default_factory=list, max_length=12)


class Deal(BaseModel):
    title: str = Field(min_length=1, max_length=120)
    fee: float = Field(ge=0, le=100_000_000)
    team: float = Field(ge=0.5, le=50)
    day_cost: float = Field(gt=0, le=10_000)
    margin: float = Field(default=0.35, ge=0, le=0.9)
    hourly_rate: float = Field(default=55, ge=0, le=1000, description="client's loaded cost per hour")
    contract: Literal["fixed", "split"] = "fixed"
    sow: str = Field(max_length=MAX_SOW)
    steps: list[Step] = Field(min_length=1, max_length=12)

    @model_validator(mode="after")
    def unique_ids(self):
        if len({s.id for s in self.steps}) != len(self.steps):
            raise ValueError("has two steps with the same id")
        return self
