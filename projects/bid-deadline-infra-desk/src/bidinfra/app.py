import json
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from . import data, engine

app = FastAPI(title="Bid deadline infrastructure desk")
STATIC = Path(__file__).parent / "static"

Start = Field(ge=0, lt=engine.DAY)


class ChangeCheck(BaseModel):
    change: str
    start: int = Start


class PlanCheck(BaseModel):
    plan: str = Field(max_length=200_000)
    start: int = Start


class Outage(BaseModel):
    component: str
    start: int = Start
    minutes: int = Field(ge=5, le=720)


def result(outages: list, unknown: list[str], **extra) -> dict:
    rows = engine.assess(outages)
    safe = engine.safe_start(outages)
    return {
        "bids": rows,
        "verdict": engine.verdict(rows, unknown),
        "safe_start": None if safe is None else engine.clock(safe),
        "unknown": unknown,
        "down": [
            {"component": c, "name": data.COMPONENTS[c]["name"], "from": engine.clock(s), "to": engine.clock(s + d)}
            for c, s, d in outages
        ],
        **extra,
    }


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/api/state")
def state():
    return {
        "bids": engine.assess([]),
        "changes": [{"id": k, **v} for k, v in data.CHANGES.items()],
        "components": [{"id": k, "name": v["name"]} for k, v in data.COMPONENTS.items()],
        "sample_plan": json.dumps(data.SAMPLE_PLAN, indent=1),
    }


@app.post("/api/check-change")
def check_change(body: ChangeCheck):
    change = data.CHANGES.get(body.change)
    if change is None:
        raise HTTPException(422, "Unknown change type.")
    return result([(change["component"], body.start, change["minutes"])], [])


@app.post("/api/check-plan")
def check_plan(body: PlanCheck):
    try:
        parsed = json.loads(body.plan)
        if not isinstance(parsed, dict):
            raise TypeError("Expected a JSON object.")
        changes, unknown = engine.read_plan(parsed)
    except (TypeError, ValueError, RecursionError) as exc:
        raise HTTPException(422, f"Could not read the plan: {exc}") from exc
    return result(engine.plan_outages(changes, body.start), unknown, resources=changes)


@app.post("/api/outage")
def outage(body: Outage):
    if body.component not in data.COMPONENTS:
        raise HTTPException(422, "Unknown component.")
    note = None
    if body.component == "github":
        note = "Bid runs do not call GitHub, so none is missed directly. A broken pipeline cannot be fixed until it is back."
    return result([(body.component, body.start, body.minutes)], [], note=note)


@app.get("/api/plan")
def plan(weeks: int = 10):
    if not 0 <= weeks <= 52:
        raise HTTPException(422, "Weeks must be between 0 and 52.")
    return engine.quarter_plan(weeks)


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")
