from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from .dispense import check_file
from .moves import advise, apply_moves, describe, latest_arrivals
from .note import write_note
from .plan import PlanError, build_plan, plan_from_text, plan_to_text
from .sample import sample_file, sample_plan
from .schedule import schedule

STATIC = Path(__file__).parent / "static"
MAX_BODY = 1_000_000

app = FastAPI(title="Pod go-live sequencer")


class PlanIn(BaseModel):
    plan: dict
    moves: list = []


class TextIn(BaseModel):
    today: str
    holidays: str = ""
    implementations: str
    people: str
    feeds: str
    tasks: str


class FileIn(BaseModel):
    text: str
    stock: str
    control_rows: int = Field(ge=0, le=10**9)
    control_units: int = Field(ge=0, le=10**12)


@app.middleware("http")
async def guard(request: Request, call_next):
    if request.method == "POST":
        size = request.headers.get("content-length", "")
        if not size.isdigit():
            return JSONResponse({"error": "This request does not say how long it is."}, 411)
        if int(size) > MAX_BODY:
            return JSONResponse({"error": "This is more than 1 MB. Send a smaller file."}, 413)
    response = await call_next(request)
    response.headers["Cache-Control"] = "no-cache" if request.url.path.startswith("/static") else "no-store"
    return response


@app.exception_handler(PlanError)
async def plan_error(_, e):
    return JSONResponse({"error": str(e)}, 422)


@app.exception_handler(RequestValidationError)
async def bad_request(_, e):
    where = ".".join(str(x) for x in e.errors()[0]["loc"][1:]) or "the request"
    if "control_" in where:
        return JSONResponse({"error": "Each control total must be a whole number."}, 422)
    return JSONResponse({"error": f"Something is missing or not readable here: {where}."}, 422)


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/api/sample")
def sample():
    return {"plan": sample_plan(), "file": sample_file()}


@app.post("/api/plan")
def plan(body: PlanIn):
    base = build_plan(body.plan)
    words, step = [], base
    for m in body.moves[:21]:
        after = apply_moves(step, [m])
        words.append(describe(step, m))
        step = after
    current = apply_moves(base, body.moves)
    now, latest = schedule(current), latest_arrivals(current)
    advice = advise(current)
    if advice["best"]:
        advice["best"]["latest"] = latest_arrivals(apply_moves(current, advice["best"]["moves"]))
    return {"plan": base, "now": now, "applied": words, "advice": advice, "latest": latest,
            "note": write_note(current, now, words, latest), "text": plan_to_text(base)}


@app.post("/api/import")
def import_text(body: TextIn):
    return {"plan": plan_from_text(body.today, body.holidays, body.implementations, body.people, body.feeds, body.tasks)}


@app.post("/api/check-file")
def check(body: FileIn):
    return check_file(body.text, body.stock, body.control_rows, body.control_units)


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


app.mount("/static", StaticFiles(directory=STATIC), name="static")
