import os
from pathlib import Path
from typing import Annotated, Literal

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from pydantic import Field
from starlette.exceptions import HTTPException

from .advice import apply_move, review
from .models import Calendar, Desk, Strict
from .sample import sample
from .table import BadTable, from_text, plain, to_text

MAX_BODY = 200_000
WEB = Path(os.environ.get("WEB_DIST", Path(__file__).parents[2] / "web" / "dist"))

app = FastAPI(title="Close Week Transport Desk", docs_url=None, redoc_url=None, openapi_url=None)

Text = Annotated[str, Field(max_length=60_000)]


class Move(Strict):
    kind: Literal["clean", "test", "approval", "hours"]
    id: Annotated[str, Field(max_length=60)]
    relief: Annotated[dict[str, Annotated[int, Field(ge=0, le=200)]], Field(max_length=12)] = {}


class MoveRequest(Strict):
    desk: Desk
    move: Move


class Tables(Strict):
    calendar: Calendar
    queue: Text
    production: Text = ""
    team: Text


def refuse(text: str, status: int = 422) -> JSONResponse:
    return JSONResponse({"error": text}, status)


def explain(err: dict) -> str:
    where = [str(x + 1) if isinstance(x, int) else str(x).replace("_", " ") for x in err["loc"] if x not in ("body", "desk")]
    if err["type"] == "json_invalid" or not (where or err["type"] == "value_error"):
        return "The request could not be read."
    text = " ".join([*where, plain(err)]) if where and err["type"] != "value_error" else plain(err)
    return text[0].upper() + text[1:] + "."


@app.exception_handler(RequestValidationError)
async def invalid(_: Request, exc: RequestValidationError):
    return refuse(explain(exc.errors()[0]))


@app.exception_handler(BadTable)
async def bad_table(_: Request, exc: BadTable):
    return refuse(str(exc))


@app.exception_handler(HTTPException)
async def nothing_here(request: Request, exc: HTTPException):
    path = request.url.path
    if exc.status_code == 404 and request.method == "GET" and path != "/" and not path.startswith(("/api/", "/assets/")):
        return RedirectResponse("/")
    return refuse("There is nothing at this address." if exc.status_code == 404 else "The request could not be read.", exc.status_code)


@app.middleware("http")
async def guard(request: Request, call_next):
    if request.method == "POST":
        size = request.headers.get("content-length", "")
        if not size.isdigit():
            return refuse("The request has no length.", 411)
        if int(size) > MAX_BODY:
            return refuse("That is too much text for one request.", 413)
    response = await call_next(request)
    if not request.url.path.startswith("/assets/"):
        response.headers["Cache-Control"] = "no-store"
    return response


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/api/sample")
def get_sample():
    return sample()


@app.post("/api/review")
def post_review(desk: Desk):
    return review(desk)


@app.post("/api/move")
def post_move(q: MoveRequest):
    try:
        return apply_move(q.desk, q.move.kind, q.move.id, q.move.relief)
    except ValueError as e:
        return refuse(f"{e}.")


@app.post("/api/to-text")
def post_to_text(desk: Desk):
    return to_text(desk)


@app.post("/api/from-text")
def post_from_text(q: Tables):
    return from_text(q.calendar, q.queue, q.production, q.team)


if WEB.is_dir():
    app.mount("/", StaticFiles(directory=WEB, html=True), name="web")
