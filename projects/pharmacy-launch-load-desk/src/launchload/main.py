import json
import os
import threading
import time
from collections import OrderedDict, deque
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.concurrency import run_in_threadpool
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import note
from .engine import describe, plan, search
from .model import Scenario

SAMPLE = json.loads((Path(__file__).parent / "sample.json").read_text())
MAX_BODY = 200_000
MODEL_CALLS, MODEL_WINDOW = 40, 600
WEB = Path(os.environ.get("WEB_DIST", Path(__file__).parents[2] / "web" / "dist"))
KINDS = {"steps": "Step", "teams": "Team", "items": "Work item"}
# The labels of the page, so that a message names the field a visitor sees.
LABELS = {
    "weekly_volume": "Prescriptions a week today", "growth_pct": "Growth a week, %", "reserve_pct": "Keep free at each step, %",
    "untested_pct": "Untested fixes count at, %", "late_cost": "Cost per late prescription, $", "limit": "Limit a week",
    "share_pct": "Of today's prescriptions, %", "upkeep_pct": "Upkeep, %", "volume": "Prescriptions a week",
    "ramp_weeks": "Weeks to full volume", "margin": "Margin per prescription, $", "delay_cost": "Cost per week late, $",
    "gain": "Raises the limit by", "upkeep_cut": "Cuts upkeep by, points", "tested_pct": "Test result, % of expected",
    "max_people": "Most people per team", "test_weeks": "Test weeks after the build", "effort": "Engineer-weeks per team"}

busy = threading.Semaphore(2)
notes: OrderedDict[str, dict] = OrderedDict()
calls: deque[float] = deque()


@asynccontextmanager
async def lifespan(_: FastAPI):
    Scenario.model_validate(SAMPLE)
    yield


app = FastAPI(title="Pharmacy launch load desk", lifespan=lifespan)


class Ask(BaseModel):
    scenario: Scenario


class PlanAsk(Ask):
    order: list[str] = Field(max_length=20)
    hold: bool

    def checked(self) -> "PlanAsk":
        if sorted(self.order) != sorted(i.id for i in self.scenario.items):
            raise HTTPException(422, "The order must name each work item exactly once.")
        return self


@app.middleware("http")
async def limits(request: Request, call_next):
    if request.method == "POST":
        size = request.headers.get("content-length", "")
        if not size.isdigit():
            return JSONResponse({"error": "Send the size of the request."}, 411)
        if int(size) > MAX_BODY:
            return JSONResponse({"error": "That is too much data for one plan."}, 413)
    response = await call_next(request)
    if request.url.path.startswith("/assets/"):
        response.headers["Cache-Control"] = "public, max-age=31536000, immutable"
    else:
        response.headers["Cache-Control"] = "no-store"
    return response


@app.exception_handler(HTTPException)
async def refused(_: Request, e: HTTPException):
    return JSONResponse({"error": str(e.detail)}, e.status_code)


@app.exception_handler(Exception)
async def broken(_: Request, e: Exception):
    return JSONResponse({"error": "The plan could not be worked out. Your numbers are still in this browser."}, 500)


@app.exception_handler(RequestValidationError)
async def wrong_input(_: Request, e: RequestValidationError):
    err = e.errors()[0]
    loc = [x for x in err["loc"] if x not in ("body", "scenario")]
    where = []
    data = e.body.get("scenario") if isinstance(e.body, dict) else None
    if len(loc) > 1 and loc[0] in KINDS and isinstance(loc[1], int):
        try:
            name = data[loc[0]][loc[1]]["name"]
        except (KeyError, IndexError, TypeError):
            name = ""
        where.append(f"{KINDS[loc[0]]} {loc[1] + 1}" + (f" ({name[:60]})" if isinstance(name, str) and name else ""))
        loc = loc[2:]
    where += [LABELS.get(x, str(x).replace("_", " ")) for x in loc]
    text = err["msg"].removeprefix("Value error, ").replace("Input should", "should").replace("String should", "should")
    if err["type"] == "json_invalid":
        where, text = [], "That is not valid JSON"
    message = f"{', '.join(where)}: {text}." if where else f"{text[0].upper()}{text[1:]}."
    return JSONResponse({"error": message}, 422)


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/api/sample")
def sample():
    return SAMPLE


@app.post("/api/plan")
def make_plan(ask: PlanAsk):
    ask.checked()
    return plan(ask.scenario, ask.order, ask.hold)


@app.post("/api/search")
def find_plan(ask: Ask):
    with busy:
        order, tried = search(ask.scenario)
    return {**plan(ask.scenario, order, True), "tried": tried}


def model_allowed() -> bool:
    now = time.monotonic()
    while calls and calls[0] < now - MODEL_WINDOW:
        calls.popleft()
    if len(calls) >= MODEL_CALLS:
        return False
    calls.append(now)
    return True


@app.post("/api/note")
async def write_note(ask: PlanAsk):
    s = ask.checked().scenario
    both = await run_in_threadpool(
        lambda: (describe(s, [i.id for i in s.items], False, False), describe(s, ask.order, ask.hold)))
    f = note.facts(s, *both)
    key = json.dumps(f, sort_keys=True)
    if key in notes:
        return notes[key]
    connected = bool(os.environ.get("LLM_GATEWAY_URL"))
    allowed = connected and model_allowed()
    out = await note.write(f, note.gateway if allowed else None)
    if connected and not allowed:
        out["reason"] = "Too many notes were asked for in the last ten minutes"
    if out["source"] == "model":
        notes[key] = out
        if len(notes) > 64:
            notes.popitem(last=False)
    return out


if WEB.is_dir():
    app.mount("/assets", StaticFiles(directory=WEB / "assets"), name="assets")

    @app.get("/")
    def page():
        return FileResponse(WEB / "index.html")
