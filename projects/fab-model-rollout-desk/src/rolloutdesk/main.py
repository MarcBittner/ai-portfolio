import os
import threading
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Annotated, Literal

from fastapi import FastAPI, HTTPException
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field, field_validator

from . import data, desk, notes, own_scores, plan, store

MAX_BODY = 600_000
WEB = Path(os.environ.get("WEB_DIST", Path(__file__).parents[2] / "web" / "dist" / "browser"))

FabId = Literal["alder", "brack", "corran", "dun", "east", "fen"]
Kind = Literal["window", "own", "raise", "keep", "upgrade"]
Days = Annotated[float, Field(ge=0, le=200, allow_inf_nan=False)]
Percent = Annotated[float, Field(ge=0, le=100, allow_inf_nan=False)]


class Settings(BaseModel):
    """Everything a visitor can change. It travels with each request, so the server keeps nobody's state."""
    model_config = ConfigDict(extra="forbid")
    work: list[Annotated[str, Field(max_length=40)]] = Field(default=[], max_length=40)
    eng: Days = 8
    ds: Days = 5
    promised: list[FabId] = Field(default=[f.id for f in data.FABS if f.promised], max_length=6)
    max_false: dict[FabId, Percent] = {}
    costs: dict[Kind, tuple[Days, Days]] = {}

    @field_validator("work")
    @classmethod
    def known(cls, work: list[str]) -> list[str]:
        unknown = set(work) - desk.all_items()
        if unknown:
            raise ValueError(f"No such work item: {min(unknown)}")
        return work

    def most(self, fab: str) -> float:
        return self.max_false.get(fab, 2.0)

    def prices(self) -> dict:
        return {**plan.COSTS, **self.costs}


class OwnScores(BaseModel):
    csv: str = Field(max_length=500_000)
    limit: float = Field(gt=0, le=1e9, allow_inf_nan=False)
    max_false: Percent = 2
    keep_today: bool = False


@asynccontextmanager
async def lifespan(_: FastAPI):
    threading.Thread(target=store.store, daemon=True).start()
    yield


app = FastAPI(title="Fab model rollout desk", lifespan=lifespan)


class SmallBodies:
    """Refuses a large body while it arrives, before it is held in memory."""

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)
        size, chunks, more = 0, [], scope["method"] in ("POST", "PUT", "PATCH")
        while more:
            message = await receive()
            if message["type"] != "http.request":
                return None
            chunks.append(message)
            size += len(message.get("body", b""))
            more = message.get("more_body", False)
            if size > MAX_BODY:
                answer = JSONResponse({"detail": "That is too much text. Send at most 5000 wafers."}, 413)
                return await answer(scope, receive, send)

        async def replayed():
            return chunks.pop(0) if chunks else await receive()
        return await self.app(scope, replayed, send)


app.add_middleware(SmallBodies)


@app.exception_handler(RequestValidationError)
async def explain(_, error: RequestValidationError):
    first = error.errors()[0]
    where = ".".join(str(p) for p in first["loc"][1:] if not isinstance(p, int))
    text = first["msg"].removeprefix("Value error, ")
    return JSONResponse({"detail": f"{where}: {text}" if where else text}, 422)


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "sample_ready": store.ready()}


@app.post("/api/board")
def board(s: Settings) -> dict:
    return desk.board(s)


@app.post("/api/fabs/{fab}")
def fab(fab: FabId, s: Settings) -> dict:
    return desk.detail(fab, s)


@app.post("/api/fabs/{fab}/note")
def note(fab: FabId, s: Settings) -> dict:
    return notes.note(fab, s)


@app.get("/api/example")
def example() -> dict:
    return desk.sample_csv()


@app.post("/api/own-scores")
def own(s: OwnScores) -> dict:
    try:
        return own_scores.judge(s.csv, s.limit, s.max_false, s.keep_today)
    except own_scores.BadTable as error:
        raise HTTPException(422, str(error)) from error


if WEB.is_dir():
    app.mount("/", StaticFiles(directory=WEB, html=True), name="web")
