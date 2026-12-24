"""HTTP layer. The server keeps nothing: each request carries the log, the roster and the choices."""

import threading
from datetime import date, timedelta
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import analyse, note, parse
from .model import Change

HERE = Path(__file__).parent
MAX_BODY = 1_000_000
SOLVERS = threading.BoundedSemaphore(2)  # keeps memory within the container's limit under load

app = FastAPI(title="On-call load planner")
app.mount("/static", StaticFiles(directory=HERE / "static"), name="static")


class ChangeIn(BaseModel):
    hold: int = Field(0, ge=0, le=240)
    group: int = Field(0, ge=0, le=1440)
    ticket: bool = False
    mute: bool = False


class Ask(BaseModel):
    pages_csv: str = Field(max_length=600_000)
    roster_csv: str = Field(max_length=20_000)
    changes: dict[str, ChangeIn] = Field(default_factory=dict, max_length=60)
    signer: str = Field("", max_length=60, pattern=r"^[A-Za-z0-9 _.\-]*$")
    limit: float = Field(2, ge=0, le=7)
    start: date = Field(ge=date(2000, 1, 1), le=date(2100, 1, 1))
    weeks: int = Field(6, ge=1, le=8)
    clear_name: str = Field("", max_length=60)
    clear_from: date | None = None


@app.middleware("http")
async def guard(request: Request, call_next):
    if request.method == "POST":
        length = request.headers.get("content-length", "")
        if not length.isdigit() or int(length) > MAX_BODY:
            return JSONResponse({"errors": ["request too large (limit 1 MB)"]}, status_code=413)
    response = await call_next(request)
    if not request.url.path.startswith("/docs"):
        response.headers["Content-Security-Policy"] = "default-src 'self'; img-src 'self' data:; frame-ancestors *"
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Cache-Control"] = "no-cache"
    return response


@app.exception_handler(parse.ParseError)
def unreadable(_: Request, exc: parse.ParseError):
    return JSONResponse({"errors": exc.errors}, status_code=422)


@app.exception_handler(RequestValidationError)
def refused(_: Request, exc: RequestValidationError):
    # The default answer echoes the input, which fails when the input cannot be written as JSON.
    errors = [f"{'.'.join(str(part) for part in e['loc'][1:]) or 'request'}: {e['msg']}" for e in exc.errors()]
    return JSONResponse({"errors": errors[:20]}, status_code=422)


def run(ask: Ask) -> dict:
    team = parse.roster(ask.roster_csv)
    log = parse.pages(ask.pages_csv, team)
    monday = ask.start - timedelta(days=ask.start.weekday())
    if not SOLVERS.acquire(timeout=20):
        raise HTTPException(409, "the planner is busy; try again")
    try:
        result = analyse.analyse(
            log, team, changes={key: Change(**c.model_dump()) for key, c in ask.changes.items()}, signer=ask.signer.strip(),
            limit=ask.limit, start=monday, weeks=ask.weeks, clear_name=ask.clear_name, clear_from=ask.clear_from)
    except RuntimeError as exc:
        raise HTTPException(409, str(exc)) from exc
    finally:
        SOLVERS.release()
    return result


@app.get("/")
def index():
    return FileResponse(HERE / "static" / "index.html")


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/api/sample")
def sample():
    return {
        "pages_csv": (HERE / "sample" / "pages.csv").read_text(),
        "roster_csv": (HERE / "sample" / "roster.csv").read_text(),
        "start": "2026-12-28",
        "weeks": 6,
        "limit": 2,
    }


@app.post("/api/analyse")
def analyse_endpoint(ask: Ask):
    return run(ask)


@app.post("/api/note")
def note_endpoint(ask: Ask):
    return note.write(run(ask))
