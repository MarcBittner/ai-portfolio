import os
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse

from . import pipeline, sources

WEB = Path(os.environ.get("WEB_DIR") or Path(__file__).resolve().parents[2] / "web")
app = FastAPI(title="Rebate warehouse load desk")


def _checked(fn, *args):
    try:
        return fn(*args)
    except ValueError as e:
        raise HTTPException(404, str(e)) from e


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/")
def index():
    return FileResponse(WEB / "index.html")


@app.get("/api/batches")
def batches():
    return sources.BATCHES


@app.get("/api/run/{batch}")
def run(batch: int, method: str = "merge"):
    return _checked(pipeline.run, batch, method)


@app.get("/api/table/{batch}/{name}")
def table(batch: int, name: str, method: str = "merge"):
    return _checked(pipeline.table, batch, method, name)


@app.get("/api/trace/{batch}/{tax_id}")
def trace(batch: int, tax_id: str, method: str = "merge"):
    return _checked(pipeline.trace, batch, method, tax_id)


@app.get("/api/sql")
def sql():
    return pipeline.sql_files()
