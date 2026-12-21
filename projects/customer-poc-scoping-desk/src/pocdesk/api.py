from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from . import llm
from .charter import charter
from .discover import discover
from .samples import SAMPLES
from .tradestudy import study

STATIC = Path(__file__).parent / "static"
app = FastAPI(title="customer-poc-scoping-desk")


class Notes(BaseModel):
    text: str = Field(min_length=20, max_length=6000)
    pick: str | None = Field(default=None, pattern="^[ABCD]$")


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "samples": len(SAMPLES)}


@app.get("/api/samples")
def samples() -> list[dict]:
    return SAMPLES


def _run(body: Notes) -> tuple[dict, dict]:
    d = discover(body.text)
    if not d["facts"] and not d["constraints"]:
        raise HTTPException(422, "no discovery facts found in these notes")
    return d, study(d)


@app.post("/api/scope")
def scope(body: Notes) -> dict:
    d, ts = _run(body)
    f = llm.facts_for(ts, d)
    return {"discovery": d, "study": ts, "charter": charter(d, ts, body.pick), "facts": f, "summary_template": llm.template(f)}


@app.post("/api/assist")
def assist(body: Notes, request: Request) -> dict:
    d, ts = _run(body)
    visitor = request.headers.get("x-visitor-id") or (request.client.host if request.client else "")
    accepted, rejected, qr = llm.propose_questions(body.text, [q["question"] for q in d["open_questions"]], visitor)
    sr = llm.narrate(llm.facts_for(ts, d), visitor)
    return {"extra_questions": accepted, "rejected": rejected, "model": {"ran": qr.ok, "tier": qr.tier, "label": qr.label},
            "summary": {"text": sr.text, "tier": sr.tier, "label": sr.label}}


@app.get("/api/eval")
def evaluate() -> dict:
    from .evaluate import run
    return run()


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")
