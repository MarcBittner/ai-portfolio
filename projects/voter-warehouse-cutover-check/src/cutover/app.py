from pathlib import Path
from threading import Lock
from typing import Annotated

from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import FileResponse

from . import checks, warehouse

app = FastAPI(title="Voter warehouse cutover check")
db = warehouse.build()
lock = Lock()
DROPPED = checks.example_dropped(db)
Fixes = Annotated[list[str], Query()]


def _report(fix: list[str]) -> dict:
    with lock:
        return checks.report(db, set(fix) & set(checks.FIXES))


@app.get("/")
def index() -> FileResponse:
    return FileResponse(Path(__file__).parent / "static" / "index.html")


@app.get("/health")
def health() -> dict:
    return {"ok": True}


@app.get("/api/report")
def get_report(fix: Fixes = ()) -> dict:
    return {**_report(fix), "example_attempt": DROPPED}


@app.post("/api/cutover")
def cutover(fix: Fixes = ()) -> dict:
    result = _report(fix)
    if result["blockers"]:
        raise HTTPException(409, f"{len(result['blockers'])} checks still fail")
    return checks.cutover_record(result)


@app.get("/api/trace/{attempt_id}")
def get_trace(attempt_id: str, fix: Fixes = ()) -> dict:
    with lock:
        row = checks.trace(db, attempt_id.strip().upper(), "loader" in fix)
    if row is None:
        raise HTTPException(404, "No attempt with that ID")
    return row
