from pathlib import Path
from typing import Annotated, Literal

from fastapi import FastAPI, Query
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field, model_validator

from rota import engine

app = FastAPI(title="Support shift coverage desk")
STATIC = Path(__file__).parent / "static"
Day = Literal["Mon", "Tue", "Wed", "Thu", "Fri"]
Name = Literal["Ana", "Ben", "Chidi", "Dana", "Eli", "Farah", "Gus", "Hana", "Ivan", "June"]
MinPhone = Annotated[float, Field(ge=15, le=32)]


def view(plan: list[dict]) -> list[dict]:
    return [{"name": p["name"], "blocks": engine.blocks(p), "phone_hours": list(p["slots"].values()).count("phone") / 4} for p in plan]


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


@app.get("/api/schedule")
def schedule(day: Day = "Mon", min_phone: Annotated[float, Query(ge=15, le=32)] = 25):
    plans = engine.week(min_phone)
    hours = engine.phone_hours(plans)
    return {
        "people": view(plans[day]),
        "gaps": engine.gaps(plans[day]),
        "week_phone_hours": hours,
        "under_minimum": [n for n, h in hours.items() if h < min_phone],
    }


class StartChange(BaseModel):
    day: Day
    name: Name
    new_start: int = Field(ge=7, le=11)
    min_phone: MinPhone = 25


@app.post("/api/start-change")
def start_change(r: StartChange):
    out = engine.change_start(r.day, r.name, r.new_start, r.min_phone)
    return {**out, "plan": view(out["plan"])}


class Surge(BaseModel):
    day: Day
    from_hour: int = Field(ge=7, le=19)
    to_hour: int = Field(ge=8, le=20)
    extra: int = Field(ge=1, le=6)
    min_phone: MinPhone = 25

    @model_validator(mode="after")
    def ordered(self):
        if self.to_hour <= self.from_hour:
            raise ValueError("to_hour must be after from_hour")
        return self


@app.post("/api/surge")
def surge(r: Surge):
    out = engine.surge(r.day, r.from_hour, r.to_hour, r.extra, r.min_phone)
    return {**out, "plan": view(out["plan"])}


class Holidays(BaseModel):
    away: dict[str, list[Name]] = {}


@app.post("/api/holidays")
def holidays(r: Holidays):
    return engine.holiday_rota(r.away)
