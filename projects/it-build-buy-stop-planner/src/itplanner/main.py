"""Works out plans. Each call carries all it needs, so nothing a visitor enters is kept."""
import os
from pathlib import Path
from threading import BoundedSemaphore

from fastapi import FastAPI, Request
from fastapi.concurrency import run_in_threadpool
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from . import note, sample
from .model import Inputs
from .solve import TooSlow, compare, solve
from .table import TableError, read_items

app = FastAPI(title="Build, buy or stop", docs_url=None, redoc_url=None)
cap = note.DayCap(int(os.environ.get("LLM_DAY_CAP", "200")))
# One search uses a whole core, so a second visitor waits instead of slowing both.
turn = BoundedSemaphore(1)
MAX_BODY = 2_000_000


class CompareRequest(BaseModel):
    inputs: Inputs
    item: str


class TableRequest(BaseModel):
    csv: str


@app.middleware("http")
async def small_bodies_only(request: Request, call_next):
    length = request.headers.get("content-length", "")
    if request.method == "POST" and (not length.isdigit() or int(length) > MAX_BODY):
        return JSONResponse({"reason": "This list is too large to send."}, 413)
    return await call_next(request)


@app.exception_handler(RequestValidationError)
def bad_input(_: Request, error: RequestValidationError):
    first = error.errors()[0]
    where = " ".join(str(x + 1 if isinstance(x, int) else x) for x in first["loc"] if x not in ("body", "inputs")).replace("_", " ")
    text = first["msg"].removeprefix("Value error, ")
    return JSONResponse({"reason": f"{where}: {text}" if where else text}, 422)


@app.exception_handler(TooSlow)
def too_slow(_: Request, __: TooSlow):
    return JSONResponse({"reason": "This list is too large to solve in a few seconds. Remove some requests or options."}, 422)


@app.exception_handler(TableError)
def bad_table(_: Request, error: TableError):
    return JSONResponse({"reason": str(error)}, 422)


# Async, so that waiting searches cannot take every worker thread away from it.
@app.get("/health")
async def health():
    return {"ok": True}


@app.get("/api/sample")
def get_sample():
    return {"inputs": sample.inputs(), "csv": sample.CSV, "model": note.configured()}


@app.post("/api/plan")
def plan(inputs: Inputs):
    with turn:
        return solve(inputs)


@app.post("/api/compare")
def ways(req: CompareRequest):
    if req.item not in [i.id for i in req.inputs.items]:
        return JSONResponse({"reason": "This request is not in the list."}, 422)
    with turn:
        return compare(req.inputs, req.item)


@app.post("/api/table")
def table(req: TableRequest):
    return read_items(req.csv)


@app.post("/api/note")
async def write_note(inputs: Inputs):
    made = await run_in_threadpool(plan, inputs)
    rules = note.by_rules(made, inputs.budget)
    if not note.configured():
        return {"text": rules, "by": "Written by rules. No language model is connected."}
    if not cap.take():
        return {"text": rules, "by": "Written by rules. The model's calls for today are used up."}
    try:
        text, label = await note.reword(rules)
    except note.Unavailable:
        return {"text": rules, "by": "Written by rules. The model did not answer."}
    fault = note.fault(text, rules, made)
    if fault:
        return {"text": rules, "by": f"Written by rules. The model's version was thrown away: {fault}."}
    return {"text": text, "by": f"Reworded by {label}. Code checked its numbers and each request's decision and month against the plan."}


dist = Path(os.environ.get("WEB_DIST", Path(__file__).resolve().parents[2] / "web" / "dist"))
if dist.is_dir():
    app.mount("/", StaticFiles(directory=dist, html=True), name="web")
