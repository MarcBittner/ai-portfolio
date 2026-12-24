import difflib
import os
import threading
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import model
from .engine import DrillError, drill
from .release import Release, ReleaseError, parse
from .repair import by_rules, check_proposal
from .report import Pause, full, record, refusals

SAMPLES = {p.stem: p.read_text() for p in sorted((Path(__file__).parent / "samples").glob("*.sql"))}
app = FastAPI(title="Posting release sign-off")
MAX_BODY = 100_000
_sample_results: dict[str, dict] = {}
# One at a time: two drills in one process fight over the interpreter lock and both take several times longer.
_slots = threading.BoundedSemaphore(1)
# Fewer than the threads the server has, so that a queue of drills cannot take the last one.
_waiting = threading.BoundedSemaphore(20)


class File(BaseModel):
    text: str


class PauseIn(BaseModel):
    arrivals: float = Field(900, ge=0, le=1_000_000)
    capacity: float = Field(1500, gt=0, le=1_000_000)
    minutes: float = Field(12, ge=0, le=1440)
    limit: float = Field(45, ge=0, le=1440)


class SignOff(File):
    plan: Literal["rolling", "drain"]
    pause: PauseIn | None = None  # only drain and switch looks at it


@app.exception_handler(ReleaseError)
@app.exception_handler(DrillError)
def unusable(_: Request, e: Exception) -> JSONResponse:
    return JSONResponse({"detail": str(e)}, 422)


@app.exception_handler(RequestValidationError)
def wrong_input(_: Request, e: RequestValidationError) -> JSONResponse:
    first = e.errors()[0]
    return JSONResponse({"detail": f"{first['loc'][-1]}: {first['msg']}"}, 422)


@app.middleware("http")
async def limit_size(request: Request, call_next):
    size = request.headers.get("content-length", "0")
    if request.method == "POST" and (not size.isdigit() or int(size) > MAX_BODY or "content-length" not in
                                     request.headers):
        return JSONResponse({"detail": "The request is too large for a release file."}, 413)
    return await call_next(request)


@contextmanager
def slot() -> Iterator[None]:
    busy = HTTPException(429, "Other drills are running. Try again in a moment.")
    if not _waiting.acquire(blocking=False):
        raise busy
    try:
        got = _slots.acquire(timeout=30)
    finally:
        _waiting.release()
    if not got:
        raise busy
    try:
        yield
    finally:
        _slots.release()


def _drill(text: str) -> dict:
    # Only the samples are remembered. What a visitor sends is gone when the answer is out.
    if text in _sample_results:
        return _sample_results[text]
    with slot():
        result = full(drill(parse(text)))
    if text in SAMPLES.values():
        _sample_results[text] = result
    return result


def _diff(before: Release, after: Release) -> list[dict]:
    kinds = {"+": "add", "-": "del", " ": "same"}
    lines = list(difflib.unified_diff(before.text().splitlines(), after.text().splitlines(), lineterm="", n=2))[2:]
    return [{"kind": "gap", "text": ""} if x.startswith("@@") else {"kind": kinds[x[0]], "text": x[1:]}
            for x in lines]


@app.get("/health")
async def health() -> dict:
    return {"status": "ok"}


@app.get("/api/samples")
def samples() -> dict:
    return {"samples": [{"id": k, "title": parse(v).title, "text": v} for k, v in SAMPLES.items()],
            "model": model.available()}


@app.post("/api/drill")
def run_drill(body: File) -> dict:
    return _drill(body.text)


@app.post("/api/pause")
def pause(body: PauseIn) -> dict:
    return Pause(**body.model_dump()).judge()


@app.post("/api/repair")
def repair(body: File) -> dict:
    release = parse(body.text)
    with slot():
        result = drill(release)
    if result.passes():
        raise HTTPException(409, "Nothing to repair: every case already passes.")
    rejected = ""
    try:
        failures = [f"{result.titles()[r]}: {w}" for r, w in
                    {r: w for seen in result.seen.values() for r, w in seen.items()}.items()]
        parts, label = model.propose(release, failures)
        with slot():
            fixed, after, why = check_proposal(release, parts)
        if fixed and after:
            return {"source": "model", "label": label, "text": fixed.text(), "diff": _diff(release, fixed),
                    "edits": [], "summary": str(parts.get("summary", ""))[:400], "note": "",
                    "result": full(after)}
        rejected = f"The model's repair was thrown out because {why}."
    except model.ModelUnavailable as e:
        rejected = f"The model was not used: {e}."
    with slot():
        found = by_rules(release)
        if not found:
            return {"source": "none", "label": "No repair found", "text": body.text, "diff": [], "edits": [],
                    "summary": "", "note": rejected, "result": None}
        fixed, edits, after = found
        return {"source": "rules", "label": "Built-in rules, no model", "text": fixed.text(),
                "diff": _diff(release, fixed), "edits": [{"title": e.title, "why": e.why} for e in edits],
                "summary": "", "note": rejected, "result": full(after)}


@app.post("/api/signoff")
def sign_off(body: SignOff) -> dict:
    how = Pause(**body.pause.model_dump()) if body.pause else Pause()
    with slot():
        result = drill(parse(body.text))
    reasons = refusals(result, body.plan, how)
    if reasons:
        raise HTTPException(409, {"message": "Not signed off. The release stays on hold.", "reasons": reasons})
    return record(body.text, result, body.plan, how)


_dist = Path(os.environ.get("WEB_DIST", Path(__file__).parents[2] / "web" / "dist"))
if _dist.is_dir():
    app.mount("/", StaticFiles(directory=_dist, html=True))
