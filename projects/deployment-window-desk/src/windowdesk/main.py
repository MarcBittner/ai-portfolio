import re
import threading
from pathlib import Path
from typing import Annotated, Literal

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import AfterValidator, BaseModel, ConfigDict, Field

from .checks import check, clock
from .logs import read_log, redact
from .night import NotAllowed, replay
from .samples import sample

HERE = Path(__file__).parent
MAX_BODY = 700_000
# The names on the page and plain words for what pydantic reports
FIELDS = {"number": "Change number", "customer": "Customer", "environment": "Environment", "database": "Database",
          "release": "Approved release", "start": "Window start", "end": "Window end", "restore": "Restore the backup",
          "recheck": "Compare after a restore", "variables": "Tenant variables", "report": "Deploy report",
          "script": "Database script", "runonce": "Run-once script", "text": "The log"}
WORDS = {"string_too_short": "this must not be empty", "string_too_long": "this is longer than {max_length} characters",
         "greater_than_equal": "use {ge} minute or more", "less_than_equal": "use {le} minutes or fewer",
         "int_type": "use a whole number of minutes", "int_parsing": "use a whole number of minutes",
         "int_from_float": "use a whole number of minutes"}
app = FastAPI(title="Deployment window desk", docs_url=None, redoc_url=None)
# Each request replays a night in its own small database, so only a few run side by side.
slots = threading.Semaphore(3)


def a_time(v: str) -> str:
    clock(v)
    return v


def a_paper(v: str) -> str:
    if "\0" in v:
        raise ValueError("It contains a character that is not text")
    return v


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


Short = Annotated[str, Field(max_length=80)]
Time = Annotated[str, AfterValidator(a_time)]
Minutes = Annotated[int, Field(ge=1, le=600)]
Paper = Annotated[str, Field(max_length=60_000), AfterValidator(a_paper)]


class Ticket(Strict):
    number: Annotated[str, Field(min_length=1, max_length=40)]
    approval: Short
    customer: Short
    environment: Short
    database: Annotated[str, Field(min_length=1, max_length=80)]
    release: Annotated[str, Field(min_length=1, max_length=40)]
    start: Time
    end: Time


class Times(Strict):
    restore: Minutes
    recheck: Minutes
    DBA: Minutes
    dev: Minutes = Field(alias="Dev Support")
    Networking: Minutes
    EA: Minutes


class Action(Strict):
    do: Literal["run", "step", "again", "resume", "escalate", "restore"]
    team: Annotated[str, Field(max_length=20)] | None = None


class NightIn(Strict):
    ticket: Ticket
    variables: Paper
    report: Paper
    script: Paper
    runonce: Paper
    signoffs: Annotated[list[Annotated[str, Field(max_length=300)]], Field(max_length=50)] = []
    trouble: Literal["duplicates", "lock", "share", "none"] = "duplicates"
    times: Times
    actions: Annotated[list[Action], Field(max_length=40)] = []


class LogIn(Strict):
    text: Annotated[str, Field(max_length=200_000)]


@app.middleware("http")
async def limits(request: Request, call_next):
    if request.method == "POST":
        size, chunks = 0, []
        async for chunk in request.stream():
            size += len(chunk)
            if size > MAX_BODY:
                return JSONResponse({"detail": "That is too much text at once."}, 413)
            chunks.append(chunk)
        request._body = b"".join(chunks)
    response = await call_next(request)
    response.headers["Cache-Control"] = "private, no-store" if request.url.path.startswith("/api/") else "no-cache"
    return response


@app.exception_handler(RequestValidationError)
async def unreadable(_, exc: RequestValidationError):
    e = exc.errors()[0]
    where = [str(x) for x in e["loc"] if isinstance(x, str) and x not in ("body", "ticket", "times")]
    name = where[-1] if where else ""
    if name == "actions" and e["type"] == "too_long":
        return JSONResponse({"detail": "That is more than 40 decisions in one night. Press Start the night again."}, 422)
    text = WORDS.get(e["type"]) or re.sub(r"^Value error, ", "", e["msg"])
    text = text.format(**e.get("ctx", {})) if e["type"] in WORDS else text
    return JSONResponse({"detail": f"{FIELDS.get(name, name) or 'The input'}: {text}."}, 422)


@app.exception_handler(NotAllowed)
async def not_allowed(_, exc: NotAllowed):
    return JSONResponse({"detail": str(exc)}, 409)


@app.exception_handler(404)
async def no_such_page(request: Request, _):
    if request.url.path.startswith("/api/"):
        return JSONResponse({"detail": "There is nothing at this address."}, 404)
    return HTMLResponse('<!doctype html><html lang="en"><meta name="viewport" content="width=device-width"><title>Not found'
                        '</title><p>There is no page at this address.</p><p><a href="/">Open the deployment window desk</a>', 404)


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/api/sample")
def get_sample():
    return sample()


@app.post("/api/night")
def night(n: NightIn):
    d = n.model_dump(by_alias=True)
    with slots:
        return {"checks": check(d), **replay(d)}


@app.post("/api/log")
def log(x: LogIn):
    if not x.text.strip():
        return JSONResponse({"detail": "Paste a log first."}, 422)
    text, removed = redact(x.text)
    return {**read_log(text), "text": text, "removed": removed}


@app.get("/")
def page():
    return FileResponse(HERE / "static" / "index.html")


app.mount("/", StaticFiles(directory=HERE / "static"))
