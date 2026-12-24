import os
from datetime import date
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse, PlainTextResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field, field_validator

from . import engine, log, model, practice, reader, sample
from .criteria import CRITERIA, READ_MINUTES, STAGE_NAMES
from .models import Row, Settings, Stage, known_flags

app = FastAPI(title="Learning sign-off handover desk")
WEB = Path(os.environ.get("WEB_DIST", Path(__file__).parents[2] / "web" / "dist"))
MAX_BODY = 1_500_000


class State(BaseModel):
    rows: list[Row]
    settings: Settings = Settings()

    @field_validator("rows")
    @classmethod
    def sound(cls, rows: list[Row]) -> list[Row]:
        try:
            log.check_whole(rows)
        except log.BadLog as e:
            raise ValueError(str(e)) from e
        return rows


class RecordIn(State):
    work_id: str
    flags: list[str]

    _flags = field_validator("flags")(known_flags)


class CellIn(State):
    group: str = Field(min_length=1, max_length=60)
    stage: Stage


class PracticeResult(CellIn):
    key: list[str] = Field(min_length=1)
    caught: list[str]

    _flags = field_validator("key", "caught")(known_flags)


class LogIn(BaseModel):
    csv: str


class ReadIn(BaseModel):
    text: str = Field(max_length=20_000)
    stage: Stage


@app.middleware("http")
async def limit_body(request: Request, call_next):
    if request.method == "POST":
        size = request.headers.get("content-length", "")
        if not size.isdigit():
            return JSONResponse({"detail": "The request must state its length"}, 411)
        if int(size) > MAX_BODY:
            return JSONResponse({"detail": "That is too much text for one request"}, 413)
    return await call_next(request)


@app.exception_handler(RequestValidationError)
async def plain_words(_: Request, e: RequestValidationError):
    first = e.errors()[0]
    where = ".".join(str(x) for x in first["loc"] if x != "body")
    message = first["msg"].removeprefix("Value error, ")
    return JSONResponse({"detail": f"{where}: {message}" if where else message}, 422)


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.get("/api/sample")
def get_sample() -> dict:
    return {
        "rows": sample.rows(date.today()), "documents": sample.DOCUMENTS, "guide": sample.GUIDE, "settings": Settings(),
        "standard": {k: vars(c) for k, c in CRITERIA.items()}, "stages": STAGE_NAMES, "minutes": READ_MINUTES,
        "model": model.connected() is not None}


@app.post("/api/board")
def get_board(s: State) -> dict:
    return engine.board(s.rows, s.settings).model_dump()


def moved(s: State, rows: list[Row]) -> dict:
    after = engine.board(rows, s.settings)
    return {"rows": rows, "board": after, "changes": engine.changes(engine.board(s.rows, s.settings), after)}


@app.post("/api/record")
def record(s: RecordIn) -> dict:
    try:
        rows, outcome = engine.record(s.rows, s.work_id, s.flags, s.settings)
    except engine.Refused as e:
        raise HTTPException(409, str(e)) from e
    return moved(s, rows) | {"outcome": outcome}


@app.post("/api/read")
def read(r: ReadIn, request: Request) -> reader.Result:
    if not r.text.strip():
        raise HTTPException(422, "Paste the text of the piece first")
    visitor = request.headers.get("x-forwarded-for", "").split(",")[0]
    return reader.read(r.text, r.stage, visitor)


def find_cell(s: CellIn):
    if s.group not in {r.group for r in s.rows}:
        raise HTTPException(422, f"No group {s.group} in the log")
    return engine.cells(s.rows, s.settings)[s.group][s.stage]


@app.post("/api/practice")
def make_practice(s: CellIn) -> practice.Practice:
    return practice.build(s.stage, find_cell(s).missed)


@app.post("/api/practice/record")
def record_practice(s: PracticeResult) -> dict:
    find_cell(s)
    if not set(s.caught) <= set(s.key):
        raise HTTPException(422, "Only flaws from the answer key can be marked as caught")
    taken = {r.work_id for r in s.rows}
    work_id = next(f"PRACTICE-{n}" for n in range(1, len(taken) + 2) if f"PRACTICE-{n}" not in taken)
    done = Row(work_id=work_id, date=max(r.date for r in s.rows), group=s.group, stage=s.stage,
               title="Practice piece with planted flaws", status="practice", lead_flags=s.caught, second_flags=s.key)
    return moved(s, s.rows + [done])


@app.post("/api/import")
def import_log(body: LogIn) -> dict:
    try:
        return {"rows": log.parse(body.csv)}
    except log.BadLog as e:
        raise HTTPException(422, e.problems) from e


@app.post("/api/export")
def export_log(s: State) -> PlainTextResponse:
    return PlainTextResponse(log.dump(s.rows), media_type="text/csv")


if WEB.is_dir():
    app.mount("/", StaticFiles(directory=WEB, html=True), name="web")
