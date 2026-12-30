from __future__ import annotations

import hashlib
import hmac
import json
import logging
import secrets
import time
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse, PlainTextResponse
from pydantic import BaseModel, Field

from . import engine
from .samples import SAMPLES

WEB = Path(__file__).parent / "web"
KEY = secrets.token_bytes(32)
log = logging.getLogger("uvicorn.error")
app = FastAPI(title="discovery-scope-desk", docs_url=None, redoc_url=None, openapi_url=None)


class Answer(BaseModel):
    volume: float | None = Field(None, gt=0, le=100_000, allow_inf_nan=False)
    minutes: float | None = Field(None, gt=0, le=480, allow_inf_nan=False)
    lane: Literal["auto", "approve", "person"] | None = None


class State(BaseModel):
    notes: str = Field(max_length=engine.MAX_NOTES)
    client: str = Field("the client", max_length=80)
    answers: dict[str, Answer] = Field(default_factory=dict, max_length=engine.MAX_LINES)
    chosen: list[int] | None = Field(None, max_length=engine.MAX_LINES)
    people: int = Field(1, ge=1, le=4)


class Approval(State):
    approver: str = Field(min_length=2, max_length=60, pattern=r"^[^\r\n#]*\S[^\r\n#]*$")


class Export(Approval):
    token: str = Field(max_length=64)


def run(s: State) -> dict:
    try:
        return engine.analyse(s.notes, {k: v.model_dump() for k, v in s.answers.items()}, s.chosen, s.people)
    except engine.NotesError as exc:
        raise HTTPException(422, str(exc)) from exc


def sign(s: State, r: dict, approver: str) -> str:
    seen = json.dumps([r["lines"], r["tasks"], r["chosen"], r["people"], s.client, approver], sort_keys=True)
    return hmac.new(KEY, seen.encode(), hashlib.sha256).hexdigest()


@app.middleware("http")
async def observe(request: Request, call_next):
    start = time.perf_counter()
    response = await call_next(request)
    response.headers["Cache-Control"] = "no-store"
    log.info("%s %s %s %.1fms", request.method, request.url.path, response.status_code,
             (time.perf_counter() - start) * 1000)
    return response


@app.exception_handler(RequestValidationError)
async def invalid(_: Request, exc: RequestValidationError):
    first = exc.errors()[0]
    where = ".".join(str(x) for x in first["loc"][1:]) or "request"
    return JSONResponse({"detail": f"{where}: {first['msg']}"}, 422)


@app.get("/health")
def health():
    return {"status": "ok", "samples": len(SAMPLES)}


@app.get("/api/samples")
def samples():
    return SAMPLES


@app.post("/api/analyse")
def analyse(s: State):
    return run(s)


@app.post("/api/approve")
def approve(s: Approval):
    r = run(s)
    if r["blockers"]:
        raise HTTPException(409, "Not ready to approve: " + " ".join(r["blockers"]))
    return {"token": sign(s, r, s.approver.strip())}


@app.post("/api/statement", response_class=PlainTextResponse)
def statement(s: Export):
    r = run(s)
    if r["blockers"] or not hmac.compare_digest(s.token.encode(), sign(s, r, s.approver.strip()).encode()):
        raise HTTPException(409, "The scope changed after it was approved, or was never approved. Approve it again.")
    return engine.statement(r, s.client, s.approver.strip())


@app.get("/{name}")
def asset(name: str):
    if name not in ("app.js", "style.css"):
        raise HTTPException(404, "not found")
    return FileResponse(WEB / name)


@app.get("/")
def index():
    return FileResponse(WEB / "index.html")
