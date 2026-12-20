from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI, Header, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from .pipeline import Pipeline

STATIC = Path(__file__).parent / "static"

ADRS = [
    {"id": "ADR-1", "title": "Append-only event log is the source of truth",
     "why": "Care decisions must be explainable and replayable for audit; state is derived, never edited.",
     "trade": "Reads need a projection; we keep one in memory here and in a database in production."},
    {"id": "ADR-2", "title": "One consumer per stage, one event type per consumer",
     "why": "A stage can be retried, scaled or replaced alone; a slow eligibility rule never blocks intake.",
     "trade": "More moving parts than one function; worth it past the first customer integration."},
    {"id": "ADR-3", "title": "Redact before anything downstream, including any model",
     "why": "Sensitive health data is removed at the edge; findings keep kind and offset, never the value.",
     "trade": "Redaction errors fail closed: a doubtful span is masked."},
    {"id": "ADR-4", "title": "Idempotency key on intake, bounded retry, dead letter",
     "why": "Partner systems resend. A duplicate returns the same referral; three failures park it for a person.",
     "trade": "Dead letters need an owner and an on-call rota."},
    {"id": "ADR-5", "title": "Eligibility rules return the rule that fired",
     "why": "Care teams and auditors see why a patient was routed, so rules are changed by reading, not guessing.",
     "trade": "Rules are code reviewed by clinical staff, not a hidden model."},
]

app = FastAPI(title="care-referral-event-pipeline", version="0.1.0")
pipe = Pipeline()


class Referral(BaseModel):
    patient_label: str = Field(max_length=60, description="first name or alias only")
    age: int = Field(ge=0, le=120)
    income_pct_fpl: int = Field(ge=0, le=1000)
    conditions: int = Field(ge=0, le=20)
    mobility_limited: bool = False
    notes: str = Field(default="", max_length=2000)
    simulate_fault: bool = False


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


@app.post("/api/referrals", status_code=202)
def submit(body: Referral, idempotency_key: str = Header(min_length=4, max_length=80)):
    rid, created = pipe.submit(idempotency_key, body.model_dump())
    pipe.drain()
    return {"id": rid, "duplicate": not created, "referral": _view(rid)}


def _view(rid: str) -> dict:
    return dict(pipe.referrals[rid])


@app.get("/api/referrals/{rid}")
def get_referral(rid: str):
    if rid not in pipe.referrals:
        raise HTTPException(404, "unknown referral")
    return _view(rid)


@app.get("/api/events")
def events(after: int = 0):
    return [{"seq": e.seq, "type": e.type, "referral_id": e.referral_id,
             "data": e.data}
            for e in pipe.events if e.seq > after]


@app.get("/api/metrics")
def metrics():
    return pipe.metrics()


@app.get("/api/replay")
def replay():
    rebuilt = pipe.replay()
    live = {rid: r["status"] for rid, r in pipe.referrals.items()}
    return {"matches": rebuilt == live, "rebuilt": rebuilt}


@app.get("/api/architecture")
def architecture():
    return ADRS


@app.get("/api/dead-letters")
def dead_letters():
    return pipe.dead_letters
