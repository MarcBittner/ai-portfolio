from __future__ import annotations

import threading
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from . import evals, llm, note, rules
from .data import CHARTS

app = FastAPI(title="pediatric-well-visit-desk")
STATIC = Path(__file__).parent / "static"
BY_ID = {c["id"]: c for c in CHARTS}
LOCK = threading.Lock()
SENT: list[dict] = []


class DraftIn(BaseModel):
    chart_id: str
    use_model: bool = False


class SendIn(BaseModel):
    chart_id: str
    text: str = Field(min_length=1, max_length=1500)
    clinician_approved: bool = False


def _chart(cid: str) -> dict:
    if cid not in BY_ID:
        raise HTTPException(404, "unknown chart")
    return BY_ID[cid]


@app.get("/health")
def health() -> dict:
    return {"ok": True, "gateway": llm.enabled()}


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")


@app.get("/ui.js")
def ui() -> FileResponse:
    return FileResponse(STATIC / "ui.js", media_type="text/javascript")


@app.get("/api/charts")
def charts() -> list[dict]:
    return [{k: c[k] for k in ("id", "name", "age", "concern", "weights")} for c in CHARTS]


@app.get("/api/prepare/{chart_id}")
def prepare(chart_id: str) -> dict:
    return rules.prepare(_chart(chart_id))


@app.post("/api/draft")
def draft(body: DraftIn, request: Request) -> dict:
    chart = _chart(body.chart_id)
    visitor = request.headers.get("x-visitor-id") or (request.client.host if request.client else "")
    try:
        return note.draft(chart["name"], rules.prepare(chart), body.use_model, visitor)
    except llm.LimitReached:
        raise HTTPException(429, "the free model is at its limit; use the template draft") from None


@app.post("/api/send")
def send(body: SendIn) -> dict:
    chart = _chart(body.chart_id)
    problems = note.check(body.text, rules.prepare(chart))
    if not body.clinician_approved:
        problems.insert(0, "a clinician has not approved it")
    if problems:
        return {"sent": False, "problems": problems}
    with LOCK:
        SENT.append({"chart_id": chart["id"], "text": body.text})
        del SENT[:-50]
    return {"sent": True, "problems": []}


@app.get("/api/eval")
def evaluation() -> dict:
    return {"rows": evals.report(), "passed": evals.passed(), "charts": len(CHARTS)}
