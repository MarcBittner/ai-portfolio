"""The manager's side of the decision: modules and their owners, the team, the roadmap and the incidents."""
from datetime import date

import yaml
from pydantic import BaseModel, ConfigDict, Field, ValidationError

from .errors import InputError


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)


class Away(Strict):
    week: int = Field(ge=1, le=52)
    engineers: float = Field(gt=0, le=50)


class Team(Strict):
    engineers: float = Field(ge=0, le=50)
    focus: float = Field(gt=0, le=1)
    away: list[Away] = Field(default=[], max_length=60)


class Module(Strict):
    owner: str = Field(default="", max_length=80)
    tables: list[str] = Field(max_length=300)
    jobs: list[str] = Field(default=[], max_length=100)


class RoadmapItem(Strict):
    name: str = Field(min_length=1, max_length=80)
    weeks: float = Field(gt=0, le=200)
    people: float = Field(default=1, gt=0, le=50)
    due: int = Field(ge=1, le=52)
    fixed: bool = False


class Incident(Strict):
    changed: str
    broke: str
    days: float = Field(ge=0, le=1000)
    what: str = Field(default="", max_length=160)


class Rates(Strict):
    """Engineer-weeks, except batch_from (reads in one request) and people (engineers on the cut)."""
    move_module: float = Field(default=2, ge=0, le=50)
    call: float = Field(default=0.5, ge=0, le=50)
    retry: float = Field(default=0.5, ge=0, le=50)
    outbox: float = Field(default=1.5, ge=0, le=50)
    reserve: float = Field(default=3, ge=0, le=50)
    command: float = Field(default=0.5, ge=0, le=50)
    read: float = Field(default=0.25, ge=0, le=50)
    batch: float = Field(default=0.5, ge=0, le=50)
    join: float = Field(default=1, ge=0, le=50)
    run_service: float = Field(default=0.5, ge=0, le=50)
    batch_from: int = Field(default=5, ge=2, le=1000)
    people: float = Field(default=2, gt=0, le=50)


class Plan(Strict):
    starts_on: date
    horizon_weeks: int = Field(default=12, ge=1, le=52)
    team: Team
    modules: dict[str, Module] = Field(min_length=2, max_length=40)
    roadmap: list[RoadmapItem] = Field(default=[], max_length=40)
    incidents: list[Incident] = Field(default=[], max_length=300)
    rates: Rates = Rates()

    def owner_of(self) -> dict[str, str]:
        return {t.lower().removeprefix("public."): name for name, m in self.modules.items() for t in m.tables}


class Loader(yaml.SafeLoader):
    def compose_node(self, parent, index):
        # An alias can blow a short file up to gigabytes, and a plan has no use for one.
        if self.check_event(yaml.events.AliasEvent):
            raise InputError("plan", f"Line {self.peek_event().start_mark.line + 1}: YAML aliases are not accepted.")
        return super().compose_node(parent, index)


def parse_plan(text: str) -> Plan:
    try:
        data = yaml.load(text, Loader)
    except yaml.YAMLError as e:
        mark = getattr(e, "problem_mark", None)
        raise InputError("plan", f"Line {mark.line + 1}: " * bool(mark) + str(getattr(e, "problem", None) or e)) from e
    except (ValueError, RecursionError) as e:
        if isinstance(e, InputError):
            raise
        raise InputError("plan", f"Not readable as YAML: {type(e).__name__}.") from e
    if not isinstance(data, dict):
        raise InputError("plan", "The plan must be YAML with starts_on, team, modules and roadmap.")
    try:
        plan = Plan.model_validate(data)
    except ValidationError as e:
        first = e.errors()[0]
        raise InputError("plan", f"{'.'.join(str(p) for p in first['loc'])}: {first['msg']}") from e
    seen: dict[str, str] = {}
    for name, module in plan.modules.items():
        for t in module.tables:
            key = t.lower().removeprefix("public.")
            if key in seen:
                raise InputError("plan", f"Table {t} is claimed by both {seen[key]} and {name}. Give it one owner.")
            seen[key] = name
    names = [i.name for i in plan.roadmap]
    for n in names:
        if names.count(n) > 1:
            raise InputError("plan", f"Two roadmap items are called {n}.")
    for i in plan.incidents:
        for side in (i.changed, i.broke):
            if side not in plan.modules:
                raise InputError("plan", f"An incident names the module {side}, which is not in the module list.")
    return plan
