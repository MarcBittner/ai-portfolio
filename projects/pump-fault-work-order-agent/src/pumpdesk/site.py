"""A site pack is everything the agents need to know about one plant."""
import json
import random
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

HOURS = 168
KINDS = Literal["vibration", "suction_pressure", "strainer_dp", "bearing_temp", "seal_pot_level", "motor_current"]


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Equipment(Strict):
    tag: str
    type: str
    name: str
    downtime_hours_if_failed: float = 0
    repair_cost: float = 0


class Sensor(Strict):
    tag: str
    asset: str
    kind: KINDS
    name: str
    unit: str
    base: float
    noise: float = Field(gt=0)
    drift: float = 0
    drift_hours: int = Field(0, ge=0, le=HOURS)
    high: float | None = None
    low: float | None = None


class Alarm(Strict):
    asset: str
    sensor: str
    text: str


class Document(Strict):
    id: str
    kind: str
    title: str
    date: str
    assets: list[str]
    text: str


class Site(Strict):
    id: str
    name: str
    shift: str
    downtime_cost_per_hour: float
    equipment: list[Equipment]
    edges: list[tuple[str, Literal["feeds", "drives", "protects", "standby_for"], str]]
    sensors: list[Sensor]
    alarms: list[Alarm]
    documents: list[Document]

    @model_validator(mode="after")
    def references_resolve(self):
        tags = {e.tag for e in self.equipment}
        sensors = {s.tag for s in self.sensors}
        used = [t for a, _, b in self.edges for t in (a, b)] + [s.asset for s in self.sensors]
        used += [a.asset for a in self.alarms] + [t for d in self.documents for t in d.assets]
        missing = sorted(set(used) - tags) + sorted({a.sensor for a in self.alarms} - sensors)
        if missing:
            raise ValueError(f"tags used but not defined: {', '.join(missing)}")
        return self

    def asset(self, tag: str) -> Equipment:
        return next(e for e in self.equipment if e.tag == tag)


def load_sites() -> dict[str, Site]:
    files = sorted((Path(__file__).parent / "sites").glob("*.json"), reverse=True)
    return {s.id: s for s in (Site(**json.loads(f.read_text())) for f in files)}


def series(sensor: Sensor) -> list[float]:
    """Simulated hourly readings for the last seven days, the same on every run."""
    rng = random.Random(sensor.tag)
    start = HOURS - sensor.drift_hours
    out = []
    for hour in range(HOURS):
        ramp = max(0, hour - start + 1) / sensor.drift_hours if sensor.drift_hours else 0
        out.append(round(sensor.base + sensor.drift * ramp + rng.gauss(0, sensor.noise), 3))
    return out
