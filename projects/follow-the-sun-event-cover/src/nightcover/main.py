from collections import OrderedDict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field, ValidationError

from .model import InputError, Move, Scenario, read_tables, say, write_tables
from .planner import closers, given_up, plan, reasons
from .replay import replay
from .rules import SHAPES, Week, breaks
from .sample import sample

STATIC = Path(__file__).parent / "static"
MAX_BODY = 200_000

app = FastAPI(title="Event night cover")
# The machine is small: one plan at a time, the next visitor waits a moment. It is one fixed thread, not a lock,
# because the solver keeps memory for each thread it ran in.
_solver = ThreadPoolExecutor(max_workers=1)
_answers: OrderedDict[str, dict] = OrderedDict()


class Ask(BaseModel):
    scenario: Scenario
    moves: list[Move] = Field([], max_length=280)
    adopted: list[Move] | None = Field(None, max_length=280)


class Tables(BaseModel):
    scenario: Scenario
    events: str = Field(max_length=60_000)
    people: str = Field(max_length=60_000)
    incidents: str = Field(max_length=60_000)


@app.middleware("http")
async def limits(request: Request, call_next):
    if request.method == "POST":
        size = request.headers.get("content-length", "")
        if not size.isdigit():
            return JSONResponse({"detail": "The request has no length."}, 411)
        if int(size) > MAX_BODY:
            return JSONResponse({"detail": "This is too much text for one week. The limit is 200 KB."}, 413)
    response = await call_next(request)
    response.headers["Cache-Control"] = "no-store" if request.url.path.startswith("/api") else "no-cache"
    return response


@app.exception_handler(InputError)
async def wrong_input(_, e: InputError):
    text = str(e)
    return JSONResponse({"detail": text if text.endswith(".") else text + "."}, 422)


@app.exception_handler(RequestValidationError)
async def wrong_shape(_, e: RequestValidationError):
    first = dict(e.errors()[0])
    first["loc"] = first["loc"][1:]
    first["ctx"] = {k: str(v) for k, v in (first.get("ctx") or {}).items()}

    class One:
        errors = staticmethod(lambda: [first])

    return JSONResponse({"detail": say(One) + "."}, 422)


@app.exception_handler(ValidationError)
async def wrong_whole(_, e: ValidationError):
    return JSONResponse({"detail": say(e) + "."}, 422)


def _once(kind: str, ask: Ask, work):
    key = kind + ask.model_dump_json()

    def answer():
        if key not in _answers:
            _answers[key] = work()
            while len(_answers) > 60:
                _answers.popitem(last=False)
        return _answers[key]

    return _solver.submit(answer).result()


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/api/sample")
def get_sample():
    return sample()


@app.get("/api/shifts")
def shifts():
    return SHAPES


@app.post("/api/evaluate")
def evaluate(ask: Ask):
    w = Week(ask.scenario)
    return {**w.evaluate(ask.moves), "breaks": breaks(w, ask.moves)}


@app.post("/api/plan")
def make_plan(ask: Ask):
    def work():
        p = plan(ask.scenario, ask.adopted)
        return {**p, "moves": [m.model_dump() for m in p["moves"]],
                "reasons": reasons(ask.scenario, p["moves"]), "given_up": given_up(ask.scenario, p["moves"])}
    return _once("plan", ask, work)


@app.post("/api/closers")
def what_closes(ask: Ask):
    return _once("closers", ask, lambda: {"options": closers(ask.scenario, ask.moves, ask.adopted)})


@app.post("/api/replay")
def run_replay(ask: Ask):
    return {"before": replay(ask.scenario, []), "after": replay(ask.scenario, ask.moves)}


@app.post("/api/tables")
def tables(ask: Ask):
    return write_tables(ask.scenario)


@app.post("/api/read")
def read(t: Tables):
    new = read_tables(t.events, t.people, t.incidents)
    s = t.scenario
    return Scenario(week=s.week, settings=s.settings, **new)


@app.get("/")
def page():
    return FileResponse(STATIC / "index.html")


app.mount("/static", StaticFiles(directory=STATIC), name="static")
