import os
import tempfile
from contextlib import asynccontextmanager
from pathlib import Path

import duckdb
from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from . import data, plan
from .report import FIGURES, Report

STATIC = Path(__file__).parent / "static"


def database():
    path = os.environ.get("DATA_DB")
    if not path or not Path(path).exists():
        path = os.path.join(tempfile.mkdtemp(), "shop.duckdb")
        data.build(path)
    return duckdb.connect(path, read_only=True, config={"threads": 1, "memory_limit": "96MB"})


@asynccontextmanager
async def lifespan(app):
    con = database()
    app.state.report = Report(con)
    app.state.plans = {s: app.state.report.plan(s) for s in (False, True)}
    yield
    con.close()


app = FastAPI(title="Next dollar budget plan", lifespan=lifespan)


def known(key):
    if key not in app.state.report.rows:
        raise HTTPException(422, "No such brand and channel.")
    return key


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/api/plan")
def get_plan(settled: bool = False):
    return app.state.plans[settled]


@app.get("/api/move")
async def get_move(frm: str = Query(max_length=40), to: str = Query(max_length=40),
                   dollars: float = Query(ge=0, le=10_000_000), settled: bool = False):
    try:
        return app.state.report.move(known(frm), known(to), dollars, settled)
    except plan.NoForecast as e:
        raise HTTPException(409, str(e)) from e


# async keeps every use of the one DuckDB connection on one thread.
@app.get("/api/figure")
async def get_figure(row: str = Query(max_length=40), figure: str = Query(max_length=10)):
    if figure not in FIGURES:
        raise HTTPException(422, "No such figure.")
    return app.state.report.figure(known(row), figure)


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


app.mount("/static", StaticFiles(directory=STATIC), name="static")
