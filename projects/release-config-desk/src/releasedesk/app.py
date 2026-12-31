from pathlib import Path
from typing import Literal

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from . import data, plan

app = FastAPI(title="Release and configuration desk")
PAGE = Path(__file__).parent / "static" / "index.html"


class Request(BaseModel):
    source: Literal["QA", "Staging"] = "QA"
    day: Literal["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"] = "Thursday"
    clock: str = Field("10:30", pattern=r"^([01]\d|2[0-3]):[0-5]\d$")
    overrides: dict[str, str] = Field(default_factory=dict, max_length=20)
    upgrades: dict[str, str] = Field(default_factory=dict, max_length=4)
    approved: list[str] = Field(default_factory=list, max_length=20)


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/")
def page():
    return FileResponse(PAGE)


@app.get("/api/environments")
def environments():
    return {"envs": data.ENVS, "versions": {e: plan.versions(e) for e in data.ENVS}, "available": data.AVAILABLE,
            "options": data.OPTIONS}


@app.post("/api/plan")
def make_plan(req: Request):
    try:
        return plan.build(req.source, req.day, req.clock, req.overrides, req.upgrades, set(req.approved))
    except ValueError as e:
        raise HTTPException(422, str(e)) from None
