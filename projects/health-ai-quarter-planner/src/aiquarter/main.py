import os
import threading
from functools import lru_cache
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.exception_handlers import http_exception_handler
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field, ValidationError
from starlette.exceptions import HTTPException as AnyHTTPException

from . import planner, sheet
from .models import Portfolio
from .reader import read
from .sample import sample

app = FastAPI(title="Health AI quarter planner")
WEB = Path(os.environ.get("WEB_DIST", Path(__file__).parents[2] / "web" / "dist"))
MAX_BODY = 1_000_000
# Planning is pure computation. More at once would only make every visitor wait longer.
SOLVERS = threading.BoundedSemaphore(2)


class PlanRequest(BaseModel):
    portfolio: Portfolio
    previous: Portfolio | None = None


class WaysRequest(BaseModel):
    portfolio: Portfolio
    work: str


class ReadRequest(BaseModel):
    text: str = Field(min_length=1, max_length=60_000)


class SheetRequest(BaseModel):
    portfolio: Portfolio
    csv: str = Field(max_length=100_000)


@lru_cache(maxsize=64)
def _plan(portfolio: str) -> dict:
    with SOLVERS:
        return planner.plan(Portfolio.model_validate_json(portfolio))


@app.middleware("http")
async def limit_body(request: Request, call_next):
    size = request.headers.get("content-length")
    if request.method == "POST" and (size is None or not size.isdigit() or int(size) > MAX_BODY):
        return JSONResponse({"detail": "Too much data in one request. The limit is 1 MB."}, 413)
    return await call_next(request)


@app.exception_handler(RequestValidationError)
async def readable(_: Request, e: RequestValidationError):
    problems = []
    for x in e.errors()[:8]:
        where = " > ".join(str(p) for p in x["loc"] if p not in ("body", "portfolio"))
        text = x["msg"].removeprefix("Value error, ")
        problems.append(f"{where}: {text}" if where else text)
    return JSONResponse({"detail": problems}, 422)


@app.exception_handler(AnyHTTPException)
async def lost(request: Request, e: AnyHTTPException):
    if e.status_code == 404 and request.method == "GET" and not request.url.path.startswith(("/api", "/assets")) \
            and request.url.path != "/":
        return RedirectResponse("/")
    return await http_exception_handler(request, e)


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.get("/api/sample")
def get_sample() -> dict:
    return sample().model_dump(mode="json")


@app.post("/api/plan")
def make_plan(r: PlanRequest) -> dict:
    now = _plan(r.portfolio.model_dump_json())
    changes = planner.compare(_plan(r.previous.model_dump_json()), now) if r.previous else None
    return {**now, "changes": changes, "portfolio": r.portfolio.model_dump(mode="json")}


@lru_cache(maxsize=64)
def _hires(portfolio: str) -> list[dict]:
    now = _plan(portfolio)
    with SOLVERS:
        return planner.hires(Portfolio.model_validate_json(portfolio), now)


@app.post("/api/hires")
def one_more_person(r: PlanRequest) -> list[dict]:
    return _hires(r.portfolio.model_dump_json())


@app.post("/api/ways")
def ways_out(r: WaysRequest) -> list[dict]:
    if r.work not in {w.id for w in r.portfolio.works}:
        raise HTTPException(404, "No such piece of work")
    with SOLVERS:
        return planner.ways(r.portfolio, r.work)


@app.post("/api/read")
def read_agreement(r: ReadRequest) -> dict:
    return read(r.text)


@app.post("/api/sheet/out")
def sheet_out(r: Portfolio) -> dict:
    return {"csv": sheet.to_csv(r)}


@app.post("/api/sheet/in")
def sheet_in(r: SheetRequest) -> dict:
    try:
        works = sheet.from_csv(r.csv, r.portfolio)
        ids = {w.id for w in works}
        kept = [x for x in r.portfolio.replies if x.work in ids]
        new = Portfolio.model_validate(r.portfolio.model_copy(update={"works": works, "replies": kept}).model_dump())
    except sheet.SheetError as e:
        raise HTTPException(422, e.problems) from None
    except ValidationError as e:
        raise HTTPException(422, [x["msg"].removeprefix("Value error, ") for x in e.errors()]) from None
    return new.model_dump(mode="json")


if WEB.is_dir():
    app.mount("/", StaticFiles(directory=WEB, html=True), name="web")
