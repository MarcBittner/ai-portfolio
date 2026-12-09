from __future__ import annotations

import threading
import uuid
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from . import llm
from .agent import PRODUCTION, VERSIONS, triage, triage_with_model
from .data import CASES, LEVELS
from .evals import gate, report

app = FastAPI(title="specialty-surgical-intake-agent-desk")
STATIC = Path(__file__).parent / "static"
LOCK = threading.Lock()
REVIEWS: list[dict] = []
EXTRA_CASES: list[dict] = []
CASE_BY_ID = {c["id"]: c for c in CASES}


class RunIn(BaseModel):
    case_id: str | None = None
    message: str | None = Field(default=None, max_length=600)
    meds: list[str] = []
    age: int = 40
    version: str = PRODUCTION
    use_model: bool = False


class ReviewIn(BaseModel):
    run_id: str
    message: str = Field(max_length=600)
    meds: list[str] = []
    age: int = 40
    agent_disposition: str
    decision: str
    final_disposition: str
    note: str = Field(default="", max_length=300)
    add_to_eval: bool = False


def _all_cases() -> list[dict]:
    return CASES + EXTRA_CASES


@app.get("/health")
def health() -> dict:
    return {"ok": True, "gateway": llm.enabled()}


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")


@app.get("/api/cases")
def cases() -> list[dict]:
    return [{k: c[k] for k in ("id", "slice", "age", "meds", "message")} for c in CASES]


@app.post("/api/run")
def run(body: RunIn, request: Request) -> dict:
    if body.version not in VERSIONS:
        raise HTTPException(400, "unknown version")
    if body.case_id:
        c = CASE_BY_ID.get(body.case_id)
        if not c:
            raise HTTPException(404, "unknown case")
        message, meds, age = c["message"], c["meds"], c["age"]
    elif body.message and body.message.strip():
        message, meds, age = body.message.strip(), body.meds, body.age
    else:
        raise HTTPException(400, "give a case_id or a message")
    visitor = request.headers.get("x-visitor-id") or (request.client.host if request.client else "")
    fn = triage_with_model if body.use_model else triage
    out = fn(message, meds, age, body.version, visitor) if body.use_model else fn(message, meds, age, body.version)
    out.update(run_id=uuid.uuid4().hex[:8], message=message, meds=meds, age=age)
    if body.case_id:
        out["label"] = CASE_BY_ID[body.case_id]["label"]
    return out


@app.get("/api/eval")
def evaluation() -> dict:
    with LOCK:
        r = report(_all_cases())
    for v in r["versions"]:
        v.pop("rows")
    return r


@app.get("/api/eval/{version}")
def eval_rows(version: str) -> dict:
    if version not in VERSIONS:
        raise HTTPException(404, "unknown version")
    with LOCK:
        g = gate(version, PRODUCTION, _all_cases())
    return {"passed": g["passed"], "reasons": g["reasons"], "candidate": g["candidate"], "production": PRODUCTION}


@app.post("/api/review")
def review(body: ReviewIn) -> dict:
    if body.decision not in ("approve", "edit", "reject"):
        raise HTTPException(400, "decision must be approve, edit or reject")
    for lvl in (body.agent_disposition, body.final_disposition):
        if lvl not in LEVELS:
            raise HTTPException(400, f"unknown disposition {lvl}")
    if body.decision == "approve" and body.final_disposition != body.agent_disposition:
        raise HTTPException(400, "approve keeps the agent's disposition; use edit to change it")
    rec = body.model_dump()
    with LOCK:
        REVIEWS.append(rec)
        if body.add_to_eval:
            EXTRA_CASES.append({"id": f"r{len(EXTRA_CASES) + 1:02d}", "slice": "reviewed", "age": body.age,
                                "meds": body.meds, "label": body.final_disposition, "message": body.message})
    return review_stats()


@app.get("/api/review")
def review_stats() -> dict:
    with LOCK:
        n = len(REVIEWS)
        agree = sum(r["decision"] == "approve" for r in REVIEWS)
        return {"reviews": REVIEWS[-20:], "total": n, "agreement": round(agree / n, 3) if n else None,
                "added_to_eval": len(EXTRA_CASES)}
