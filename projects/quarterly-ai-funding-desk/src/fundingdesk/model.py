"""What the desk knows about an ask, and what it refuses to accept."""
from datetime import date
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, field_validator, model_validator

MAX_ASKS = 16  # every combination is tried: 65,536 at most
Id = Annotated[str, StringConstraints(strip_whitespace=True, pattern=r"^[A-Za-z0-9][A-Za-z0-9_-]{0,11}$")]
Text = Annotated[str, StringConstraints(strip_whitespace=True, max_length=80)]
Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=60)]
Money = Annotated[float, Field(ge=0, le=1e9, allow_inf_nan=False)]
Pct = Annotated[float, Field(ge=0, le=100, allow_inf_nan=False)]
Days = Annotated[int, Field(ge=0, le=5000)]
RESOURCES = ("security", "data", "ai", "legal", "funds")


class SheetError(ValueError):
    def __init__(self, problems: list[str]):
        super().__init__("; ".join(problems))
        self.problems = problems


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Ask(Strict):
    id: Id
    name: Name
    pillar: Text = "AI"
    sponsor: Text = ""
    owner: Text = ""
    stage: Literal["idea", "pilot", "live"]
    evidence: Literal["measured", "no_baseline", "estimate"]
    process: Text = ""
    capability: Text = ""
    saving_pct: Pct = 0
    adoption_pct: Pct = 0
    cash_pct: Pct = 0
    other_cash: Money = 0
    cash_source: Text = ""
    claimed: Money = 0
    run_cost: Money = 0
    cost: Money = 0
    security: Days = 0
    data: Days = 0
    ai: Days = 0
    legal: Days = 0
    needs: list[Id] = Field(default=[], max_length=MAX_ASKS)
    must_do: Text = ""
    exit_date: date | None = None

    @model_validator(mode="after")
    def an_idea_has_no_measurement(self):
        if self.stage == "idea" and self.evidence != "estimate":
            raise ValueError("an idea has not run yet, so its evidence can only be estimate")
        return self


class Process(Strict):
    name: Name
    hours: Annotated[float, Field(ge=0, le=1e8, allow_inf_nan=False)]
    rate: Annotated[float, Field(ge=0, le=10_000, allow_inf_nan=False)]


class Capacity(Strict):
    security: Days
    data: Days
    ai: Days
    legal: Days
    funds: Money


class Policy(Strict):
    no_baseline: Pct = 50
    estimate: Pct = 25
    freed_time: Pct = 0


def one_agenda(asks: list[Ask], processes: list[Process]) -> None:
    ids = [a.id for a in asks]
    names = [p.name for p in processes]
    problems = [f"id {i} is used twice" for i in sorted({i for i in ids if ids.count(i) > 1})]
    problems += [f"process {n} is listed twice" for n in sorted({n for n in names if names.count(n) > 1})]
    for a in asks:
        problems += [f"{a.id} needs {n}, which is not on the agenda" for n in a.needs if n not in ids]
        if a.id in a.needs:
            problems.append(f"{a.id} needs itself")
        if a.process and a.process not in names:
            problems.append(f"{a.id} works on {a.process}, but its process_hours and process_rate are missing")
    if problems:
        raise SheetError(problems)


class Agenda(Strict):
    asks: list[Ask] = Field(min_length=1, max_length=MAX_ASKS)
    processes: list[Process] = Field(default=[], max_length=MAX_ASKS)
    capacity: Capacity
    policy: Policy = Policy()
    force: list[Id] = Field(default=[], max_length=MAX_ASKS)
    out: list[Id] = Field(default=[], max_length=MAX_ASKS)

    @field_validator("force", "out")
    @classmethod
    def once(cls, v):
        return sorted(set(v))

    @model_validator(mode="after")
    def consistent(self):
        one_agenda(self.asks, self.processes)
        ids = {a.id: a for a in self.asks}
        problems = [f"{i} is not on the agenda" for i in [*self.force, *self.out] if i not in ids]
        problems += [f"{i} cannot be both put in and kept out" for i in self.force if i in self.out]
        problems += [f"{i} is a must-do ({ids[i].must_do}) and cannot be kept out" for i in self.out
                     if i in ids and ids[i].must_do]
        if problems:
            raise SheetError(problems)
        return self


class Recorded(Strict):
    inputs: Agenda
    decisions: dict[Id, Literal["fund", "hold", "merge", "stop"]] = Field(max_length=MAX_ASKS)


class Inputs(Agenda):
    recorded: Recorded | None = None
