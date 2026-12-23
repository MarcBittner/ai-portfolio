from functools import lru_cache
from pathlib import Path

from fastapi import FastAPI, Query
from fastapi.responses import FileResponse

from . import data, pipeline, sql

app = FastAPI(title="creator-earnings-pipeline")
INDEX = Path(__file__).parent / "static" / "index.html"


@lru_cache(maxsize=32)
def _run(day, hold, corrected):
    return pipeline.run(day, hold, corrected)


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/api/run")
def run(day: int = Query(1, ge=1, le=data.DAYS), hold: bool = False, corrected: bool = False):
    return _run(day, hold, corrected)


@app.get("/api/sql")
def queries():
    return {
        "Which days changed": sql.CHANGED_DAYS,
        "Credit each order to a creator": sql.BUILD_DAYS,
        "Check: believable amounts": sql.PRICE_CHECK,
        "Check: no order paid twice": sql.UNIQUE_CHECK,
        "Check: match the brands' reports": sql.RECONCILE,
    }


@app.get("/")
def index():
    return FileResponse(INDEX)
