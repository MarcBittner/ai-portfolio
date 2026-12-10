from __future__ import annotations

import os
from datetime import UTC, datetime
from functools import lru_cache
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel, Field

from . import job, llm
from .estate import BY_KEY, ENVIRONMENTS, STANDARD

STATIC = Path(__file__).parent / "static"
MAX_BODY = 200_000

app = FastAPI(title="daily-restore-alert-evidence", docs_url=None, redoc_url=None)


class RunIn(BaseModel):
    faults: dict[str, list[str]] = Field(default_factory=dict, max_length=10)


class NoteIn(RunIn):
    environment: str
    check: str


class VerifyIn(BaseModel):
    records: list[dict] = Field(max_length=200)


@app.middleware("http")
async def _limit_body(request: Request, call_next):
    length = request.headers.get("content-length", "0")
    if not length.isdigit() or int(length) > MAX_BODY:
        return JSONResponse({"detail": "request too large"}, status_code=413)
    return await call_next(request)


def _today() -> str:
    return datetime.now(UTC).date().isoformat()


def _run(faults: dict) -> dict:
    try:
        return job.run_day(_today(), faults)
    except job.BadInput as err:
        raise HTTPException(422, str(err)) from err


@app.get("/health")
def health():
    return {"status": "ok", "environments": len(ENVIRONMENTS), "llm_gateway": bool(os.environ.get("LLM_GATEWAY_URL"))}


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


@app.get("/api/setup")
def setup():
    return {"standard": STANDARD, "checks": job.CHECKS, "samples": job.SAMPLES,
            "faults": {k: {"check": c, "label": label} for k, (c, label) in job.FAULTS.items()}}


@app.post("/api/run")
def run(body: RunIn):
    report = _run(body.faults)
    return {**report, "history": job.history(report["day"], body.faults)}


@app.post("/api/oscal")
def oscal(body: RunIn):
    return job.oscal(_run(body.faults))


@app.post("/api/verify")
def verify(body: VerifyIn):
    return job.verify(body.records)


@app.post("/api/note")
def note(body: NoteIn, request: Request):
    report = _run(body.faults)
    record = next((r for r in report["records"] if r["environment"] == body.environment and r["check"] == body.check), None)
    if record is None or record["status"] == "pass":
        raise HTTPException(404, "that check did not fail")
    visitor = request.headers.get("x-forwarded-for", request.client.host if request.client else "").split(",")[0].strip()
    out = llm.draft(BY_KEY[body.environment].name, job.CHECKS[body.check]["title"], record["problems"], record["runbook_steps"], visitor)
    return {"text": out.text, "tier": out.tier, "label": out.label, "used_model": out.used_model}


@lru_cache(maxsize=1)
def _evaluation() -> dict:
    return job.evaluate()


@app.get("/api/eval")
def evaluation():
    return _evaluation()
