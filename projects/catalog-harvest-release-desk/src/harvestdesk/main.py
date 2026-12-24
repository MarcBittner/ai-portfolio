from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi import Path as PathParam
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from starlette.concurrency import run_in_threadpool

from . import service, store

STATIC = Path(__file__).parent / "static"
MAX_BODY = 5_000_000


@asynccontextmanager
async def lifespan(_):
    await run_in_threadpool(service.start)
    yield
    store.clean_up()


app = FastAPI(title="Catalog harvest release desk", lifespan=lifespan)


class Harvest(BaseModel):
    fault: str | None = None


class Answer(BaseModel):
    question_id: str = Field(max_length=80)
    answer: str | None = Field(default=None, max_length=600)
    note: str = Field(default="", max_length=200)


class Publish(BaseModel):
    fingerprint: str = Field(max_length=40)


class Rules(BaseModel):
    nights: int = Field(ge=1, le=7)
    limit_percent: float = Field(ge=0, le=100, allow_inf_nan=False)


class Check(Rules):
    before: str = Field(max_length=service.MAX_TEXT)
    after: str = Field(max_length=service.MAX_TEXT)
    declared: int | None = Field(default=None, ge=0, le=1_000_000)
    missed: int = Field(default=0, ge=0, le=30)
    answers: dict[str, str] = {}
    notes: dict[str, str] = {}


# The names the page uses for its fields, and why a value can be refused.
NAMES = {"before": "Live now", "after": "New harvest", "declared": "Records the source says it holds",
         "nights": "Nights a record must be missing", "missed": "Nights already missed",
         "limit_percent": "Ask when more than this % would go", "id": "The identifier",
         "note": "Approved by, or ticket number", "release_id": "The release number"}
REASONS = {"missing": "is missing.", "string_too_long": "is too long. The limit is {max_length:,} characters.",
           "less_than_equal": "must be {le:,} or less.", "greater_than_equal": "must be {ge:,} or more."}


@app.middleware("http")
async def limit_body(request: Request, call_next):
    if request.method in ("POST", "PUT"):
        length = request.headers.get("content-length", "")
        if not length.isdigit():
            return JSONResponse({"error": "Send the request with a Content-Length."}, 411)
        if int(length) > MAX_BODY:
            return JSONResponse({"error": "This is too large. The limit is 1 MB a file."}, 413)
    return await call_next(request)


@app.exception_handler(service.Refused)
async def refused(_, error: service.Refused):
    return JSONResponse({"error": error.message}, error.status)


@app.exception_handler(RequestValidationError)
async def invalid(_, error: RequestValidationError):
    first = error.errors()[0]
    name = NAMES.get(first["loc"][-1])
    if name is None:
        return JSONResponse({"error": "This request cannot be read. Reload the page and try again."}, 422)
    reason = REASONS.get(first["type"], "is not a value this can use.").format(**first.get("ctx", {}))
    return JSONResponse({"error": f"{name} {reason}"}, 422)


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/api/board")
def board():
    return service.board()


@app.get("/api/sources/{source}")
def source_detail(source: str):
    return service.detail(source)


@app.post("/api/sources/{source}/harvest")
def harvest(source: str, body: Harvest):
    return service.harvest_again(source, body.fault)


@app.post("/api/sources/{source}/answer")
def answer(source: str, body: Answer):
    return service.answer(source, body.question_id, body.answer, body.note)


@app.post("/api/sources/{source}/publish")
def publish(source: str, body: Publish):
    return service.publish(source, body.fingerprint)


@app.get("/api/sources/{source}/live")
def live_file(source: str):
    return service.live_file(source)


@app.post("/api/releases/{release_id}/undo")
def undo(release_id: int = PathParam(ge=1, le=2**62)):
    return service.undo(release_id)


@app.put("/api/policy")
def policy(body: Rules):
    service.set_policy(body.nights, body.limit_percent)
    return service.board()


@app.get("/api/resolve")
def resolve(id: str):
    return service.resolve(id)


@app.post("/api/check")
def check(body: Check):
    return service.check(body.before, body.after, body.declared, body.nights, body.limit_percent, body.missed,
                         body.answers, body.notes)


@app.post("/api/reset")
def reset():
    service.start()
    return service.board()


@app.get("/data.json")
def data_json():
    return service.data_json()


@app.get("/")
def page():
    return FileResponse(STATIC / "index.html", headers={"Cache-Control": "no-cache"})


app.mount("/static", StaticFiles(directory=STATIC), name="static")
