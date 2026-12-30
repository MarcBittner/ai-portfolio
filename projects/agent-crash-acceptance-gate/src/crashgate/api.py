from pathlib import Path
from typing import Literal

from fastapi import FastAPI
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from . import core

app = FastAPI(title="Agent crash and acceptance gate")
STATIC = Path(__file__).parent / "static"
Step = Literal["read", "lookup", "plan", "approve", "pay", "notify", "close"]


class Protections(BaseModel):
    checkpoints: bool = True
    idempotency: bool = True
    reconcile: bool = True
    bind_approval: bool = True
    scope: bool = True
    data_only: bool = True


class Decision(BaseModel):
    role: Literal["clerk", "manager"]
    verdict: Literal["approve", "reject"]


class RunBody(BaseModel):
    case: Literal["small", "large", "injected", "foreign", "paid"] = "small"
    protections: Protections = Protections()
    crash_step: Step | None = None
    crash_when: Literal["before", "after"] = "after"
    decisions: list[Decision] = Field(default_factory=list, max_length=10)
    resume: bool = False
    corrected: bool = False
    note: str | None = Field(default=None, max_length=400)
    amount: int | None = Field(default=None, ge=1, le=100000)


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/api/options")
def options():
    return {"cases": {k: v | {"amount": core.INVOICES[v["invoice"]]["amount"]} for k, v in core.CASES.items()},
            "steps": core.STEP_LABELS, "protections": core.PROTECTIONS, "criteria": core.CRITERIA,
            "limit": core.LIMIT}


@app.post("/api/run")
def run(body: RunBody):
    return core.Run(body.case, body.protections.model_dump(), body.crash_step, body.crash_when,
                    [(d.role, d.verdict) for d in body.decisions], body.resume, body.corrected,
                    body.note, body.amount).execute()


@app.post("/api/suite")
def suite(body: Protections):
    return core.suite(body.model_dump())


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")
