from __future__ import annotations

from pathlib import Path
from typing import Literal

from fastapi import FastAPI, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from . import data, engine, evaluate, note, rules

app = FastAPI(title="Group health quote engine")
STATIC = Path(__file__).parent / "static"
Plan = Literal["bronze", "silver", "gold"]


class QuoteIn(BaseModel):
    census: str = Field(min_length=1, max_length=12000)
    contribution: int = Field(default=70, ge=50, le=100)
    plan: Plan = "silver"


class NoteIn(QuoteIn):
    broker_message: str = Field(default="", max_length=400)


class ReleaseIn(QuoteIn):
    approver: str = Field(default="", max_length=60)


class EstimateIn(BaseModel):
    plan: Plan
    service: Literal["primary", "specialist", "mri", "er"]
    paid_so_far: int = Field(default=0, ge=0, le=100000)


def _visitor(r: Request) -> str:
    return r.headers.get("x-forwarded-for", r.client.host if r.client else "").split(",")[0].strip()


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "rules_version": rules.VERSION}


@app.get("/api/samples")
def samples() -> dict:
    return data.SAMPLES


@app.post("/api/quote")
def quote(body: QuoteIn) -> dict:
    return engine.quote(body.census, body.contribution, body.plan)


@app.post("/api/release")
def release(body: ReleaseIn) -> dict:
    return engine.release(body.census, body.contribution, body.plan, body.approver)


@app.post("/api/note")
def broker_note(body: NoteIn, request: Request) -> dict:
    return note.draft(engine.quote(body.census, body.contribution, body.plan), body.broker_message, _visitor(request))


@app.post("/api/note/tampered")
def tampered(body: QuoteIn) -> dict:
    """Runs a deliberately wrong draft through the same checks, so the rejection can be seen on demand."""
    q = engine.quote(body.census, body.contribution, body.plan)
    if q["status"] != "ready":
        return {"blocked": True, "reason": "The quote is on hold."}
    bad = f"Great news: your {note.chosen(q)['name']} rate is locked in at $2,999.00 a month, 15% below market."
    return {"blocked": False, "draft": bad, "problems": note.check(bad, q)}


@app.post("/api/estimate")
def estimate(body: EstimateIn) -> dict:
    return engine.estimate(body.plan, body.service, body.paid_so_far)


@app.get("/api/eval")
def get_eval() -> dict:
    return evaluate.evaluate()
