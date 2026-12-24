from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, field_validator, model_validator

Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=60)]
Route = Literal["hands", "desk", "ship"]

# What each kind of ticket needs. "desk" work closed on site is a walk-up: help desk work done by a field technician.
PLAYBOOK: dict[str, Route] = {
    "Conference room AV": "hands",
    "Printer hardware": "hands",
    "Badge reader": "hands",
    "Network closet": "hands",
    "Desk setup and moves": "hands",
    "Laptop swap": "hands",
    "Dock and monitor": "hands",
    "Outlook and Teams": "desk",
    "Password and MFA": "desk",
    "App install": "desk",
    "SharePoint access": "desk",
    "Print queue and driver": "desk",
}


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)


class Office(Strict):
    office: Name
    lat: float = Field(ge=-90, le=90)
    lon: float = Field(ge=-180, le=180)
    people: int = Field(ge=1, le=100_000)


class Seat(Strict):
    seat: Name
    home: Name
    hours: float = Field(ge=1, le=60)


class Rules(Strict):
    stopped_days: int = Field(1, ge=1, le=5)
    routine_days: int = Field(5, ge=1, le=20)
    partner_days: int = Field(2, ge=1, le=10)
    max_drive: float = Field(2.5, ge=0, le=8)
    load: float = Field(85, ge=10, le=100)
    walkups_to_desk: float = Field(50, ge=0, le=100)
    desk_spare: float = Field(40, ge=0, le=2000)
    seat_cost: float = Field(92_000, ge=0, le=1_000_000)
    mile_cost: float = Field(0.70, ge=0, le=20)
    callout: float = Field(210, ge=0, le=10_000)
    partner_hour: float = Field(95, ge=0, le=5_000)
    lost_day: float = Field(480, ge=0, le=20_000)
    desk_hour: float = Field(42, ge=0, le=1_000)
    ship_cost: float = Field(45, ge=0, le=5_000)
    min_saving: float = Field(10_000, ge=0, le=1_000_000)
    growth: float = Field(0, ge=-90, le=300)
    gap_weeks: int = Field(9, ge=0, le=52)


class Scenario(Strict):
    offices: list[Office] = Field(min_length=1, max_length=40)
    team: list[Seat] = Field(max_length=60)
    leaver: str | None = None
    # None stands for the sample export, so the browser does not send it back on every change.
    tickets_csv: str | None = Field(default=None, max_length=3_000_000)
    playbook: dict[Name, Route] = Field(default_factory=dict, max_length=200)
    rules: Rules = Field(default_factory=Rules)

    @field_validator("offices")
    @classmethod
    def unique_offices(cls, v: list[Office]) -> list[Office]:
        if len({o.office.lower() for o in v}) != len(v):
            raise ValueError("an office is listed twice")
        return v

    @model_validator(mode="after")
    def known_names(self):
        names = {o.office for o in self.offices}
        for s in self.team:
            if s.home not in names:
                raise ValueError(f"seat {s.seat} sits in {s.home}, which is not in the office list")
        if len({s.seat for s in self.team}) != len(self.team):
            raise ValueError("a seat is listed twice")
        if self.leaver is not None and self.leaver not in {s.seat for s in self.team}:
            raise ValueError(f"seat {self.leaver} is not in the team")
        return self

    def route(self, category: str) -> Route:
        return self.playbook.get(category) or PLAYBOOK.get(category, "hands")
