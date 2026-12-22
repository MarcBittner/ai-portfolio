from typing import Literal

from pydantic import BaseModel, Field, model_validator

DAYS = ("Mon", "Tue", "Wed", "Thu", "Fri", "Sat")
SHIFTS = ("AM", "PM")
SLOTS = tuple(f"{d}-{s}" for d in DAYS for s in SHIFTS)


class Driver(BaseModel):
    name: str = Field(min_length=1, max_length=24)
    min_shifts: int = Field(ge=0, le=6)
    max_shifts: int = Field(ge=0, le=6)
    days_off: list[Literal["Mon", "Tue", "Wed", "Thu", "Fri", "Sat"]] = []
    prefers: Literal["AM", "PM", "either"] = "either"

    @model_validator(mode="after")
    def check_range(self):
        if self.min_shifts > self.max_shifts:
            raise ValueError(f"{self.name}: minimum shifts is above maximum shifts")
        return self


class Scenario(BaseModel):
    drivers: list[Driver] = Field(min_length=1, max_length=12)
    demand: dict[str, int]
    rest_rule: bool = True

    @model_validator(mode="after")
    def check_demand(self):
        if set(self.demand) != set(SLOTS):
            raise ValueError("demand must list every day and shift once")
        if any(not 0 <= n <= 12 for n in self.demand.values()):
            raise ValueError("drivers needed per shift must be between 0 and 12")
        if len({d.name for d in self.drivers}) != len(self.drivers):
            raise ValueError("driver names must be unique")
        return self

    def available(self) -> list[tuple[int, str]]:
        """(driver index, slot) pairs that become binary variables; days off are never modelled."""
        return [(i, slot) for i, d in enumerate(self.drivers) for slot in SLOTS if slot[:3] not in d.days_off]


def default_scenario() -> Scenario:
    rows = [
        (3, 5, ["Mon"], "AM"), (3, 5, [], "PM"), (3, 5, ["Sat"], "AM"), (2, 4, ["Wed", "Thu"], "either"),
        (3, 5, [], "AM"), (3, 5, ["Fri"], "PM"), (2, 4, ["Tue"], "PM"), (3, 5, [], "either"),
    ]
    drivers = [
        Driver(name=f"Driver {i + 1}", min_shifts=lo, max_shifts=hi, days_off=off, prefers=pref)
        for i, (lo, hi, off, pref) in enumerate(rows)
    ]
    need = {"Mon": (3, 2), "Tue": (2, 2), "Wed": (2, 2), "Thu": (3, 2), "Fri": (3, 3), "Sat": (4, 2)}
    demand = {f"{d}-{s}": need[d][j] for d in DAYS for j, s in enumerate(SHIFTS)}
    return Scenario(drivers=drivers, demand=demand)
