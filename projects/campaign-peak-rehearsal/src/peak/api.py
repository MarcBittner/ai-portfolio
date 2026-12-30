from pathlib import Path
from typing import Annotated

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from peak import core

STATIC = Path(__file__).parent / "static"
app = FastAPI(title="Campaign peak rehearsal")
app.mount("/static", StaticFiles(directory=STATIC), name="static")

Capacity = Annotated[float, Field(ge=1, le=10_000_000)]


class Scenario(BaseModel):
    visits: int = Field(core.DEFAULTS["visits"], ge=1, le=1_000_000)
    surge: float = Field(core.DEFAULTS["surge"], ge=1, le=100)
    peak_minutes: int = Field(core.DEFAULTS["peak_minutes"], ge=1, le=240)
    conversion: float = Field(core.DEFAULTS["conversion"], ge=0.1, le=30)
    order_value: float = Field(core.DEFAULTS["order_value"], ge=1, le=100_000)
    weeks: int = Field(core.DEFAULTS["weeks"], ge=0, le=52)
    fixes: list[str] = Field(default_factory=list, max_length=len(core.FIXES))
    capacity: dict[str, Capacity] = Field(default_factory=dict, max_length=len(core.PARTS))


def checked(s: Scenario):
    for field, values, allowed in (("fixes", s.fixes, core.FIXES), ("capacity", s.capacity, core.PARTS)):
        bad = [v for v in values if v not in allowed]
        if bad:
            raise HTTPException(422, detail=[{"loc": ["body", field], "msg": f"unknown {field}: {bad[0][:40]}"}])
    return s.model_dump(exclude={"fixes", "capacity"}), list(dict.fromkeys(s.fixes)), s.capacity


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


@app.get("/api/setup")
def setup():
    return {
        "defaults": core.DEFAULTS,
        "parts": [{"id": k, "name": v[0], "capacity": v[3]} for k, v in core.PARTS.items()],
        "fixes": [{"id": k, "label": v[0], "weeks": v[5], "monthly": v[6], "kind": v[7]} for k, v in core.FIXES.items()],
    }


@app.post("/api/run")
def run(body: Scenario):
    inputs, fixes, capacity = checked(body)
    r = core.simulate(inputs, fixes, capacity)
    r["note"] = core.note(inputs, fixes, r)
    return r


@app.post("/api/plan")
def plan(body: Scenario):
    inputs, _, capacity = checked(body)
    return core.cheapest(inputs, capacity)
