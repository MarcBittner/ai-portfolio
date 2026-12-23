import os
from functools import lru_cache
from pathlib import Path

from fastapi import FastAPI, Query
from fastapi.responses import FileResponse

from . import pipeline, source

WEB = Path(os.environ.get("WEB_DIR", Path(__file__).parents[2] / "web"))
app = FastAPI(title="Ad insights lead pipeline")
# Stateless and deterministic, so visitors cannot disturb each other and results can be cached.
cached = lru_cache(maxsize=256)(pipeline.run_pipeline)


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/api/pipeline")
def run(
    runs: int = Query(14, ge=8, le=source.LAST_RUN),
    window: int = Query(1, ge=1, le=7),
    rate_limit: bool = False,
    double_fire: bool = False,
    renamed_field: bool = False,
):
    return cached(runs, window, rate_limit, double_fire, renamed_field)


@app.get("/")
def index():
    return FileResponse(WEB / "index.html")
