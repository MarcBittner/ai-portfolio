from datetime import date
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

Key = Annotated[str, Field(pattern=r"^[a-z][a-z0-9-]{0,23}$")]
Name = Annotated[str, Field(min_length=1, max_length=80)]
Number = Annotated[float, Field(ge=0, le=1_000_000, allow_inf_nan=False)]
RegimeId = Literal["soc2", "iso", "fedramp", "cmmc"]
FIRST, LAST = date(2020, 1, 1), date(2040, 12, 31)
Day = Annotated[date, Field(ge=FIRST, le=LAST)]


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Regime(Strict):
    id: RegimeId
    name: Name
    date: Day
    """The assessment, or the last day of the period for SOC 2."""
    start: Day | None = None
    """First day of the period, SOC 2 only."""


class System(Strict):
    id: Key
    name: Name
    owner: Name
    scope: list[RegimeId]
    core: list[RegimeId] = []
    """Audits that exist because of this system, so it cannot be taken out of them."""


class Test(Strict):
    """What one audit wants from a control. The window is months between tests for SOC 2, days of freshness for others."""
    ref: Annotated[str, Field(min_length=1, max_length=40)]
    limit: Number
    window: Annotated[int, Field(ge=1, le=730)]


class Control(Strict):
    id: Key
    name: Name
    measure: Name
    unit: Annotated[str, Field(max_length=12)]
    more_is_better: bool
    systems: Annotated[list[Key], Field(min_length=1, max_length=12)]
    tests: dict[RegimeId, Test]
    fix_days: Annotated[int, Field(ge=0, le=730)]
    grows_daily: bool = False
    """The figure only rises by a day each day, as with kept logs: work cannot speed it up."""
    hours: Annotated[float, Field(ge=0, le=200, allow_inf_nan=False)]
    risk: Literal["high", "moderate", "low"]
    points: Annotated[int, Field(ge=0, le=5)] = 0
    plan_exempt: bool = False
    """May wait on a CMMC plan of action although it costs more than one point."""


class Evidence(Strict):
    control: Key
    system: Key
    date: Day
    value: Number


class Book(Strict):
    as_of: Day
    regimes: Annotated[list[Regime], Field(min_length=4, max_length=4)]
    systems: Annotated[list[System], Field(min_length=1, max_length=12)]
    controls: Annotated[list[Control], Field(min_length=1, max_length=40)]
    evidence: Annotated[list[Evidence], Field(max_length=3000)]
    points_lost_elsewhere: Annotated[int, Field(ge=0, le=110)] = 0

    @model_validator(mode="after")
    def percentages(self):
        percent = {c.id: c.name for c in self.controls if c.unit == "%"}
        for c in self.controls:
            if c.unit == "%" and any(t.limit > 100 for t in c.tests.values()):
                raise ValueError(f"control {c.id}: a percentage limit cannot be over 100")
        for e in self.evidence:
            if e.control in percent and e.value > 100:
                raise ValueError(f"{percent[e.control]} on {e.system}, {e.date}: a percentage cannot be over 100")
        return self

    @model_validator(mode="after")
    def fits(self):
        if len({r.id for r in self.regimes}) != 4:
            raise ValueError("each of the four audits must be there once")
        for what, ids in (("system", [s.id for s in self.systems]), ("control", [c.id for c in self.controls])):
            if len(set(ids)) != len(ids):
                raise ValueError(f"a {what} id is there twice")
        systems, controls = {s.id for s in self.systems}, {c.id for c in self.controls}
        for c in self.controls:
            if set(c.systems) - systems:
                raise ValueError(f"control {c.id} names an unknown system")
            if "soc2" in c.tests and c.tests["soc2"].window > 24:
                raise ValueError(f"control {c.id}: SOC 2 tests are at most 24 months apart")
        for s in self.systems:
            if set(s.core) - set(s.scope):
                raise ValueError(f"system {s.id} is at the heart of an audit it is not in")
        for e in self.evidence:
            if e.control not in controls or e.system not in systems:
                raise ValueError(f"evidence for {e.control} on {e.system}: unknown control or system")
            if e.date > self.as_of:
                raise ValueError(f"evidence for {e.control} on {e.system} is dated after today, {self.as_of}")
        for r in self.regimes:
            if r.id == "soc2":
                if r.start is None or not 27 <= (r.date - r.start).days <= 800:
                    raise ValueError("the SOC 2 period needs a first day, one month to two years before its last")
            elif r.date < self.as_of:
                raise ValueError(f"the {r.name} date has passed")
        return self
