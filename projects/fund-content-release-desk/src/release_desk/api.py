import hashlib
import hmac
import secrets
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel, Field

from . import data
from .checks import audience, check
from .measure import evaluate, payback

app = FastAPI(title="Fund content release desk")
KEY = secrets.token_bytes(32)
PAGE = Path(__file__).parent / "static" / "index.html"


class Refused(Exception):
    def __init__(self, error: str, status: int = 409):
        self.error, self.status = error, status


@app.exception_handler(Refused)
def refused(_: Request, e: Refused):
    return JSONResponse({"error": e.error}, status_code=e.status)


@app.exception_handler(RequestValidationError)
def invalid(_: Request, e: RequestValidationError):
    first = e.errors()[0]
    return JSONResponse({"error": f"{first['loc'][-1]}: {first['msg']}"}, status_code=422)


class Draft(BaseModel):
    fund: str
    text: str = Field(min_length=1, max_length=4000)


class Approval(Draft):
    approver: str = Field(max_length=60)


class Send(Approval):
    stamp: str = Field(max_length=64)


class Workflow(BaseModel):
    items: float = Field(ge=0, le=1_000_000)
    minutes_saved: float = Field(ge=0, le=10_000)
    review_minutes: float = Field(ge=0, le=10_000)
    run_cost: float = Field(ge=0, le=1_000)
    build_weeks: float = Field(gt=0, le=104)


def known(fund: str) -> str:
    if fund not in data.FUNDS:
        raise Refused(f"fund: no fund called {fund}", 404)
    return fund


def stamp(d: Approval) -> str:
    body = "\x1f".join([d.fund, d.approver.strip(), d.text]).encode()
    return hmac.new(KEY, body, hashlib.sha256).hexdigest()


@app.get("/")
def page():
    return FileResponse(PAGE)


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/api/state")
def state():
    return {"as_of": data.AS_OF, "disclaimer": data.DISCLAIMER, "funds": data.FUNDS, "drafts": data.DRAFTS,
            "candidates": [{**c, **payback(**{k: c[k] for k in Workflow.model_fields})} for c in data.CANDIDATES]}


@app.post("/api/check")
def run_check(d: Draft):
    return {"findings": check(known(d.fund), d.text), "audience": audience(d.fund)}


@app.post("/api/approve")
def approve(d: Approval):
    found = check(known(d.fund), d.text)
    if found:
        raise Refused(f"Cannot approve: {len(found)} finding(s) still open.")
    if not d.approver.strip():
        raise Refused("approver: type your name to approve.", 422)
    return {"approver": d.approver.strip(), "stamp": stamp(d)}


@app.post("/api/send")
def send(d: Send):
    known(d.fund)
    if not hmac.compare_digest(d.stamp.encode(), stamp(d).encode()):
        raise Refused("Nothing was sent: this exact text has no approval. Approve it again.")
    to = audience(d.fund)
    return {"sent": len(to["send"]), "skipped": len(to["skip"]), "approver": d.approver.strip()}


@app.get("/api/eval/{release}")
def run_eval(release: int):
    if release not in (1, 2):
        raise Refused("release: choose 1 or 2", 404)
    return evaluate(release)


@app.post("/api/payback")
def run_payback(w: Workflow):
    return payback(**w.model_dump())
