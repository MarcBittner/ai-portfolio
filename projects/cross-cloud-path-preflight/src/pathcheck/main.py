"""Serves the page and the check. Nothing a visitor sends is stored, so a restart or a second visitor loses nothing."""

import json
import os
import threading
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles

from .plan import KEYS, NOT_FOLLOWED, READ, PlanError, load_sample
from .report import plan_of, record, report

MAX_BYTES = 4_000_000
WEB = Path(os.environ.get("WEB_DIST", Path(__file__).resolve().parents[2] / "web" / "dist"))

app = FastAPI(title="Cross-cloud path preflight", docs_url=None, redoc_url=None, openapi_url=None)
working = threading.BoundedSemaphore(2)


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/api/sample")
def sample():
    """The sample paths, and the lists the page uses to strip a visitor's plan before it is sent."""
    _, paths = load_sample()
    return {"paths": paths, "reads": {"types": sorted(READ), "keys": sorted(KEYS), "not_followed": NOT_FOLLOWED.pattern}}


async def body_of(request: Request) -> dict:
    raw = bytearray()
    async for part in request.stream():
        raw += part
        if len(raw) > MAX_BYTES:
            raise PlanError("This plan is larger than 4 MB after stripping. Check one workspace at a time.")
    try:
        doc = json.loads(raw)
    except (ValueError, RecursionError) as e:
        raise PlanError("The request is not readable JSON.") from e
    if not isinstance(doc, dict):
        raise PlanError("The request must be a JSON object.")
    return doc


def work(doc: dict, job):
    if not working.acquire(timeout=20):
        return None
    try:
        return job(plan_of(doc.get("plan")), doc.get("paths", []), doc.get("changes") or {})
    except PlanError:
        raise
    except (AttributeError, IndexError, KeyError, RecursionError, StopIteration, TypeError, ValueError) as e:
        raise PlanError("A value in this plan or edit has a form this check cannot read. Undo the last edit, or check that the file is complete.") from e
    finally:
        working.release()


async def answer(request: Request, job):
    out = await run_in_threadpool(work, await body_of(request), job)
    if out is None:
        return JSONResponse({"error": "Two other checks are running. Press the button again in a moment."}, status_code=429)
    return out


@app.post("/api/check")
async def check_plan(request: Request):
    return await answer(request, report)


@app.post("/api/record")
async def write_record(request: Request):
    return await answer(request, lambda *a: {"text": record(*a)})


@app.exception_handler(PlanError)
async def unreadable(_, e: PlanError):
    return JSONResponse({"error": str(e)}, status_code=422)


if WEB.is_dir():
    app.mount("/", StaticFiles(directory=WEB, html=True), name="web")
