from __future__ import annotations

from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

Hub = Literal["West", "East"]
Skill = Literal["eng", "plat", "qual"]
HUBS: tuple[Hub, ...] = ("West", "East")
SKILLS: tuple[Skill, ...] = ("eng", "plat", "qual")

Count = Annotated[int, Field(ge=0, le=1_000_000)]
Heads = Annotated[float, Field(ge=0, le=500, multiple_of=0.5)]
Amount = Annotated[float, Field(ge=0, le=1e9, allow_inf_nan=False)]
Name = Annotated[str, Field(min_length=1, max_length=80)]


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class People(Strict):
    eng: Heads = 0
    plat: Heads = 0
    qual: Heads = 0

    def items(self) -> list[tuple[Skill, float]]:
        return [(s, getattr(self, s)) for s in SKILLS if getattr(self, s)]

    def plus(self, other: People) -> People:
        return People(**{s: getattr(self, s) + getattr(other, s) for s in SKILLS})


class Evidence(Strict):
    """What the lead's update proves. None means the update does not say it."""

    owner_signed: bool | None = None
    active_users: Count | None = None
    target_users: Count | None = None
    before: Amount | None = None
    after: Amount | None = None
    cases: Count | None = None
    on_gateway: bool | None = None


class Bet(Strict):
    id: Annotated[str, Field(min_length=1, max_length=40)]
    name: Name
    process: Annotated[str, Field(max_length=80)] = ""
    asks: Literal["continue", "transfer", "scale"]
    hub: Hub
    data: Literal["any", "West", "East"] = "any"
    benefit_k: Annotated[float, Field(gt=0, le=1e6)]
    uses_per_month: Amount = 0
    cost_per_use: Amount = 0
    metric: Annotated[str, Field(max_length=60)] = ""
    better: Literal["lower", "higher"] = "lower"
    target_pct: Annotated[float, Field(gt=0, le=1000)]
    extension_used: bool = False
    build: People
    months: Annotated[int, Field(ge=1, le=11)]
    run: People = People()
    trial: People = People(eng=1)
    needs: Annotated[list[str], Field(max_length=3)] = []
    evidence: Evidence = Evidence()
    update: Annotated[str, Field(max_length=4000)] = ""
    call: Literal["auto", "now", "stop"] = "auto"

    @model_validator(mode="after")
    def data_and_hub_agree(self) -> Bet:
        if self.data != "any" and self.data != self.hub:
            raise ValueError(f"{self.name}: its data must stay {self.data}, but its squad sits {self.hub}")
        return self


class Service(Strict):
    """A capability several bets need: built once by the platform team, or copied inside a bet."""

    id: Annotated[str, Field(min_length=1, max_length=40)]
    name: Name
    live: bool = False
    build: People
    months: Annotated[int, Field(ge=1, le=11)]
    run: People = People()
    own_build: People = People()
    own_months: Annotated[int, Field(ge=0, le=6)] = 1
    own_run: People = People()


class Team(Strict):
    have: People
    running: People = People()


class Rules(Strict):
    transfer_use_pct: Annotated[float, Field(ge=0, le=100)] = 40
    scale_use_pct: Annotated[float, Field(ge=0, le=100)] = 60
    min_cases: Annotated[int, Field(ge=1, le=100_000)] = 30
    max_cost_pct: Annotated[float, Field(ge=0, le=100)] = 20
    odds_pct: Annotated[float, Field(ge=0, le=100)] = 35


class Portfolio(Strict):
    bets: Annotated[list[Bet], Field(min_length=1, max_length=20)]
    services: Annotated[list[Service], Field(max_length=5)] = []
    teams: dict[Hub, Team]
    rules: Rules = Rules()
    hire_month: Annotated[int, Field(ge=0, le=11)] = 3

    @model_validator(mode="after")
    def references_hold(self) -> Portfolio:
        if set(self.teams) != set(HUBS):
            raise ValueError("Both hubs, West and East, need a team line")
        for kind, ids in (("bet", [b.id for b in self.bets]), ("service", [s.id for s in self.services])):
            if len(ids) != len(set(ids)):
                raise ValueError(f"Two {kind}s have the same id")
        known = {s.id for s in self.services}
        for b in self.bets:
            for n in b.needs:
                if n not in known:
                    raise ValueError(f"{b.name}: there is no shared service '{n}'")
            if len(b.needs) != len(set(b.needs)):
                raise ValueError(f"{b.name}: a shared service is named twice")
        return self

    def free(self, hub: Hub, skill: Skill, month: int = 0) -> float:
        team = self.teams[hub]
        return max(0.0, getattr(team.have, skill) - getattr(team.running, skill))
