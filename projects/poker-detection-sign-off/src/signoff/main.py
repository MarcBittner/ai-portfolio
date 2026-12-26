"""HTTP layer. The server keeps nothing: every request carries the desk it is about."""

import os
from contextlib import closing, contextmanager
from pathlib import Path
from threading import Lock
from typing import Annotated, Literal

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field, model_validator

from . import desk, sample
from .records import SIGNALS, RecordError, load, read_csv

MAX_BODY = 1_000_000
Amount = Annotated[float, Field(ge=0, le=1e12, allow_inf_nan=False)]
Text = Annotated[str, Field(min_length=1, max_length=60)]
Level = Literal["review", "hold"]
# Desks are worked out in turn: side by side, large files slow each other down several times over.
_turn = Lock()


class Condition(BaseModel):
    signal: Literal[tuple(SIGNALS)]
    op: Literal[">=", "<="]
    value: Amount


Conditions = Annotated[list[Condition], Field(max_length=desk.MAX_CONDITIONS)]


class Running(BaseModel):
    level: Level
    conditions: Conditions


class Rule(BaseModel):
    id: Text
    name: Text
    threat: Text
    asked: Level
    hours_per_case: Annotated[float, Field(ge=0.1, le=40, allow_inf_nan=False)]
    draft: Conditions
    running: Running | None = None


class Settings(BaseModel):
    analysts: Annotated[int, Field(ge=0, le=200)]
    case_hours: Annotated[float, Field(ge=0, le=60, allow_inf_nan=False)]
    open_wait_h: Annotated[float, Field(ge=0, le=720, allow_inf_nan=False)]
    hold_bar: Annotated[float, Field(ge=1, le=99, allow_inf_nan=False)]
    review_bar: Annotated[float, Field(ge=1, le=99, allow_inf_nan=False)]

    @model_validator(mode="after")
    def order(self):
        if self.review_bar > self.hold_bar:
            raise ValueError("The bar to open a case cannot be higher than the bar to freeze withdrawals.")
        return self


class Desk(BaseModel):
    settings: Settings
    rules: Annotated[list[Rule], Field(min_length=1, max_length=10)]
    csv: str | None = None

    @model_validator(mode="after")
    def distinct(self):
        if len({r.id for r in self.rules}) < len(self.rules):
            raise ValueError("Two rules have the same id.")
        return self

    @contextmanager
    def open(self):
        with _turn, closing(load(sample.sample_rows() if self.csv is None else read_csv(self.csv))) as db:
            yield db

    def parts(self):
        return self.settings.model_dump(), [r.model_dump() for r in self.rules]


class OneRule(Desk):
    rule_id: Text


class SignOff(OneRule):
    level: Level


app = FastAPI(title="Poker detection sign-off", docs_url=None, redoc_url=None)


@app.middleware("http")
async def limits(request: Request, call_next):
    if request.method == "POST":
        size = request.headers.get("content-length", "")
        if not size.isdigit():
            return JSONResponse({"message": "The request does not state its size."}, 411)
        if int(size) > MAX_BODY:
            return JSONResponse({"message": "That file is too large. The limit is 900 KB."}, 413)
    response = await call_next(request)
    if not request.url.path.startswith("/assets/"):
        response.headers["Cache-Control"] = "private, no-store"
    return response


@app.exception_handler(RequestValidationError)
async def invalid(_, error):
    first = error.errors()[0]
    where = " ".join(str(p) for p in first["loc"][1:] if not isinstance(p, int))
    text = first["msg"].removeprefix("Value error, ")
    return JSONResponse({"message": text if first["type"] == "value_error" else f"{where}: {text}"}, 422)


@app.exception_handler(RecordError)
async def bad_records(_, error):
    return JSONResponse({"message": str(error), "file": True}, 422)


@app.exception_handler(desk.Refused)
async def refused(_, error):
    return JSONResponse({"message": str(error), "kind": error.kind, "offers": error.offers}, 409)


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/api/start")
def start():
    signals = [{"id": k, "label": v[0], "unit": v[1], "about": v[2]} for k, v in SIGNALS.items()]
    return {"settings": sample.SETTINGS, "rules": sample.RULES, "signals": signals,
            "levels": desk.LEVEL_NAMES, "max_conditions": desk.MAX_CONDITIONS}


@app.get("/api/sample-file")
def sample_file():
    return Response(sample.sample_text(), media_type="text/csv",
                    headers={"Content-Disposition": 'attachment; filename="accounts-sample.csv"'})


@app.post("/api/assess")
def assess(body: Desk):
    with body.open() as db:
        return desk.assess(db, *body.parts())


@app.post("/api/tighten")
def tighten(body: OneRule):
    settings, rules = body.parts()
    rule = next((r for r in rules if r["id"] == body.rule_id), None)
    if rule is None:
        raise desk.Refused("input", "That rule is not on the desk.")
    with body.open() as db:
        return desk.suggest(db, settings, rule)


@app.post("/api/sign-off")
def sign_off(body: SignOff):
    with body.open() as db:
        return desk.sign_off(db, *body.parts(), body.rule_id, body.level)


_dist = Path(os.environ.get("WEB_DIST", Path(__file__).parents[2] / "web" / "dist"))
if _dist.is_dir():
    app.mount("/", StaticFiles(directory=_dist, html=True))
