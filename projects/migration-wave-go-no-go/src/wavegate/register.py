"""What the export cannot know: designs, exceptions, scans, the team and the dates."""

from datetime import date
from typing import Annotated, Any

from pydantic import BaseModel, ConfigDict, Field, model_validator

Hours = Annotated[float, Field(ge=0, le=2000)]
Days = Annotated[int, Field(ge=0, le=3650)]


class Part(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Workload(Part):
    name: str = Field(min_length=1, max_length=80)
    about: str = Field("", max_length=300)
    source: str = Field("", max_length=80)
    weekly_cost: float = Field(0, ge=0, le=1e9)
    needs: list[str] = Field([], max_length=30)
    call: str = Field("auto", pattern="^(auto|must|hold)$")


class Condition(Part):
    threat: str = Field(pattern="^[STRIDE]$")
    text: str = Field(max_length=300)
    rule: str = Field(max_length=40)


class Design(Part):
    workload: str
    approved: date
    public: bool = False
    access: list[str] = Field([], max_length=100)
    act_as: list[str] = Field([], max_length=100)
    onprem: list[str] = Field([], max_length=50)
    partner_ranges: list[str] = Field([], max_length=50)
    conditions: list[Condition] = Field([], max_length=30)


class Control(Part):
    text: str = Field(max_length=300)
    address: str
    field: str
    equals: Any


class Exception_(Part):
    id: str = Field(min_length=1, max_length=40)
    rule: str
    address: str
    reason: str = Field("", max_length=400)
    owner: str = Field("", max_length=120)
    approved: date
    expires: date
    withdrawn: bool = False
    control: Control | None = None


class Flaw(Part):
    id: str = Field(max_length=60)
    package: str = Field("", max_length=120)
    cvss: float = Field(ge=0, le=10)
    known_exploited: bool = False
    found: date


class Scan(Part):
    image: str
    flaws: list[Flaw] = Field([], max_length=200)


class Specialist(Part):
    discipline: str
    hours_per_week: float = Field(ge=0, le=200)


class Agreed(Part):
    id: str
    text: str = Field("", max_length=400)
    closes: list[str] = Field([], max_length=300)


class Register(Part):
    wave: str = Field("Your export", max_length=120)
    as_of: date
    cutover: date
    planned_cutover: date
    next_wave: date
    project_numbers: dict[str, str] = {}
    onprem_ranges: list[str] = Field(["10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16"], max_length=50)
    max_exception_days: int = Field(90, ge=1, le=1000)
    # Days allowed to fix a flaw, after the date it was found.
    sla_days: dict[str, Days] = {"known_exploited": 14, "critical": 30, "high": 60, "other": 90}
    team: list[Specialist] = Field(max_length=20)
    effort: dict[str, Hours] = {}
    workloads: list[Workload] = Field([], max_length=60)
    designs: list[Design] = Field([], max_length=60)
    exceptions: list[Exception_] = Field([], max_length=200)
    scans: list[Scan] = Field([], max_length=200)
    agreed: list[Agreed] = Field([], max_length=300)

    @model_validator(mode="after")
    def coherent(self) -> "Register":
        if self.cutover < self.as_of:
            raise ValueError("The cutover date is before the planning date.")
        if self.next_wave <= self.planned_cutover:
            raise ValueError("The next wave must come after the planned cutover.")
        if not date(2000, 1, 1) <= self.as_of <= date(2200, 1, 1) or (self.next_wave - self.as_of).days > 1500 or (self.cutover - self.as_of).days > 1500:
            raise ValueError("The dates are too far apart.")
        for what, names in (
            ("workload", [w.name for w in self.workloads]),
            ("design", [d.workload for d in self.designs]),
            ("exception", [e.id for e in self.exceptions]),
            ("discipline", [t.discipline for t in self.team]),
        ):
            double = sorted({n for n in names if names.count(n) > 1})
            if double:
                raise ValueError(f"The same {what} is listed twice: {', '.join(double)}.")
        missing = {"known_exploited", "critical", "high", "other"} - set(self.sla_days)
        if missing:
            raise ValueError(f"sla_days needs a value for {', '.join(sorted(missing))}.")
        return self
