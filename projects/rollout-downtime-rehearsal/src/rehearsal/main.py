"""HTTP API and static files. The server keeps nothing between two requests."""

import difflib
import os
import time
from functools import cache
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field
from starlette.exceptions import HTTPException

from . import samples as sample_data
from .advise import Case, acceptable, findings, fix, verdict
from .bootlog import read_boot_log
from .facts import Facts, Release
from .manifests import BundleError
from .simulate import give_up_at

MAX_BODY = 400_000
PATIENCE_S = 15
LOST = """<!doctype html><html lang="en"><meta name="viewport" content="width=device-width">
<title>No such page</title><body style="font:16px system-ui;padding:24px">
<h1>There is no page at this address</h1><p><a href="/">Open the rollout rehearsal</a></p>"""

app = FastAPI(title="Rollout downtime rehearsal")


class Change(BaseModel):
    model_config = ConfigDict(extra="forbid")

    live: str = Field(max_length=60_000)
    proposed: str = Field(max_length=60_000)
    facts: Facts
    release: Release = Release()
    hour: int = Field(ge=0, le=23)
    next_deploy: bool = False

    @property
    def before(self) -> str:
        return self.proposed if self.next_deploy else self.live


class FixRequest(Change):
    only: str | None = Field(default=None, max_length=40)


class BootLog(BaseModel):
    text: str = Field(max_length=100_000)


@app.middleware("http")
async def refuse_large_bodies(request: Request, call_next):
    if request.method == "POST":
        length = request.headers.get("content-length", "")
        if not length.isdigit():
            return JSONResponse({"detail": "Send a Content-Length."}, 411)
        if int(length) > MAX_BODY:
            return JSONResponse({"detail": "That text is too long to rehearse."}, 413)
    return await call_next(request)


@app.exception_handler(BundleError)
async def bundle_error(_: Request, error: BundleError):
    return JSONResponse({"detail": str(error)}, 422)


@app.exception_handler(RequestValidationError)
async def validation_error(_: Request, error: RequestValidationError):
    first = error.errors()[0]
    where = " ".join(str(part) for part in first["loc"][1:]) or "request"
    return JSONResponse({"detail": f"{where}: {first['msg']}"}, 422)


@app.exception_handler(HTTPException)
async def http_error(request: Request, error: HTTPException):
    if error.status_code == 404 and not request.url.path.startswith("/api/"):
        return HTMLResponse(LOST, 404)
    return JSONResponse({"detail": error.detail}, error.status_code, headers=error.headers)


@app.get("/health")
async def health():
    return {"status": "ok"}


@cache
def queue() -> list[dict]:
    out = []
    for sample in sample_data.samples():
        case = Case(sample["live"], sample["proposed"], Facts(**sample["facts"]), Release())
        good = [acceptable(case.at(rps), case.facts, case.release) for rps in case.facts.traffic]
        status = ["ship" if ok else "wait" if any(good) else "hold" for ok in good]
        out.append({**sample, "facts": case.facts.model_dump(), "status_by_hour": status})
    return out


@app.get("/api/samples")
def get_samples():
    return {"pull_requests": queue(), "release": Release().model_dump()}


@app.post("/api/rehearse")
def post_rehearse(change: Change):
    give_up_at.set(time.monotonic() + PATIENCE_S)
    case = Case(change.before, change.proposed, change.facts, change.release)
    rps = change.facts.traffic[change.hour]
    decision = verdict(case, change.hour)
    good = decision.pop("good")
    result = case.at(rps)
    notes = list(case.after.notes)
    if case.after.has_pdb:
        notes.append("A PodDisruptionBudget does not slow a rollout down. Only maxUnavailable and maxSurge do.")
    return {
        "name": case.after.name,
        "rps": rps,
        "verdict": decision,
        "hours": [
            {"hour": hour, "rps": r, "ok": good[hour], "failed": case.at(r).failed}
            for hour, r in enumerate(change.facts.traffic)
        ],
        "findings": [
            {key: value for key, value in vars(f).items() if key != "edits"} for f in findings(case, rps)
        ],
        "result": vars(result),
        "notes": notes,
        "diff": list(
            difflib.unified_diff(
                change.live.splitlines(), change.proposed.splitlines(), "running now", "this change", lineterm=""
            )
        ),
    }


@app.post("/api/fix")
def post_fix(change: FixRequest):
    give_up_at.set(time.monotonic() + PATIENCE_S)
    rps = change.facts.traffic[change.hour]
    return {"proposed": fix(change.before, change.proposed, change.facts, change.release, rps, change.only)}


@app.post("/api/boot-log")
def post_boot_log(log: BootLog):
    return read_boot_log(log.text)


dist = Path(os.environ.get("WEB_DIST", Path(__file__).resolve().parents[2] / "web" / "dist"))
if dist.is_dir():
    app.mount("/", StaticFiles(directory=dist, html=True))
