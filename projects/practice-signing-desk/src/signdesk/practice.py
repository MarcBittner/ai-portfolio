"""The practice as numbers a leader knows: people, running projects, proposals."""
from __future__ import annotations

from typing import Annotated

from pydantic import AfterValidator, BaseModel, ConfigDict, Field, model_validator

WEEKS = 26
Hours = dict[str, float]


def _readable(text: str) -> str:
    if not text.strip() or not text.isprintable():
        raise ValueError("write a name with visible characters")
    return text


Name = Annotated[str, AfterValidator(_readable)]


class Numbers(BaseModel):
    model_config = ConfigDict(allow_inf_nan=False)


class Role(Numbers):
    name: Name = Field(min_length=1, max_length=40)
    people: int = Field(ge=0, le=200)
    hours: float = Field(gt=0, le=60, description="billable hours for one person in one week")
    cost: float = Field(ge=0, le=1000, description="what one hour of our own person costs")
    contractor_rate: float = Field(default=0, ge=0, le=2000)
    contractor_hours: float = Field(default=0, ge=0, le=5000, description="contractor hours we can get in one week")


class Running(Numbers):
    name: Name = Field(min_length=1, max_length=80)
    hours: Hours
    weeks_left: int = Field(ge=0, le=WEEKS)


class Proposal(Numbers):
    name: Name = Field(min_length=1, max_length=80)
    fee: float = Field(gt=0, le=50_000_000)
    hours: Hours
    weeks: int = Field(ge=1, le=WEEKS)
    earliest: int = Field(ge=1, le=WEEKS)
    latest: int = Field(ge=1, le=WEEKS)
    signed: int | None = Field(default=None, ge=1, le=WEEKS)

    @model_validator(mode="after")
    def _window(self) -> Proposal:
        if self.latest < self.earliest:
            raise ValueError(f"{self.name}: the latest start is before the earliest start")
        if self.signed and self.signed + self.weeks - 1 > WEEKS:
            raise ValueError(f"{self.name}: signed for week {self.signed}, so it can run {WEEKS + 1 - self.signed} weeks at most "
                             "inside this plan")
        return self


class Practice(Numbers):
    roles: list[Role] = Field(min_length=1, max_length=6)
    running: list[Running] = Field(default=[], max_length=12)
    proposals: list[Proposal] = Field(default=[], max_length=9)
    margin_floor: float = Field(default=35, ge=0, le=90)

    @model_validator(mode="after")
    def _names(self) -> Practice:
        for kind, names in (("role", [r.name for r in self.roles]), ("project", [r.name for r in self.running]),
                            ("proposal", [p.name for p in self.proposals])):
            twice = next((n for n in names if names.count(n) > 1), None)
            if twice:
                raise ValueError(f'two entries of the kind {kind} are called "{twice}"')
        known = {r.name for r in self.roles}
        for x in [*self.running, *self.proposals]:
            for name, h in x.hours.items():
                if name not in known:
                    raise ValueError(f'{x.name} needs the role "{name}", which the practice does not have')
                if not 0 <= h <= 100_000:
                    raise ValueError(f"{x.name}: hours for {name} must be between 0 and 100,000")
        return self

    def role(self, name: str) -> Role:
        return next(r for r in self.roles if r.name == name)

    def proposal(self, name: str) -> Proposal:
        found = next((p for p in self.proposals if p.name == name), None)
        if found is None:
            raise LookupError(f'There is no proposal "{name[:80]}".')
        return found
