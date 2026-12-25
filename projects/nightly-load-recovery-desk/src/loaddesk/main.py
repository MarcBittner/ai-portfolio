from datetime import datetime
from pathlib import Path
from threading import BoundedSemaphore
from typing import Annotated, Literal

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field, StringConstraints

from . import sample, warehouse
from .inputs import InputError, parse_rows, parse_run, parse_runbook
from .planner import handover, make_plan

MAX_BODY = 1_500_000
# Each run holds one in-memory warehouse; two at a time fit the memory the container is given.
_slots = BoundedSemaphore(2)

app = FastAPI(title="Nightly Load Recovery Desk")
Text = Annotated[str, StringConstraints(max_length=400_000)]
Clock = Annotated[str, StringConstraints(pattern=r"^\d{4}-\d\d-\d\dT\d\d:\d\d$")]


class PlanIn(BaseModel):
    runbook: Text
    run: Text
    rows: Text = ""
    now: Clock
    workers: int = Field(ge=1, le=16)
    accept: list[Annotated[str, StringConstraints(max_length=200)]] = Field(default=[], max_length=200)


class RunIn(BaseModel):
    strategy: Literal["nothing", "red", "all", "plan"]
    now: Literal["2026-03-18T06:40", "2026-03-18T07:10", "2026-03-18T07:40", "2026-03-18T08:10"]
    workers: int = Field(ge=1, le=4)
    set_aside: bool
    accept: list[Literal["sync_erp_orders"]] = Field(default=[], max_length=2)


@app.middleware("http")
async def limits(request: Request, call_next):
    # A POST that hides its size is refused, so the limit cannot be stepped around.
    size = request.headers.get("content-length", "0" if request.method != "POST" else "")
    if not size.isdigit() or int(size) > MAX_BODY:
        return JSONResponse({"error": "That is more than 1.5 MB, or its size is not given. Paste one night only.", "where": ""}, 413)
    response = await call_next(request)
    response.headers["Cache-Control"] = "no-store" if request.url.path.startswith("/api/") else "no-cache"
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Content-Security-Policy"] = "default-src 'self'; style-src 'self' 'unsafe-inline'"
    return response


@app.exception_handler(InputError)
def wrong_input(_, e: InputError):
    return JSONResponse({"error": str(e), "where": e.where}, 422)


@app.exception_handler(RequestValidationError)
def wrong_request(_, e: RequestValidationError):
    field = str(e.errors()[0]["loc"][-1]) if e.errors() else ""
    known = {"now": "The time now must be a date and a time.", "workers": "Workers must be a number from 1 to 16.",
             "runbook": "The runbook is longer than 400,000 characters.",
             "run": "The run is longer than 400,000 characters.",
             "rows": "The row counts are longer than 400,000 characters."}
    return JSONResponse({"error": known.get(field, "The request could not be read."), "where": field}, 422)


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/api/sample")
def get_sample():
    return {"runbook": sample.RUNBOOK, "run": sample.RUN, "rows": sample.ROWS, "now": sample.NOW,
            "bad_line": warehouse.bad_line()}


@app.post("/api/plan")
def plan(body: PlanIn):
    runbook = parse_runbook(body.runbook)
    try:
        now = datetime.fromisoformat(body.now)
    except ValueError:
        raise InputError("now", "The time now must be a real date and time.") from None
    made = make_plan(runbook, parse_run(body.run), parse_rows(body.rows), now, body.workers, set(body.accept))
    return made | {"note": handover(made)}


@app.post("/api/run")
def run(body: RunIn):
    with _slots:
        return warehouse.run(body.strategy, body.now, body.workers, body.set_aside, set(body.accept))


app.mount("/", StaticFiles(directory=Path(__file__).parent / "static", html=True))
