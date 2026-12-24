"""The API and the built page. Nothing is stored: every call carries its files, so visitors cannot mix."""

import os
from datetime import date
from pathlib import Path
from threading import BoundedSemaphore

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse, PlainTextResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from .case import HEADERS, MAX_CHARS, Files, load_case, sample_files
from .planner import StalePlan, TooSlow, apply_plan, make_plan
from .record import markdown
from .review import review
from .sqlread import SQL_FILE, Unreadable

DIST = Path(os.environ.get("WEB_DIST") or Path(__file__).resolve().parents[2] / "web" / "dist")
SAMPLE_DATE = date(2026, 12, 21)
MAX_BODY = 1_500_000
# Two reviews at a time keep a full-size case inside the memory of a small container.
WORK = BoundedSemaphore(2)
FILE_NAMES = {"sql": SQL_FILE, **dict(zip(("groups", "lineage", "columns", "requests"), HEADERS, strict=True))}
CSP = (
    "default-src 'none'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; "
    "connect-src 'self'; form-action 'none'; base-uri 'none'; frame-ancestors 'none'"
)

app = FastAPI(title="Data product listing gate", docs_url=None, redoc_url=None, openapi_url=None)


class ReviewIn(BaseModel):
    files: Files
    as_of: date


class PlanIn(ReviewIn):
    product: str


class ApplyIn(PlanIn):
    plan_id: str
    steps: int


@app.middleware("http")
async def guard(request: Request, call_next):
    if request.method == "POST":
        size = request.headers.get("content-length", "")
        if not size.isdigit():
            return JSONResponse({"error": "Send the length of the request."}, 411)
        if int(size) > MAX_BODY:
            return JSONResponse({"error": "The files are too large. Each may hold 200,000 characters."}, 413)
    response = await call_next(request)
    response.headers["Content-Security-Policy"] = CSP
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Referrer-Policy"] = "no-referrer"
    if not request.url.path.startswith("/assets/"):
        response.headers["Cache-Control"] = "no-store"
    return response


def refuse(status: int, message: str, **more) -> JSONResponse:
    return JSONResponse({"error": message, **more}, status)


@app.exception_handler(Unreadable)
def unreadable(_: Request, e: Unreadable):
    return refuse(422, e.message, file=e.file, line=e.line)


@app.exception_handler(RequestValidationError)
def invalid(_: Request, e: RequestValidationError):
    first = e.errors()[0]
    if first["type"] == "string_too_long" and first["loc"][-1] in FILE_NAMES:
        return refuse(422, f"{FILE_NAMES[first['loc'][-1]]} is too long. Each file may hold {MAX_CHARS:,} characters.")
    return refuse(422, f"{'.'.join(str(p) for p in first['loc'][1:]) or 'request'}: {first['msg']}")


@app.exception_handler(StalePlan)
def stale(_: Request, __: StalePlan):
    return refuse(409, "The files changed after this plan was made. Nothing was run. Make the plan again.", stale=True)


@app.exception_handler(TooSlow)
def slow(_: Request, __: TooSlow):
    return refuse(422, "There are too many columns to plan in one go. Keep only the tables of this product.")


@app.exception_handler(RecursionError)
def deep(_: Request, __: RecursionError):
    return refuse(422, "An expression is nested too deeply to read.")


@app.exception_handler(KeyError)
def unknown(_: Request, e: KeyError):
    return refuse(404, f"There is no data product {e.args[0]}.")


@app.exception_handler(ValueError)
def wrong(_: Request, e: ValueError):
    return refuse(422, str(e))


@app.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/api/sample")
def sample() -> dict:
    return {"files": sample_files().model_dump(), "as_of": SAMPLE_DATE.isoformat()}


@app.post("/api/review")
def post_review(body: ReviewIn) -> dict:
    with WORK:
        return review(load_case(body.files, body.as_of))


def known(body: PlanIn):
    case = load_case(body.files, body.as_of)
    if body.product not in case.products:
        raise KeyError(body.product)
    return case


@app.post("/api/plan")
def post_plan(body: PlanIn) -> dict:
    with WORK:
        return make_plan(known(body), body.product)


@app.post("/api/apply")
def post_apply(body: ApplyIn) -> dict:
    with WORK:
        files = apply_plan(body.files, body.as_of, body.product, body.plan_id, body.steps)
        return {"files": files.model_dump(), "review": review(load_case(files, body.as_of))}


@app.post("/api/record")
def post_record(body: PlanIn) -> PlainTextResponse:
    with WORK:
        return PlainTextResponse(markdown(known(body), body.product), media_type="text/markdown")


# check_dir=False: the Python tests run before the page is built.
app.mount("/", StaticFiles(directory=DIST, html=True, check_dir=False), name="web")
