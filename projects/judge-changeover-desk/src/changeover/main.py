import os
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse, PlainTextResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import note, sample, table
from .desk import BATCH, Desk, Run, State
from .rules import order_of

app = FastAPI(title="Judge changeover desk", docs_url=None, redoc_url=None, openapi_url=None)
cap = note.DayCap(int(os.environ.get("LLM_DAY_CAP", "300")))
MAX_BODY = 2_000_000
TOO_BIG = "That is more than 1 MB of scores. Paste fewer weeks."


class OnCell(BaseModel):
    state: State = State()
    cell: str = Field(max_length=130)
    timeout: bool = False
    customer: str | None = Field(None, max_length=60)


@app.middleware("http")
async def guard(request: Request, call_next):
    if int(request.headers.get("content-length") or 0) > MAX_BODY:
        return JSONResponse({"detail": TOO_BIG}, 413)
    reply = await call_next(request)
    if request.url.path.startswith("/api/"):
        reply.headers["Cache-Control"] = "private, no-store"
    return reply


@app.exception_handler(table.BadTable)
async def bad_table(_, error: table.BadTable):
    return JSONResponse({"detail": str(error)}, 422)


@app.exception_handler(RequestValidationError)
async def bad_request(_, error: RequestValidationError):
    first = error.errors()[0]
    where = ".".join(str(x) for x in first["loc"][1:])
    if first["type"] == "string_too_long" and where.endswith("csv"):
        return JSONResponse({"detail": TOO_BIG}, 422)
    return JSONResponse({"detail": f"{where or 'request'}: {first['msg']}"}, 422)


@app.get("/health")
def health():
    return {"ok": True}


def find(body: OnCell) -> tuple[Desk, dict]:
    desk = Desk(body.state)
    if body.cell not in desk.judged:
        raise HTTPException(404, "This skill is not in the scores.")
    return desk, desk.judged[body.cell]


@app.post("/api/desk")
def view(state: State):
    return Desk(state).view()


@app.post("/api/detail")
def detail(body: OnCell):
    return find(body)[0].detail(body.cell)


@app.post("/api/trial")
def trial(state: State):
    return Desk(state).trial()


@app.post("/api/run")
def run(body: OnCell):
    """One batch of a scoring run. The reply carries the new state; the same request twice gives the same reply."""
    desk, got = find(body)
    if not desk.sample:
        raise HTTPException(409, "No scoring service is connected to your own scores. Download the list instead.")
    if not got["job"] or not got["job"]["todo"]:
        raise HTTPException(409, "There is nothing left to score here.")
    done, todo, kind = desk.partial.get(body.cell, 0), got["job"]["todo"], got["job"]["kind"]
    batch = BATCH if todo > BATCH else max(1, todo // 2)
    if body.timeout and done >= batch:
        raise HTTPException(424, f"The scoring service timed out after {done} of {todo}. Those {done} are kept and the page "
                                 "has not moved. Press again: only the missing scores are asked for.")
    done = min(todo, done + (batch if body.timeout else BATCH))
    runs = list(body.state.runs)
    if body.cell in desk.partial:  # the unfinished run goes on; finished ones stay in the list
        runs.remove(next(r for r in reversed(runs) if r.cell == body.cell and r.kind == kind))
    state = body.state.model_copy(update={"runs": [*runs, Run(cell=body.cell, kind=kind, done=done)]})
    return {"state": state, "done": done, "todo": todo}


@app.post("/api/missing")
def missing(body: OnCell):
    """The scores a run would ask for, as a table to fill in and paste back."""
    _, got = find(body)
    if not got["job"]:
        raise HTTPException(409, "There is nothing left to score here.")
    return PlainTextResponse(table.dump(got["_rows"]))


@app.post("/api/note")
async def write_note(body: OnCell):
    desk, _ = find(body)
    if body.cell not in desk.released:
        raise HTTPException(409, "Release this skill first. The note goes out with the page.")
    if body.customer not in desk.customers(body.cell):
        raise HTTPException(404, "This customer has no scores for this skill.")
    cell = desk.view_cell(body.cell)
    people = sorted({r.person for r in desk.by_cell[body.cell]})
    last = max(r.week for r in desk.rows)
    return await note.write(note.facts(cell, body.customer, desk.start, last), people, cap)


@app.get("/api/example")
def example():
    """A small table in the format the paste box takes: one skill of the sample."""
    rows = [r for r in sample.load() if (r.work, r.skill) == ("Software", "Checking the output")]
    return PlainTextResponse(table.dump(order_of(rows)))


dist = Path(os.environ.get("WEB_DIST", Path(__file__).resolve().parents[2] / "web" / "out"))
if dist.is_dir():
    app.mount("/", StaticFiles(directory=dist, html=True), name="web")
