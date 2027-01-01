"""The web app. It keeps nothing: every check is computed from the logs and the rules sent with it."""
from functools import cache
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from .clients import BY_KEY, CLIENTS
from .logs import load
from .pairs import the_count
from .release import check, valid_rule
from .rule import RUNS

STATIC = Path(__file__).parent / "static"


class RuleIn(BaseModel):
    may_break: int = Field(ge=0, le=100)
    never: str | None = Field(default=None, max_length=60)


class CheckIn(BaseModel):
    rules: dict[str, RuleIn] = Field(default_factory=dict, max_length=len(CLIENTS))


app = FastAPI(title="Three-team release check", docs_url=None, redoc_url=None, openapi_url=None)
app.mount("/static", StaticFiles(directory=STATIC), name="static")
count = cache(the_count)


def refuse(message: str) -> JSONResponse:
    return JSONResponse({"detail": message}, status_code=422)


@app.exception_handler(RequestValidationError)
async def unreadable(request: Request, error: RequestValidationError) -> JSONResponse:
    return refuse("The number of cases must be a whole number from 0 to 100.")


@app.get("/health")
def health() -> dict:
    return {"ok": True}


@app.get("/")
def page() -> FileResponse:
    return FileResponse(STATIC / "index.html")


@app.get("/api/start")
def start() -> dict:
    return {"runs": RUNS, "clients": [
        {"key": c.key, "who": c.who, "tool": c.tool, "cases": len(load(c.new).kinds)} for c in CLIENTS]}


@app.post("/api/check")
def run_check(body: CheckIn):
    rules = {}
    for key, sent in body.rules.items():
        if key not in BY_KEY:
            return refuse("There is no such client.")
        try:
            rules[key] = valid_rule(key, sent.may_break, sent.never)
        except ValueError as error:
            return refuse(str(error))
    return {**check(rules), "count": count()}
