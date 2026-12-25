import os
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field, ValidationError
from starlette.exceptions import HTTPException

from .models import Plan
from .note import write_note
from .planner import advise
from .sample import sample
from .usage import BadTable, read_usage

MAX_BODY = 400_000
app = FastAPI(title="Old app version release planner")


def in_words(errors: list[dict]) -> str:
    e = errors[0]
    where = " > ".join(str(x + 1) if isinstance(x, int) else str(x).replace("_", " ")
                       for x in e["loc"] if x not in ("body", "plan"))
    msg = {"model_attributes_type": "This is not a plan. Paste the whole object, from { to }.",
           "missing": "This is missing"}.get(e["type"], e["msg"].removeprefix("Value error, "))
    more = f" ({len(errors) - 1} more like this)" if len(errors) > 1 else ""
    return (f"{where}: {msg}" if where else msg) + more


def refuse(text: str, status: int) -> JSONResponse:
    # Half of a two-part character cannot be written as UTF-8.
    return JSONResponse({"error": text.encode("utf-8", "replace").decode()}, status)


@app.exception_handler(HTTPException)
async def http_error(_: Request, exc: HTTPException) -> JSONResponse:
    words = {400: "This is not valid JSON, or it is nested too deep.", 404: "There is nothing at this address."}
    return refuse(words.get(exc.status_code, str(exc.detail)), exc.status_code)


@app.exception_handler(RequestValidationError)
@app.exception_handler(ValidationError)
async def invalid(_: Request, exc) -> JSONResponse:
    return refuse(in_words(exc.errors()), 422)


@app.exception_handler(BadTable)
async def bad_table(_: Request, exc: BadTable) -> JSONResponse:
    return refuse(str(exc), 422)


@app.middleware("http")
async def limits(request: Request, call_next):
    if request.method == "POST":
        size = request.headers.get("content-length", "")
        if not size.isdigit():
            return JSONResponse({"error": "The request needs a length."}, 411)
        if int(size) > MAX_BODY:
            return JSONResponse({"error": "That is more than 400 KB. Shorten the sample responses."}, 413)
    response = await call_next(request)
    if request.url.path.startswith("/api/") or response.headers.get("content-type", "").startswith("text/html"):
        response.headers["cache-control"] = "no-store"
    return response


class Usage(BaseModel):
    plan: Plan
    text: str = Field(max_length=20_000)


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/api/sample")
def get_sample():
    p = sample()
    return {"plan": p, "result": advise(p)}


@app.post("/api/plan")
def post_plan(plan: Plan):
    return {"plan": plan, "result": advise(plan)}


@app.post("/api/usage")
def post_usage(body: Usage):
    p = read_usage(body.plan, body.text)
    return {"plan": p, "result": advise(p)}


@app.post("/api/note")
def post_note(plan: Plan):
    return write_note(advise(plan), plan.week_of)


WEB = Path(os.environ.get("WEB_DIST", Path(__file__).resolve().parents[2] / "web" / "out"))
if WEB.is_dir():
    app.mount("/", StaticFiles(directory=WEB, html=True))
