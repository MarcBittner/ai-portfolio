import os
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field, ValidationError

from . import advice, board_import, decision
from .model import Move, Plan
from .sample import SAMPLE

MAX_BODY = 1_000_000
WEB = Path(os.environ.get("WEB_DIST", Path(__file__).parents[2] / "web" / "dist"))
app = FastAPI(title="Urgent ask trade-off desk")


class PlanIn(BaseModel):
    plan: Plan


class Trial(PlanIn):
    moves: list[Move] = Field([], max_length=20)


class Commit(Trial):
    accepted_by: str = Field("", max_length=80)
    decline: bool = False


class Import(PlanIn):
    csv: str = Field(max_length=300_000)


def sentence(errors) -> str:
    first = errors[0]
    if first["type"] == "value_error":
        return first["msg"].removeprefix("Value error, ")
    path = [str(p + 1) if isinstance(p, int) else p for p in first["loc"] if p not in ("body", "plan")]
    return f"{' '.join(path) or 'Request'}: {first['msg']}."


@app.middleware("http")
async def limit_body(request: Request, call_next):
    if request.method == "POST":
        size = request.headers.get("content-length", "")
        if not size.isdigit():
            return JSONResponse({"detail": "Send the size of the request."}, 411)
        if int(size) > MAX_BODY:
            return JSONResponse({"detail": "That is more than this demo reads at once (1 MB)."}, 413)
    return await call_next(request)


@app.exception_handler(RequestValidationError)
@app.exception_handler(ValidationError)
async def invalid(_: Request, e: RequestValidationError | ValidationError):
    return JSONResponse({"detail": sentence(e.errors())}, 422)


@app.exception_handler(ValueError)
async def unusable(_: Request, e: ValueError):
    return JSONResponse({"detail": str(e)}, 409 if isinstance(e, decision.Refused) else 422)


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.get("/api/sample")
def sample() -> Plan:
    return Plan.model_validate(SAMPLE)


@app.post("/api/evaluate")
def evaluate(body: Trial) -> dict:
    return advice.evaluate(body.plan, body.moves)


@app.post("/api/options")
def options(body: PlanIn) -> dict:
    return advice.options(body.plan)


@app.post("/api/coverage")
def coverage(body: PlanIn) -> dict:
    return advice.coverage(body.plan)


@app.post("/api/commit")
def commit(body: Commit) -> dict:
    if body.decline:
        return decision.decline(body.plan)
    return decision.commit(body.plan, body.moves, body.accepted_by.strip())


@app.get("/api/import/example")
def import_example() -> dict:
    return {"csv": board_import.EXAMPLE}


@app.post("/api/import")
def import_board(body: Import) -> dict:
    return board_import.load(body.plan, body.csv)


if WEB.is_dir():
    app.mount("/", StaticFiles(directory=WEB, html=True))
