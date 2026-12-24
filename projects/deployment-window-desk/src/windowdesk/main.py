import re
import threading
from pathlib import Path
from typing import Annotated, Literal

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import AfterValidator, BaseModel, ConfigDict, Field

from .checks import check, clock
from .logs import read_log, redact
from .night import NotAllowed, replay
from .samples import sample

HERE = Path(__file__).parent
MAX_BODY = 700_000
app = FastAPI(title="Deployment window desk")
# Each request replays a night in its own small database, so only a few run side by side.
slots = threading.Semaphore(3)


def a_time(v: str) -> str:
    clock(v)
    return v


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


Short = Annotated[str, Field(max_length=80)]
Time = Annotated[str, AfterValidator(a_time)]
Minutes = Annotated[int, Field(ge=1, le=600)]
Paper = Annotated[str, Field(max_length=60_000)]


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
    text = re.sub(r"^Value error, ", "", e["msg"])
    return JSONResponse({"detail": f"Check {where[-1] if where else 'the input'}: {text}."}, 422)


@app.exception_handler(NotAllowed)
async def not_allowed(_, exc: NotAllowed):
    return JSONResponse({"detail": str(exc)}, 409)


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
