from pathlib import Path
from typing import Literal

from fastapi import FastAPI
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from .agent import checks, snapshot
from .data import SCENARIOS

STATIC = Path(__file__).parent / "static"
app = FastAPI(title="Support floor copilot")


class Autonomy(BaseModel):
    move: Literal["off", "ask", "auto"] = "ask"
    overtime: Literal["off", "ask"] = "ask"


class StateRequest(BaseModel):
    scenario: Literal["chat-surge", "sick-calls", "bad-feed"]
    tick: int = Field(ge=1, le=27)
    autonomy: Autonomy = Autonomy()
    decisions: dict[str, Literal["approve", "reject"]] = Field(default_factory=dict, max_length=80)


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/api/scenarios")
def scenarios():
    return [{"id": k, "title": v["title"], "story": v["story"], "start": v["start"]} for k, v in SCENARIOS.items()]


@app.post("/api/state")
def state(req: StateRequest):
    return snapshot(req.scenario, req.tick, req.autonomy.model_dump(), req.decisions)


@app.get("/api/checks")
def run_checks():
    rows = checks()
    return {"passed": all(r["ok"] for r in rows), "checks": rows}


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")
