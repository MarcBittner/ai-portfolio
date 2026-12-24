import threading
from functools import lru_cache
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles

from . import service
from .inputs import InputError

MAX_BODY = 4_000_000

app = FastAPI(title="Data sprint commitment desk")
_untouched = service.Request(sprint=service.sample()["sprint"])
_one_at_a_time = threading.Lock()  # one plan at a time keeps memory flat on a small machine


class BodyLimit:
    """Counts the bytes that arrive, because a client can leave out or misstate the length."""

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)
        size = 0

        async def counted():
            nonlocal size
            part = await receive()
            size += len(part.get("body", b""))
            if size > MAX_BODY:
                raise HTTPException(413, "These files are over 4 MB together. Export the last six weeks.")
            return part

        await self.app(scope, counted, send)


app.add_middleware(BodyLimit)


@app.exception_handler(InputError)
def refused(_, e: InputError):
    return JSONResponse({"detail": str(e)}, 422)


@app.exception_handler(RequestValidationError)
def not_valid(_, e: RequestValidationError):
    return JSONResponse({"detail": in_words(e.errors()[0], e.body)}, 422)


FIELDS = {"hour_cost": "Cost of an engineer hour", "start": "Sprint start", "ahead": "Look ahead",
          "team": "the team", "work": "the work list"}
LIMITS = {"greater_than": "must be more than {gt:g}", "less_than_equal": "can be at most {le:g}",
          "greater_than_equal": "must be at least {ge:g}", "string_too_short": "cannot be empty",
          "string_too_long": "can be at most {max_length} characters", "too_long": "can have at most {max_length} entries",
          "too_short": "needs at least {min_length}"}


def in_words(error: dict, body) -> str:
    """Names the person or the piece of work, the field and the limit, as the page does."""
    loc = [x for x in error["loc"] if x not in ("body", "sprint")]
    where = FIELDS.get(str(loc[0]), str(loc[0])) if loc else "The request"
    if len(loc) > 2 and loc[0] in ("team", "work"):
        row = body["sprint"][loc[0]][loc[1]]
        if loc[0] == "team":
            name, field = str(row.get("name", "")).strip()[:40], {"hours": "build hours a day"}.get(loc[2], loc[2])
            where = f"{name or f'Person {loc[1] + 1}'} {field}"
        else:
            where = f"{str(row.get('id', ''))[:20]} {({'hours': 'estimate', 'due': 'date'}).get(loc[2], loc[2])}"
    says = LIMITS.get(error["type"], "cannot be read")
    return f"{where}: {says.format(**error.get('ctx', {}))}."


@app.get("/health")
async def health() -> dict:
    return {"status": "ok"}


@app.get("/api/sample")
def sample() -> dict:
    return service.sample()


@app.post("/api/plan")
def plan(req: service.Request) -> dict:
    """Nothing a visitor sends is kept. Only the plan for the untouched sample is remembered."""
    with _one_at_a_time:
        return first_plan() if req == _untouched else service.compute(req)


@lru_cache(maxsize=1)
def first_plan() -> dict:
    return service.compute(_untouched)


app.mount("/", StaticFiles(directory=Path(__file__).with_name("static"), html=True))
