from datetime import date
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

WEEKS = 13

Role = Literal["data_engineer", "ai_engineer", "analyst", "privacy"]
ROLES: tuple[Role, ...] = ("data_engineer", "ai_engineer", "analyst", "privacy")
ROLE_NAMES = {"data_engineer": "data engineer", "ai_engineer": "AI engineer",
              "analyst": "clinical analyst", "privacy": "privacy reviewer"}

Purpose = Literal["quality_improvement", "utilization_review", "external_quality_review", "program_evaluation",
                  "public_reporting", "payment_integrity", "research", "internal_operations"]
PURPOSE_NAMES = {"quality_improvement": "quality improvement", "utilization_review": "utilization review",
                 "external_quality_review": "external quality review", "program_evaluation": "program evaluation",
                 "public_reporting": "public reporting", "payment_integrity": "payment integrity",
                 "research": "research", "internal_operations": "internal operations"}

Answer = Literal["yes", "ask", "no", "silent"]
Rule = Literal["purpose", "train", "outside", "abroad", "link", "review", "cell", "ends"]

Id = Annotated[str, Field(min_length=1, max_length=40, pattern=r"^[a-z0-9_-]+$")]
Name = Annotated[str, Field(min_length=1, max_length=90)]
Weeks = Annotated[float, Field(ge=0, le=60, allow_inf_nan=False)]
Money = Annotated[int, Field(ge=0, le=100_000)]
Effort = dict[Role, Weeks]


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Terms(Strict):
    """What one agreement allows. None or "silent" means the text does not say."""
    purposes: list[Purpose] | None = None
    train: Answer = "silent"
    outside: Answer = "silent"
    abroad: Answer = "silent"
    link: Answer = "silent"
    human_review: bool | None = None
    smallest_cell: int | None = Field(default=None, ge=1, le=1000)
    ends: date | None = None
    notice_days: int | None = Field(default=None, ge=0, le=365)


TERM_KEYS = tuple(Terms.model_fields)


class Agreement(Strict):
    id: Id
    name: Name
    owner: Name
    person_level: bool = True
    text: str = Field(default="", max_length=60_000)
    terms: Terms = Terms()
    quotes: dict[str, Annotated[str, Field(max_length=1500)]] = Field(default={}, max_length=12)
    confirm: list[str] = Field(default=[], max_length=12)


class Table(Strict):
    id: Id
    name: Name
    agreements: list[Id] = Field(default=[], max_length=10)
    tables: list[Id] = Field(default=[], max_length=10)
    build_weeks: Weeks = 0


class Uses(Strict):
    table: Id
    share_lost: int | None = Field(default=None, ge=0, le=100)


class Work(Strict):
    id: Id
    name: Name
    purpose: Purpose
    uses: list[Uses] = Field(min_length=1, max_length=10)
    method: Literal["train", "prompt", "rules"]
    host: Literal["own", "vendor_us", "vendor_abroad"] = "own"
    human_review: bool = True
    smallest_cell: int | None = Field(default=None, ge=1, le=1000)
    effort: Effort
    value_k: Money
    penalty_k: Money = 0
    due_week: int = Field(default=WEEKS, ge=1, le=WEEKS)
    running: bool = False
    pinned: bool = False
    changes: list[Annotated[str, Field(max_length=200)]] = Field(default=[], max_length=12)

    @property
    def worth(self) -> int:
        return self.value_k + self.penalty_k


class Away(Strict):
    role: Role
    from_week: int = Field(ge=1, le=WEEKS)
    to_week: int = Field(ge=1, le=WEEKS)
    people: float = Field(gt=0, le=50, allow_inf_nan=False)
    why: str = Field(default="", max_length=80)


class Staffing(Strict):
    people: float = Field(ge=0, le=50, allow_inf_nan=False)
    run: float = Field(default=0, ge=0, le=50, allow_inf_nan=False)


class Assumptions(Strict):
    """Planning figures the director sets, not facts the tool knows."""
    own_model_ai_weeks: Weeks = 2
    own_model_data_weeks: Weeks = 1
    review_analyst_weeks: Weeks = 1
    rules_value_lost: int = Field(default=35, ge=0, le=100)


class Reply(Strict):
    work: Id
    agreement: Id
    rule: Rule
    answer: Literal["granted", "refused"]


class Portfolio(Strict):
    start: Annotated[date, Field(ge=date(2000, 1, 1), le=date(2100, 1, 1))]
    team: dict[Role, Staffing]
    away: list[Away] = Field(default=[], max_length=20)
    agreements: list[Agreement] = Field(max_length=20)
    tables: list[Table] = Field(max_length=40)
    works: list[Work] = Field(max_length=12)
    replies: list[Reply] = Field(default=[], max_length=200)
    assumptions: Assumptions = Assumptions()

    @model_validator(mode="after")
    def consistent(self):
        for what, rows in (("agreement", self.agreements), ("table", self.tables), ("piece of work", self.works)):
            ids = [r.id for r in rows]
            twice = {i for i in ids if ids.count(i) > 1}
            if twice:
                raise ValueError(f"Two entries of kind {what} share the id {min(twice)}")
        agreements, tables = {a.id for a in self.agreements}, {t.id: t for t in self.tables}
        for t in self.tables:
            for a in t.agreements:
                if a not in agreements:
                    raise ValueError(f"Table {t.id} names an unknown agreement: {a}")
            for u in t.tables:
                if u not in tables:
                    raise ValueError(f"Table {t.id} is built from an unknown table: {u}")
            if not t.agreements and not t.tables:
                raise ValueError(f"Table {t.id} has no source: name an agreement or another table")
        for w in self.works:
            for u in w.uses:
                if u.table not in tables:
                    raise ValueError(f"{w.name} uses an unknown table: {u.table}")
            if len({u.table for u in w.uses}) < len(w.uses):
                raise ValueError(f"{w.name} names the same table twice")
        done: set[str] = set()

        def walk(t: str, path: tuple[str, ...]):
            if t in path:
                raise ValueError(f"Tables are built from each other in a circle: {' > '.join((*path, t))}")
            if t not in done:
                for u in tables[t].tables:
                    walk(u, (*path, t))
                done.add(t)
        for t in tables:
            walk(t, ())
        return self
