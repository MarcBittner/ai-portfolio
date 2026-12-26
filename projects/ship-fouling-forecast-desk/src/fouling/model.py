"""What the page sends: ports, ships, prices and readings. Every limit here is also a message for the reader."""
import math
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

Dose = Literal["off", "low", "medium", "high"]
Name = Annotated[str, Field(min_length=1, max_length=40)]


class Strict(BaseModel):
    model_config = ConfigDict(allow_inf_nan=False, str_strip_whitespace=True)


class Port(Strict):
    name: Name
    mean_temp: float = Field(ge=-2, le=35)
    swing: float = Field(ge=0, le=15)
    warmest: int = Field(ge=1, le=12)
    food: int = Field(ge=-1, le=1)
    limit: Dose = "high"

    def temperature(self, month: int) -> float:
        return self.mean_temp + self.swing * math.cos(2 * math.pi * (month - self.warmest) / 12)


class Reading(Strict):
    id: Name
    ship: Name
    port: Name
    month: int = Field(ge=1, le=12)
    days: float = Field(ge=0.5, le=60)
    slime: float = Field(ge=0, le=100)
    source: Literal["sensor", "diver"] = "sensor"


class Stay(Strict):
    port: Name
    days: int = Field(ge=1, le=40)
    sea: int = Field(ge=0, le=60)


class Ship(Strict):
    name: Name
    fuel: float = Field(ge=1, le=400)
    budget: int = Field(ge=0, le=1000)
    slime: float = Field(ge=0, le=100)
    month: int = Field(ge=1, le=12)
    stays: list[Stay] = Field(min_length=1, max_length=7)


class Costs(Strict):
    fuel_price: float = Field(default=600, ge=0, le=5000)
    barnacles: float = Field(default=150_000, ge=0, le=10_000_000)
    # Share of growth each dose stops, in percent.
    low: float = Field(default=50, ge=0, le=100)
    medium: float = Field(default=75, ge=0, le=100)
    high: float = Field(default=92, ge=0, le=100)

    def grows(self, dose: int) -> float:
        """Share of the growth that is left under a dose."""
        return 1 - (0, self.low, self.medium, self.high)[dose] / 100


class Fleet(Strict):
    ports: list[Port] = Field(min_length=1, max_length=40)
    ships: list[Ship] = Field(min_length=1, max_length=8)
    costs: Costs = Costs()
    readings: list[Reading] = Field(max_length=400)

    @model_validator(mode="after")
    def names_fit(self):
        ports = {p.name for p in self.ports}
        for what, names in (("port", [p.name for p in self.ports]), ("ship", [s.name for s in self.ships]),
                            ("reading", [r.id for r in self.readings])):
            twice = {n for n in names if names.count(n) > 1}
            if twice:
                raise ValueError(f"The {what} {min(twice)} is in the list twice.")
        for r in self.readings:
            if r.port not in ports:
                raise ValueError(f"A reading names the port {r.port}, which is not in the list.")
        for s in self.ships:
            for stay in s.stays:
                if stay.port not in ports:
                    raise ValueError(f"{s.name} calls at {stay.port}, which is not in the list of ports.")
        return self
