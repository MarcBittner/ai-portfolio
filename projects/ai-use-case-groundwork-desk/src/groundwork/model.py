"""The workbook a visitor edits. It travels with every request, so the server keeps nothing."""
from typing import Literal

from pydantic import BaseModel, Field

Use = Literal["report", "run", "train", "hosted"]
Status = Literal["allowed", "approval", "not_mentioned", "prohibited"]
USES: dict[str, str] = {
    "report": "Reports and dashboards",
    "run": "Run a model on it",
    "train": "Train a model on it",
    "hosted": "Send it to a hosted model or vendor",
}
TO_USE = {"report": "report on it", "run": "run a model on it", "train": "train a model on it",
          "hosted": "send it to a hosted model or vendor"}
YEAR = 52
MAX_REQUESTS, MAX_GROUNDWORK = 12, 40


class Role(BaseModel):
    role: str = Field(min_length=1, max_length=60)
    people: int = Field(ge=0, le=12)
    weekly_cost: int = Field(default=0, ge=0, le=100_000)


class Groundwork(BaseModel):
    id: str = Field(min_length=1, max_length=20)
    name: str = Field(min_length=1, max_length=120)
    role: str
    weeks: int = Field(ge=1, le=YEAR)
    after: list[str] = []
    in_progress: bool = False
    keep: bool = False


class DataNeed(BaseModel):
    agreement: str
    use: Use


class Step(BaseModel):
    role: str
    weeks: int = Field(ge=1, le=YEAR)


class Request(BaseModel):
    id: str = Field(min_length=1, max_length=20)
    name: str = Field(min_length=1, max_length=120)
    sponsor: str = Field(default="", max_length=80)
    monthly_value: int = Field(ge=0, le=100_000_000)
    contract_value: int = Field(default=0, ge=0, le=1_000_000_000)
    needed_by: int | None = Field(default=None, ge=1, le=YEAR)
    groundwork: list[str] = []
    data: list[DataNeed] = []
    build: list[Step] = Field(min_length=1, max_length=8)
    care_decision: bool = False
    choice: Literal["auto", "pin", "out"] = "auto"


class Answer(BaseModel):
    status: Status
    weeks: int = Field(default=0, ge=0, le=YEAR)
    clause: str = Field(default="", max_length=1500)
    reason: str = Field(default="", max_length=300)


class Agreement(BaseModel):
    id: str = Field(min_length=1, max_length=60)
    name: str = Field(min_length=1, max_length=80)
    text: str = Field(default="", max_length=20_000)
    unread: bool = False
    answers: dict[Use, Answer] = {}


class Settings(BaseModel):
    horizon: int = Field(default=26, ge=4, le=YEAR)
    amendment_weeks: int = Field(default=12, ge=1, le=YEAR)
    overrun_percent: int = Field(default=25, ge=0, le=100)
    cautious: bool = False
    review_role: str = "Clinical reviewer"
    review_weeks: int = Field(default=2, ge=1, le=12)


class Workbook(BaseModel):
    team: list[Role] = Field(min_length=1, max_length=8)
    groundwork: list[Groundwork] = Field(default=[], max_length=MAX_GROUNDWORK)
    requests: list[Request] = Field(min_length=1, max_length=MAX_REQUESTS)
    agreements: list[Agreement] = Field(default=[], max_length=20)
    settings: Settings = Settings()


def problems(wb: Workbook) -> list[str]:
    """Everything that would make a plan meaningless, in words the person who typed it can act on."""
    out: list[str] = []
    for label, keys in (("role", [r.role for r in wb.team]), ("groundwork id", [g.id for g in wb.groundwork]),
                        ("request id", [r.id for r in wb.requests]), ("agreement", [a.id for a in wb.agreements])):
        for k in sorted({k for k in keys if keys.count(k) > 1}):
            out.append(f"The {label} {k} is listed twice.")
    roles, ground, deals = {r.role for r in wb.team}, {g.id: g for g in wb.groundwork}, {a.id for a in wb.agreements}
    for g in wb.groundwork:
        if g.role not in roles:
            out.append(f"Groundwork {g.id} needs a {g.role}, but the team has no such role.")
        out += [f"Groundwork {g.id} comes after {a}, which is not in the groundwork list."
                for a in g.after if a not in ground]
    for r in wb.requests:
        out += [f"{r.name} needs groundwork {g}, which is not in the groundwork list."
                for g in r.groundwork if g not in ground]
        out += [f"{r.name} needs a {s.role} to build it, but the team has no such role."
                for s in r.build if s.role not in roles]
        out += [f"{r.name} uses data from {d.agreement}, which has no agreement." for d in r.data
                if d.agreement not in deals]
        if r.care_decision and wb.settings.review_role not in roles:
            out.append(f"{r.name} touches a care decision, so the team needs the role {wb.settings.review_role}.")
    done: set[str] = set()
    while ready := [g for g in ground if g not in done and all(a in done or a not in ground for a in ground[g].after)]:
        done.update(ready)
    if left := [g for g in ground if g not in done]:
        out.append(f"Groundwork {', '.join(left)} can never start: each waits for another in a circle.")
    return out
