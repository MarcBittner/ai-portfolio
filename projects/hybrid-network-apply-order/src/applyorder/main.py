import json
import threading
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.concurrency import run_in_threadpool
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.responses import FileResponse, JSONResponse, PlainTextResponse
from fastapi.staticfiles import StaticFiles

from .plan import InputError
from .report import analyse, runbook
from .sample import load

STATIC = Path(__file__).parent / "static"
MAX_BODY = 8_000_000

app = FastAPI(title="Hybrid network apply order")
app.add_middleware(GZipMiddleware, minimum_size=2000)
# Two answers at a time keeps the memory of a small machine and leaves /health free to reply.
turns = threading.BoundedSemaphore(2)


@app.exception_handler(InputError)
async def explain(request, err):
    return JSONResponse({"error": str(err)}, status_code=422)


async def body_of(request: Request):
    raw = bytearray()
    async for chunk in request.stream():
        raw += chunk
        if len(raw) > MAX_BODY:
            raise InputError("That is more than 8 MB. Plan the network on its own, or plan with -target.")
    try:
        body = json.loads(raw)
    except (ValueError, RecursionError):
        raise InputError("The request is not valid JSON.") from None
    if not isinstance(body, dict) or not isinstance(body.get("plans"), dict):
        raise InputError("Send plans, by workspace name, and the site file.")
    strings = lambda v: isinstance(v, list) and all(isinstance(x, str) for x in v)  # noqa: E731
    edits, order, run = body.get("edits") or [], body.get("order") or None, body.get("run") or None
    ok_run = run is None or isinstance(run, dict) and strings(run.get("done") or []) and isinstance(run.get("failed") or "", str)
    if not strings(edits) or len(edits) > 6 or not (order is None or strings(order)) or not ok_run:
        raise InputError("The edits, the order and the steps done must be lists of step names.")
    return {"plans": body["plans"], "site": body.get("site") or "", "edits": list(dict.fromkeys(edits)), "order": order}, run


def in_turn(work, **args):
    with turns:
        try:
            return work(**args)
        except RecursionError:
            raise InputError("The plans are nested too deeply to read.") from None


@app.middleware("http")
async def not_for_shared_caches(request, call_next):
    response = await call_next(request)
    if request.url.path.startswith("/api/"):
        response.headers["Cache-Control"] = "private, no-store"
    return response


@app.get("/health")
async def health():
    return {"status": "ok"}


@app.get("/api/sample")
def sample(recut: bool = False):
    """With `recut`, the AWS plan Terraform made after the route was written as two halves."""
    plans, site = load("aws-split" if recut else "aws", "azure")
    return {"plans": {"aws": plans.pop("aws-split") if recut else plans["aws"], "azure": plans["azure"]}, "site": site}


@app.post("/api/solve")
async def solve_it(request: Request):
    args, run = await body_of(request)
    return JSONResponse(await run_in_threadpool(in_turn, analyse, run=run, **args))


@app.post("/api/runbook")
async def write_runbook(request: Request):
    args, _ = await body_of(request)
    return PlainTextResponse(await run_in_threadpool(in_turn, runbook, **args), media_type="text/markdown; charset=utf-8")


@app.get("/")
def page():
    return FileResponse(STATIC / "index.html", headers={"Cache-Control": "no-cache"})


app.mount("/static", StaticFiles(directory=STATIC), name="static")
