"""HTTP front of the desk. It keeps nothing between requests except the sample lake."""
import tempfile
import threading
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Annotated, Literal

import duckdb
from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field, StringConstraints

from . import desk, model, repair, sample
from .lake import LakeError, connect, parse_terraform

STATIC = Path(__file__).parent / "static"
Name = Annotated[str, StringConstraints(max_length=63)]
MAX_BODY = 1_500_000


class Step(BaseModel):
    op: Literal["repair", "resume", "undo", "terraform", "batch"]
    table: Name
    option: Name = ""
    mapping: dict[Name, Name] = Field(default_factory=dict, max_length=40)
    stop_during: int | None = Field(None, ge=1, le=100)
    allow_set_aside: bool = False
    text: str = Field("", max_length=200_000)


class Work(BaseModel):
    table: Name = "hospital_beds"
    steps: list[Step] = Field(default_factory=list, max_length=40)


class Trial(Work):
    mapping: dict[Name, Name] = Field(default_factory=dict, max_length=40)


class Act(Work):
    step: Step


@asynccontextmanager
async def lifespan(app: FastAPI):
    with tempfile.TemporaryDirectory(prefix="lake-") as tmp:
        app.state.lake = Path(tmp)
        connect().close()
        sample.build(app.state.lake)
        parse_terraform(desk.sample_tf(app.state.lake, "hospital_beds"))
        yield


app = FastAPI(title="Lake drift repair desk", lifespan=lifespan)
# Memory stays flat however many visitors press at once: two replays run, the others wait their turn.
turn = threading.BoundedSemaphore(2)


@app.middleware("http")
async def limit(request: Request, call_next):
    size = request.headers.get("content-length", "0")
    if request.method == "POST" and (not size.isdigit() or int(size) > MAX_BODY
                                     or "transfer-encoding" in request.headers):
        return JSONResponse({"error": "That is more than this demo takes at once."}, 413)
    response = await call_next(request)
    response.headers["Cache-Control"] = "no-store" if request.url.path.startswith("/api") else "no-cache"
    return response


@app.exception_handler(LakeError)
async def lake_error(_, e: LakeError):
    return JSONResponse({"error": str(e)}, 422)


@app.exception_handler(duckdb.Error)
async def engine_error(_, e: duckdb.Error):
    return JSONResponse({"error": "The files could not be read with these settings. Your last step was not kept."}, 422)


@app.exception_handler(RequestValidationError)
async def bad_request(_, e: RequestValidationError):
    first = e.errors()[0]
    where = first["loc"][-1]
    text = {"text": "That text is too long: 200,000 characters at most.",
            "steps": "That is 40 steps, the most this demo keeps. Press Reset sample data."}
    return JSONResponse({"error": text.get(where, "The request was not understood.")}, 422)


def _dump(steps: list[Step]) -> list[dict]:
    return [s.model_dump(exclude_defaults=True) | {"op": s.op, "table": s.table} for s in steps]


@app.get("/health")
def health():
    return {"ok": True}


@app.post("/api/view")
def show(work: Work):
    with turn, desk.replay(_dump(work.steps), app.state.lake) as d:
        return desk.view(d, work.table, app.state.lake)


@app.post("/api/act")
def act(work: Act):
    steps = _dump([*work.steps, work.step])
    with turn, desk.replay(steps[:-1], app.state.lake) as d:
        before = {q: d.table(work.table).query(q) for q in d.table(work.table).queries}
        result = d.apply(steps[-1])
        return desk.view(d, work.table, app.state.lake) | {"steps": steps, "result": result, "before": before}


@app.post("/api/safe")
def safe(work: Work):
    """Runs every repair that needs no person, and only those."""
    steps = _dump(work.steps)
    with turn, desk.replay(steps, app.state.lake) as d:
        new = desk.safe_steps(d)
        for step in new:
            d.apply(step)
        return desk.view(d, work.table, app.state.lake) | {"steps": steps + new, "ran": [s["table"] for s in new]}


@app.post("/api/suggest")
def suggest(work: Work):
    # The model may take seconds, so it is asked after the replay slot is free again.
    with turn, desk.replay(_dump(work.steps), app.state.lake) as d:
        t = d.table(work.table)
        found, types = repair.suggest(t), t.definition().types()
    return model.choose(found, types) | {"found": found}


@app.post("/api/trials")
def try_repairs(work: Trial):
    with turn, desk.replay(_dump(work.steps), app.state.lake) as d:
        return repair.trials(d.table(work.table), work.mapping)


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


app.mount("/", StaticFiles(directory=STATIC), name="static")
