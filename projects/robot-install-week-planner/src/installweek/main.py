import threading
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field, ValidationError

from .advice import advise, levers
from .geo import CITIES
from .model import CHECKS, SKILL_NAMES, Policy, Territory
from .sample import SAMPLE
from .tables import parse, readable, to_tables

STATIC = Path(__file__).parent / "static"
MAX_BODY = 120_000

app = FastAPI(title="Robot install week planner", docs_url=None, redoc_url=None)
# Planning is pure computing: two at a time keeps a small machine answering /health.
_slots = threading.BoundedSemaphore(2)


class Ask(BaseModel):
    model_config = ConfigDict(extra="forbid")
    territory: Territory
    focus: str | None = Field(None, max_length=40)
    who: str | None = Field(None, max_length=40)


class Tables(BaseModel):
    model_config = ConfigDict(extra="forbid")
    people: str = Field(max_length=20_000)
    jobs: str = Field(max_length=60_000)
    policy: Policy | None = None


def fault(status: int, text: str) -> JSONResponse:
    return JSONResponse({"error": text}, status_code=status)


@app.middleware("http")
async def limits(request: Request, call_next):
    if request.method == "POST":
        length = request.headers.get("content-length", "")
        if not length.isdigit():
            return fault(411, "The request has no length.")
        if int(length) > MAX_BODY:
            return fault(413, "That is too much text. Ten jobs and eight people are the limit.")
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Cache-Control"] = "no-cache" if request.method == "GET" else "no-store"
    response.headers["Content-Security-Policy"] = "default-src 'self'; img-src 'self' data:; style-src 'self' 'unsafe-inline'"
    return response


@app.exception_handler(RequestValidationError)
async def invalid(_: Request, e: RequestValidationError):
    errors = [{**x, "loc": [y for y in x["loc"] if y not in ("body", "territory")]} for x in e.errors()]
    return fault(422, readable(_Errors(errors)))


@app.exception_handler(ValueError)
async def refused(_: Request, e: ValueError):
    return fault(422, readable(e) if isinstance(e, ValidationError) else str(e))


@app.exception_handler(404)
async def lost(_: Request, __):
    return HTMLResponse('<!doctype html><title>Not found</title><p>There is no page at this address. '
                        '<a href="/">Open the robot install week planner</a></p>', status_code=404)


class _Errors:
    def __init__(self, rows):
        self._rows = rows

    def errors(self):
        return self._rows


@app.get("/health")
async def health():
    return {"status": "ok"}


@app.get("/api/sample")
def sample():
    return {"territory": Territory(**SAMPLE).model_dump(), "cities": sorted(CITIES), "skills": SKILL_NAMES,
            "checks": {k: {"label": v[0], "unit": v[1]} for k, v in CHECKS.items()}}


@app.post("/api/advise")
def post_advise(ask: Ask):
    with _slots:
        return advise(ask.territory, ask.focus, ask.who)


@app.post("/api/levers")
def post_levers(ask: Ask):
    with _slots:
        return levers(ask.territory)


@app.post("/api/tables")
def post_tables(ask: Ask):
    people, jobs = to_tables(ask.territory)
    return {"people": people, "jobs": jobs}


@app.post("/api/parse")
def post_parse(tables: Tables):
    return {"territory": parse(tables.people, tables.jobs, tables.policy).model_dump()}


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


app.mount("/", StaticFiles(directory=STATIC), name="static")
