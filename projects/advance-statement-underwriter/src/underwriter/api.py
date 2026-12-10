"""FastAPI service and one-page UI. State is in memory."""

from __future__ import annotations

import time
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from underwriter import __version__, engine, evaluate, llm, samples, suggest

STATIC = Path(__file__).parent / "static"
app = FastAPI(title="Cash advance statement underwriter", version=__version__)
_audit: list[dict] = []


class Statement(BaseModel):
    text: str = Field(max_length=60_000)


class Underwrite(Statement):
    confirmed: dict[int, str] = {}


class Approve(Underwrite):
    reviewer: str = Field(min_length=1, max_length=60)


def _parse(text: str) -> dict:
    try:
        return engine.parse(text)
    except engine.BadStatement as exc:
        raise HTTPException(422, str(exc)) from exc


def _underwrite(req: Underwrite) -> dict:
    st = _parse(req.text)
    try:
        return engine.underwrite(st, req.confirmed)
    except engine.BadStatement as exc:
        raise HTTPException(422, str(exc)) from exc


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "version": __version__, "cases": len(samples.CASES), "gateway": llm.configured()}


@app.get("/api/cases")
def cases() -> list[dict]:
    return samples.CASES


@app.post("/api/underwrite")
def underwrite(req: Underwrite) -> dict:
    return _underwrite(req)


@app.post("/api/suggest")
def suggest_labels(req: Statement, request: Request) -> dict:
    fwd = request.headers.get("x-forwarded-for", "").split(",")[0].strip()
    return suggest.suggest(_parse(req.text), fwd or (request.client.host if request.client else ""))


@app.post("/api/approve")
def approve(req: Approve) -> dict:
    # the offer is recomputed here so the browser cannot send its own figures
    result = _underwrite(req)
    if result["decision"] != "OFFER":
        raise HTTPException(409, f"nothing to approve: the decision is {result['decision']}")
    o = result["offer"]
    entry = {
        "at": time.strftime("%H:%M:%S", time.gmtime()), "business": result["business"], "reviewer": req.reviewer,
        "advance": o["advance"], "lines_labelled_by_person": len(req.confirmed), "simulated": True,
        "crm_note": f"{result['business']}: stage -> Offer ready. Advance ${o['advance']:,}, payback ${o['payback']:,}, daily debit ${o['daily_debit']:,}.",
        "email_draft": f"Subject: Your funding offer\n\nHi,\n\nWe can offer {result['business']} ${o['advance']:,}, repaid as ${o['daily_debit']:,} per business day "
                       f"(${o['payback']:,} in total). Reply to this email with any questions.",
    }
    _audit.append(entry)
    del _audit[:-50]
    return entry


@app.get("/api/audit")
def audit() -> list[dict]:
    return _audit[-20:]


@app.get("/api/eval")
def get_eval() -> dict:
    return evaluate.run()


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")
