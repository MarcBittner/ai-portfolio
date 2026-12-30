"""Stateless service: each visitor's register lives in their own browser."""

from pathlib import Path
from typing import Literal

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from intake_desk import engine

PAGE = Path(__file__).parent / "static" / "index.html"
app = FastAPI(title="ai-intake-register-desk")


class Intake(BaseModel):
    title: str = Field(min_length=3, max_length=80)
    unit: Literal["Customer care", "Grid operations", "Field services", "Regulatory affairs", "Finance", "HR"]
    summary: str = Field(default="", max_length=600)
    data: list[Literal["public", "internal", "customer", "employee", "grid"]] = Field(min_length=1, max_length=5)
    action: Literal["suggest", "draft", "act"]
    affects: Literal["staff", "customers", "field"]
    vendor: bool
    hours: int = Field(ge=0, le=5000)
    readiness: int = Field(ge=1, le=3)
    evidence: list[str] = Field(default_factory=list, max_length=8)
    status: str = Field(default="", max_length=400)


class Decision(BaseModel):
    intake: Intake
    decision: Literal["approve", "park"]
    by: str = Field(default="", max_length=60)
    reason: str = Field(default="", max_length=300)


class Register(BaseModel):
    items: list[Intake] = Field(min_length=1, max_length=30)


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/api/options")
def options():
    return {"units": engine.UNITS, "data": engine.DATA, "actions": engine.ACTIONS, "affects": engine.AFFECTS}


@app.post("/api/triage")
def triage(req: Intake):
    return engine.triage(req.model_dump())


@app.post("/api/decide")
def decide(req: Decision):
    ok, note = engine.decide(req.intake.model_dump(), req.decision, req.by, req.reason)
    if not ok:
        raise HTTPException(409, note)
    return {"status": note}


@app.post("/api/report")
def report(req: Register):
    return engine.report([i.model_dump() for i in req.items])


@app.get("/")
def index():
    return FileResponse(PAGE)
