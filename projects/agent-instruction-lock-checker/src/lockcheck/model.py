from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)


class Check(Strict):
    id: str = Field(min_length=1, max_length=12)
    text: str = Field(min_length=1, max_length=200)
    kind: Literal["only_when", "from_variable", "person_near", "goal"]
    action: str = Field(default="", max_length=80)  # for a goal, "person" means a hand-over
    condition: str = Field(default="", max_length=300)
    input: str = Field(default="", max_length=80)
    variable: str = Field(default="", max_length=80)
    steps: int = Field(default=2, ge=1, le=20)
    volume: int = Field(default=0, ge=0, le=100_000_000)


class Costs(Strict):
    person: float = Field(default=7.5, ge=0, le=10_000)
    agent: float = Field(default=2, ge=0, le=10_000)
    finished_pct: float = Field(default=60, ge=0, le=100)


class Work(Strict):
    script: str = Field(max_length=80_000)
    checks: list[Check] = Field(max_length=30)
    costs: Costs = Costs()
