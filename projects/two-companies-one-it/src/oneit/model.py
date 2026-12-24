"""The workspace a visitor's browser holds and sends with every request."""
from datetime import date, timedelta
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

KEEP_ALL = "keep-all"


class PlanError(ValueError):
    """The input is readable but no plan can be made from it. The text is shown to the reader."""


class System(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str = Field(pattern=r"^[a-z0-9][a-z0-9-]{0,39}$")
    name: str = Field(min_length=1, max_length=60)
    side: Literal["A", "B"]
    function: str = Field(min_length=1, max_length=40)
    annual_cost: int = Field(ge=0, le=20_000_000)
    contract_end: date
    notice_days: int = Field(ge=0, le=365)
    term_months: int = Field(ge=1, le=60)
    seats: int = Field(ge=0, le=20_000)
    clinics: int = Field(ge=0, le=500)
    mfa: bool
    patient_data: bool
    baa: bool
    records: int = Field(0, ge=0, le=1_000_000_000)
    records_archived: int = Field(0, ge=0, le=1_000_000_000)
    move_hours: int = Field(ge=0, le=5_000)
    wait_days: int = Field(0, ge=0, le=365)
    needs: list[str] = Field(default_factory=list, max_length=10)
    repoint_hours: int = Field(0, ge=0, le=2_000)
    status: Literal["live", "moved", "off"] = "live"
    notice: Literal["none", "sent"] = "none"
    bridge_months: int = Field(0, ge=0, le=24)
    repoint_early: bool = False

    @field_validator("name", "function")
    @classmethod
    def trimmed(cls, v: str) -> str:
        v = " ".join(v.split())
        if not v:
            raise ValueError("must not be blank")
        return v


class SignIn(BaseModel):
    person: str = Field(max_length=80)
    clinic: str = Field(max_length=80)
    at: str = Field(max_length=25)


class Usage(BaseModel):
    """What a sign-in export says about one system. The export itself is not kept."""

    name: str = Field(max_length=80)
    people: int = Field(ge=0, le=100_000)
    clinics: dict[str, int] = Field(default_factory=dict, max_length=500)
    last: str = Field("", max_length=25)
    recent_people: int = Field(0, ge=0)
    recent_early: int = Field(0, ge=0)
    recent: list[SignIn] = Field(default_factory=list, max_length=5)


class SignIns(BaseModel):
    read_for: date
    rows: int = 0
    systems: dict[str, Usage] = Field(default_factory=dict, max_length=60)
    unlisted: list[Usage] = Field(default_factory=list, max_length=20)


class Workspace(BaseModel):
    model_config = ConfigDict(extra="forbid")

    as_of: date
    name_a: str = Field("Company A", min_length=1, max_length=30)
    name_b: str = Field("Company B", min_length=1, max_length=30)
    headcount: int = Field(ge=1, le=100_000)
    team_hours: int = Field(ge=0, le=2_000)
    lost_weeks: list[date] = Field(default_factory=list, max_length=60)
    contractor_hours: int = Field(0, ge=0, le=400)
    contractor_weeks: int = Field(0, ge=0, le=104)
    contractor_rate: int = Field(95, ge=0, le=1_000)
    staff_rate: int = Field(70, ge=0, le=1_000)
    minutes_per_person: int = Field(30, ge=0, le=600)
    spare_days: int = Field(7, ge=0, le=90)
    bridge_uplift_pct: int = Field(25, ge=0, le=300)
    protect: list[str] = Field(default_factory=list, max_length=20)
    decisions: dict[str, str] = Field(default_factory=dict, max_length=60)
    systems: list[System] = Field(min_length=1, max_length=60)
    sign_ins: SignIns | None = None

    @field_validator("as_of")
    @classmethod
    def sane_date(cls, v: date) -> date:
        if not 2000 <= v.year <= 2090:
            raise ValueError("must be between 2000 and 2090")
        return v

    @model_validator(mode="after")
    def consistent(self) -> "Workspace":
        ids = [s.id for s in self.systems]
        twice = {i for i in ids if ids.count(i) > 1}
        if twice:
            raise ValueError(f"system id used twice: {', '.join(sorted(twice))}")
        for s in self.systems:
            for need in s.needs:
                if need == s.id:
                    raise ValueError(f"{s.name} is listed as needing itself")
                if need not in ids:
                    raise ValueError(f"{s.name} needs '{need}', which is not in the list")
            if not 2000 <= s.contract_end.year <= 2095:
                raise ValueError(f"{s.name}: contract end must be between 2000 and 2095")
        return self

    def system(self, system_id: str) -> System:
        for s in self.systems:
            if s.id == system_id:
                return s
        raise PlanError(f"There is no system '{system_id}' in this list.")


def apply_patch(ws: Workspace, patch: dict) -> Workspace:
    """patch = {"set": {field: value}, "systems": {id: {field: value}}}"""
    data = ws.model_dump()
    data.update(patch.get("set", {}))
    for s in data["systems"]:
        s.update(patch.get("systems", {}).get(s["id"], {}))
    return Workspace.model_validate(data)


def add_months(d: date, months: int) -> date:
    y, m = divmod(d.month - 1 + months, 12)
    y, m = d.year + y, m + 1
    last = (date(y + m // 12, m % 12 + 1, 1) - timedelta(1)).day
    return date(y, m, min(d.day, last))
