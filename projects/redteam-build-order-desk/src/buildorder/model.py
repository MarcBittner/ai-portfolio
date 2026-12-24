from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

Stage = Literal["attack", "run", "grade", "write"]
STAGES: tuple[Stage, ...] = ("attack", "run", "grade", "write")
Domain = Literal["misuse", "cyber", "biology", "autonomy"]
Id = Annotated[str, Field(pattern=r"^[a-z0-9][a-z0-9-]{0,29}$")]
Name = Annotated[str, Field(min_length=1, max_length=70)]
PoolHours = Annotated[float, Field(ge=0, le=100_000)]
PerScenario = Annotated[float, Field(gt=0, le=1000)]


class Base(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)


class Pool(Base):
    who: Name
    hours: PoolHours


class Pools(Base):
    attack: Pool
    run: Pool
    grade: Pool
    write: Pool


class PerStage(Base):
    attack: PerScenario
    run: PerScenario
    grade: PerScenario
    write: PerScenario


class Engineers(Base):
    from_week: int = Field(ge=1, le=20)
    count: int = Field(ge=0, le=20)


class Engagement(Base):
    id: Id
    name: Name
    domain: Domain
    scope: int = Field(ge=1, le=10_000)
    start: int = Field(default=1, ge=1, le=20)
    due: int = Field(ge=1, le=20)
    must: bool = False
    requires: list[Id] = Field(default_factory=list, max_length=8)
    hours: PerStage


class Evidence(Base):
    severe_checked: int = Field(ge=0, le=5000)
    missed: int = Field(ge=0, le=5000)
    bar: float = Field(ge=0.005, le=0.5)
    hours_per_case: float = Field(gt=0, le=100)

    @model_validator(mode="after")
    def fits(self):
        if self.missed > self.severe_checked:
            raise ValueError("missed cannot be more than the severe cases checked")
        return self


class Build(Base):
    id: Id
    name: Name
    asked_by: str = Field(default="", max_length=70)
    stage: Stage | None = None
    cut: float = Field(default=0, ge=0, le=0.95)
    domains: list[Domain] = Field(default_factory=list, max_length=4)
    effort: float = Field(gt=0, le=200)
    crew: int = Field(ge=1, le=20)
    needs: list[Id] = Field(default_factory=list, max_length=8)
    drain: dict[Stage, PoolHours] = Field(default_factory=dict)
    evidence: Evidence | None = None


class Plan(Base):
    weeks: int = Field(ge=2, le=20)
    pools: Pools
    engineers: list[Engineers] = Field(min_length=1, max_length=10)
    engagements: list[Engagement] = Field(min_length=1, max_length=8)
    builds: list[Build] = Field(max_length=8)

    @model_validator(mode="after")
    def consistent(self):
        for kind, rows in (("engagement", self.engagements), ("build", self.builds)):
            ids = [r.id for r in rows]
            for i in ids:
                if ids.count(i) > 1:
                    raise ValueError(f"{kind} id {i} is used twice")
        known = {b.id: b for b in self.builds}
        for e in self.engagements:
            if e.due > self.weeks or e.due < e.start:
                raise ValueError(f"{e.name}: the due week must lie between {e.start} and {self.weeks}")
        for owner, refs in [(e.id, e.requires) for e in self.engagements] + [(b.id, b.needs) for b in self.builds]:
            for r in refs:
                if r not in known:
                    raise ValueError(f"{owner} refers to build {r}, which is not in the plan")
        settled: set[str] = set()
        while len(settled) < len(known):
            free = {i for i, b in known.items() if i not in settled and set(b.needs) <= settled}
            if not free:
                raise ValueError("builds need each other in a circle: " + ", ".join(sorted(set(known) - settled)))
            settled |= free
        return self
