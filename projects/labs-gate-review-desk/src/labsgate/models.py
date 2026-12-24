from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

SKILLS = ("agent", "integration", "validation", "platform")
HUBS = ("east", "west")
WEEKS = 12
MAX_BETS = 14
STANDARDS = ("Tracing", "Rollback", "Guardrail tests", "Access review")

Skill = Literal["agent", "integration", "validation", "platform"]
Name = Annotated[str, Field(min_length=1, max_length=60)]


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True, allow_inf_nan=False)


class Bet(Strict):
    id: Annotated[str, Field(pattern=r"^[A-Za-z0-9_-]{1,24}$")]
    name: Name
    function: Name
    stage: Literal["labs", "product"]
    hub: Literal["east", "west"]
    asks: Literal["continue", "transfer", "scale"]
    bar: Annotated[float, Field(ge=1, le=99)]
    claimed: Annotated[float, Field(ge=0, le=100)]
    owner: Annotated[str, Field(max_length=60)] = ""
    value_per_case: Annotated[float, Field(ge=0, le=1e6)]
    cases_per_year: Annotated[float, Field(ge=0, le=1e8)]
    invoice: Annotated[float, Field(ge=0, le=1e8)] = 0
    invited: Annotated[int, Field(ge=1, le=100_000)]
    squad_logins: Annotated[list[Annotated[str, Field(max_length=40)]], Field(max_length=20)] = []
    missing: Annotated[list[Literal[STANDARDS]], Field(max_length=len(STANDARDS))] = []
    extension_used: bool = False
    in_region_only: bool = False
    squad: dict[Skill, Annotated[int, Field(ge=0, le=20)]] = {}
    needs: dict[Skill, Annotated[float, Field(ge=0, le=500)]] = {}

    @field_validator("squad", "needs")
    @classmethod
    def every_skill(cls, v):
        return {s: v.get(s, 0) for s in SKILLS}


Bench = dict[Skill, Annotated[int, Field(ge=0, le=50)]]


class Hub(Strict):
    east: Bench
    west: Bench

    @field_validator("east", "west")
    @classmethod
    def every_skill(cls, v):
        return {s: v.get(s, 0) for s in SKILLS}


class Rules(Strict):
    extension_weeks: Annotated[int, Field(ge=1, le=WEEKS)] = 4
    gateway_pct: Annotated[float, Field(ge=0, le=100)] = 95
    min_people: Annotated[int, Field(ge=1, le=1000)] = 5
    top_share_pct: Annotated[float, Field(ge=1, le=100)] = 50
    handover_pct: Annotated[float, Field(ge=0, le=200)] = 25


class Review(Strict):
    bets: Annotated[list[Bet], Field(max_length=MAX_BETS)]
    log: Annotated[str, Field(max_length=1_000_000)]
    hubs: Hub
    rules: Rules = Rules()
    calls: dict[str, Literal["stop", "continue", "go"]] = {}

    @model_validator(mode="after")
    def ids_differ(self):
        ids = [b.id for b in self.bets]
        if len(set(ids)) != len(ids):
            raise ValueError("Two bets have the same id")
        return self
