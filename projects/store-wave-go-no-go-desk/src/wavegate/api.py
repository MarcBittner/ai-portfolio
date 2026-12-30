from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, PlainTextResponse
from pydantic import BaseModel, Field

from . import core

app = FastAPI(title="Store wave go or no-go desk")
STATIC = Path(__file__).parent / "static"


class State(BaseModel):
    slips: dict[str, int] = Field(default_factory=dict)
    applied: list[str] = Field(default_factory=list, max_length=10)
    closed: list[str] = Field(default_factory=list, max_length=20)
    signed: list[str] = Field(default_factory=list, max_length=10)


def check(state: State) -> dict:
    for field, got, known in (("slips", state.slips, core.IDS), ("applied", state.applied, core.data.RECOVERIES),
                              ("closed", state.closed, core.DEFECT_IDS), ("signed", state.signed, core.SIGNOFF_IDS)):
        unknown = [k for k in got if k not in known]
        if unknown:
            raise HTTPException(422, f"{field}: unknown id {unknown[0][:40]!r}")
    if any(not 0 <= v <= 60 for v in state.slips.values()):
        raise HTTPException(422, "slips: days must be from 0 to 60")
    return core.assess(state.slips, state.applied, state.closed, state.signed)


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


@app.post("/api/assess")
def assess(state: State):
    return check(state)


@app.post("/api/plan.csv")
def plan(state: State):
    return PlainTextResponse(core.plan_csv(check(state)), media_type="text/csv")
