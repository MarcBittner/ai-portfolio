from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

DEPARTMENTS = ["Clinical", "HR", "Legal", "Operations", "IT", "Data and Reporting", "Sales", "Growth", "RFPs",
               "Finance"]
Minutes = Annotated[float, Field(ge=0, le=10_000, allow_inf_nan=False)]
Hours = Annotated[int, Field(ge=0, le=2_000)]
Text = Annotated[str, Field(max_length=600)]
Id = Annotated[str, Field(min_length=1, max_length=60)]
Title = Annotated[str, Field(min_length=1, max_length=120)]
Department = Annotated[str, Field(min_length=1, max_length=40)]


class Model(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Approval(Model):
    decision: Literal["approved", "returned"]
    facts: Annotated[str, Field(max_length=64)]
    note: Text = ""


class Request(Model):
    kind: Literal["request"] = "request"
    id: Id
    title: Title
    department: Department
    problem: Text = ""
    instead: Text = ""
    chased: Annotated[int, Field(ge=0, le=99)] = 0
    volume: Annotated[int, Field(ge=0, le=1_000_000)] | None = None
    minutes_now: Minutes | None = None
    minutes_ai: Minutes | None = None
    minutes_check: Minutes | None = None
    redo_share: Annotated[float, Field(ge=0, le=1, allow_inf_nan=False)] | None = None
    minutes_redo: Minutes | None = None
    build_hours: Hours | None = None
    run_hours: Hours | None = None
    data: Literal["none", "confidential", "phi"] | None = None
    tool: Literal["general", "approved"] | None = None
    goes_outside: bool | None = None
    fixed_rule: bool | None = None
    decides_alone: bool | None = None
    force: bool = False
    sent: bool = False
    approvals: dict[Annotated[str, Field(max_length=60)], Approval] = Field(default_factory=dict, max_length=4)


class LogRow(Model):
    when: Literal["before", "with_ai"]
    draft: Minutes
    check: Minutes = 0
    redo: Minutes = 0
    slipped: bool = False
    exposed: bool = False


class Pilot(Model):
    kind: Literal["pilot"] = "pilot"
    id: Id
    title: Title
    department: Department
    problem: Text = ""
    instead: Text = ""
    chased: Annotated[int, Field(ge=0, le=99)] = 0
    volume: Annotated[int, Field(ge=0, le=1_000_000)]
    bar_minutes: Minutes
    support_hours: Hours
    rollout_hours: Hours
    goes_outside: bool = False
    keep: bool = False
    log: Annotated[list[LogRow], Field(max_length=2_000)] = []


Item = Annotated[Request | Pilot, Field(discriminator="kind")]


class Entry(Model):
    decision: Literal["Approved", "Declined", "Retired"]
    title: Title
    department: Department
    reason: Annotated[str, Field(max_length=1_200)]
    item: Item


class Portfolio(Model):
    hours: Hours = 160
    focus: Annotated[str, Field(max_length=40)] = ""
    items: Annotated[list[Item], Field(max_length=60)] = []
    record: Annotated[list[Entry], Field(max_length=200)] = []

    @model_validator(mode="after")
    def ids_are_unique(self):
        if len({i.id for i in self.items}) != len(self.items):
            raise ValueError("Two items have the same id")
        return self


class Question(BaseModel):
    field: str
    text: str


class Step(BaseModel):
    ok: bool | None
    text: str


class Verdict(BaseModel):
    advice: str
    reason: str
    steps: list[Step] = []
    questions: list[Question] = []
    claimed_hours: float | None = None
    net_hours: float | None = None
    net_minutes: float | None = None
    bar_minutes: float | None = None
    check_must_be: float | None = None
    payback_months: float | None = None
    committees: list[str] = []
    before: float | None = None
    draft: float | None = None
    check: float | None = None
    redo: float | None = None
    saving: float | None = None
    low: float | None = None
    high: float | None = None
    claimed_minutes: float | None = None
    n_before: int = 0
    n_ai: int = 0
    slips_before: int = 0
    slips_ai: int = 0


class Result(BaseModel):
    call: str
    why: str
    team_hours: int = 0
    hours_if_yes: int = 0
    verdict: Verdict
    status: str = ""
    waiting_for: list[str] = []
    void: bool = False
    can_send: bool = False
    can_start: bool = False
    can_close: str = ""
    reply: str = ""


class Loudest(BaseModel):
    ids: list[str] = []
    net_hours: float = 0
    exposes: list[str] = []


class Plan(BaseModel):
    items: dict[str, Result] = {}
    hours: int
    used: int = 0
    free: int = 0
    freed: int = 0
    net_hours: float = 0
    loudest: Loudest = Loudest()
    override_cost: float = 0
    override_loses: list[str] = []
