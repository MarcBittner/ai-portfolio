"""What a visitor can send: the pharmacy steps, the teams and the work list, with limits on every field."""
from datetime import date
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator

Id = Annotated[str, StringConstraints(pattern=r"^[A-Za-z0-9_-]{1,40}$")]
Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=60)]
Pct = Annotated[float, Field(ge=0, le=100)]
Volume = Annotated[float, Field(ge=0, le=5_000_000)]
Money = Annotated[float, Field(ge=0, le=50_000_000)]
Weeks = Annotated[int, Field(ge=0, le=26)]


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)


class Step(Strict):
    id: Id
    name: Name
    limit: Annotated[float, Field(ge=1, le=5_000_000)]
    share_pct: Pct = 100


class Team(Strict):
    id: Id
    name: Name
    engineers: Annotated[float, Field(ge=0, le=500)]
    upkeep_pct: Pct


class Item(Strict):
    id: Id
    name: Name
    kind: Literal["launch", "fix", "legal"]
    effort: dict[Id, Annotated[float, Field(ge=0, le=5000)]] = {}
    max_people: Annotated[float, Field(ge=1, le=100)] = 8
    test_weeks: Weeks = 0
    after: Annotated[list[Id], Field(max_length=5)] = []
    due: date | None = None
    volume: Volume = 0
    ramp_weeks: Annotated[int, Field(ge=1, le=26)] = 1
    margin: Annotated[float, Field(ge=-1000, le=1000)] = 0
    delay_cost: Money = 0
    shares: dict[Id, Pct] = {}
    small_start: bool = False
    step: Id | None = None
    gain: Volume = 0
    upkeep_team: Id | None = None
    upkeep_cut: Pct = 0
    tested_pct: Annotated[float, Field(ge=0, le=200)] | None = None


class Scenario(Strict):
    start: date
    weekly_volume: Annotated[float, Field(ge=1, le=5_000_000)]
    growth_pct: Annotated[float, Field(ge=-10, le=10)]
    reserve_pct: Annotated[float, Field(ge=0, le=50)]
    untested_pct: Pct
    late_cost: Annotated[float, Field(ge=0, le=1000)]
    steps: Annotated[list[Step], Field(min_length=1, max_length=8)]
    teams: Annotated[list[Team], Field(min_length=1, max_length=10)]
    items: Annotated[list[Item], Field(min_length=1, max_length=20)]

    @model_validator(mode="after")
    def references(self):
        for label, rows in (("steps", self.steps), ("teams", self.teams), ("items", self.items)):
            if len({r.id for r in rows}) != len(rows):
                raise ValueError(f"two {label} share one id")
            names = [r.name.lower() for r in rows]
            twice = next((r.name for r in rows if names.count(r.name.lower()) > 1), None)
            if twice:
                raise ValueError(f'"{twice}" is in the list twice; give each its own name')
        if self.start.year < 2000 or self.start.year > 2100 or self.start.weekday() != 0:
            raise ValueError("the plan must start on a Monday between 2000 and 2100")
        steps, teams = {s.id for s in self.steps}, {t.id for t in self.teams}
        items = {i.id: i for i in self.items}
        for i in self.items:
            if i.kind != "fix" and i.due is None:
                raise ValueError(f'"{i.name}" needs a date')
            if set(i.effort) - teams or (i.upkeep_team and i.upkeep_team not in teams):
                raise ValueError(f'"{i.name}" names a team that is not in the list')
            if set(i.shares) - steps or (i.step and i.step not in steps):
                raise ValueError(f'"{i.name}" names a step that is not in the list')
            if set(i.after) - set(items):
                raise ValueError(f'"{i.name}" waits for work that is not in the list')
        done: set[str] = set()
        while len(done) < len(items):
            free = {k for k, i in items.items() if k not in done and set(i.after) <= done}
            if not free:
                stuck = next(i.name for k, i in items.items() if k not in done)
                raise ValueError(f'"{stuck}" waits for itself through other work')
            done |= free
        return self
