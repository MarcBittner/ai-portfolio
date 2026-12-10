from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from . import assistant, evals, grounding, llm
from .data import DRUG, SAMPLES

app = FastAPI(title="Drug label answer gate")
STATIC = Path(__file__).parent / "static"


class AskIn(BaseModel):
    question: str = Field(min_length=1, max_length=400)
    live: bool = False


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")


@app.get("/health")
def health() -> dict:
    return {"ok": True, "llm_gateway": llm.enabled()}


@app.get("/api/meta")
def meta() -> dict:
    return {"drug": DRUG, "samples": [{"id": i, "label": label, "question": q} for i, label, q in SAMPLES],
            "releases": {k: v["label"] for k, v in assistant.RELEASES.items()}}


@app.post("/api/ask")
def ask(body: AskIn, request: Request) -> dict:
    visitor = request.headers.get("x-forwarded-for", "").split(",")[0].strip()
    try:
        return assistant.answer(body.question, live=body.live, visitor=visitor)
    except llm.LimitReached:
        out = assistant.answer(body.question)
        out["source"] += " (free model limit reached)"
        return out


@app.post("/api/gate/{release}")
def run_gate(release: str) -> dict:
    if release not in assistant.RELEASES:
        raise HTTPException(404, "unknown release")
    return evals.gate(release)


@app.get("/api/grader")
def grader() -> dict:
    return grounding.audit()
