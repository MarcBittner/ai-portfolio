import datetime
from contextlib import asynccontextmanager
from functools import lru_cache
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse

from . import db, reports

STATIC = Path(__file__).parent / "static"


@asynccontextmanager
async def lifespan(_: FastAPI):
    db.load()
    yield


app = FastAPI(title="Settlement Report Desk", lifespan=lifespan)


def _basis(basis: str) -> str:
    if basis not in reports.BASES:
        raise HTTPException(422, "basis must be posted or authorized")
    return basis


# The data does not change while the app runs, so each report is computed once.
_summary = lru_cache(maxsize=2)(reports.summary)
_change = lru_cache(maxsize=1)(reports.change_request)
_model = lru_cache(maxsize=1)(reports.model)


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")


@app.get("/health")
def health() -> dict:
    with db.connect() as c:
        c.execute("SELECT 1 FROM bi.dim_program LIMIT 1")
    return {"status": "ok"}


@app.get("/api/summary")
def summary(basis: str = "posted") -> dict:
    return _summary(_basis(basis))


@app.get("/api/lines")
def lines(program_key: int, day: datetime.date, basis: str = "posted") -> list[dict]:
    return reports.lines(_basis(basis), program_key, day.isoformat())


@app.post("/api/tune")
def tune() -> dict:
    return reports.tune()


@app.post("/api/probe/{probe_id}")
def probe(probe_id: str) -> dict:
    if probe_id not in reports.PROBES:
        raise HTTPException(404, "unknown input")
    return reports.probe(probe_id)


@app.get("/api/change")
def change() -> dict:
    return _change()


@app.get("/api/model")
def model() -> dict:
    return _model()
