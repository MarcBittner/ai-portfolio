from datetime import date
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from .engine import Definition, Refused, reconcile, release
from .extracts import SAMPLE_REPORT, SAMPLE_SOURCE, compare
from .fixes import apply_fixes
from .sample import build_store
from .store import CONTROL_SQL, SAMPLE_SQL, TABLE_COLUMNS

STATIC = Path(__file__).parent / "static"
MAX_BODY = 1_000_000
MONTHS = Literal["2026-08", "2026-09", "2026-10", "2026-11"]

app = FastAPI(title="Readmission rate tie-out")
store = build_store()


class Question(BaseModel):
    """Everything the server needs. It keeps nothing between requests."""

    sql: str = Field(max_length=20_000)
    month: MONTHS
    window_days: int = Field(default=30, ge=1, le=90)
    planned_count: bool = False
    repairs: list[str] = Field(default=[], max_length=2)

    def definition(self):
        return Definition(self.month, self.window_days, self.planned_count)


class FixRequest(Question):
    causes: list[str] = Field(min_length=1, max_length=20)


class Extracts(BaseModel):
    source: str
    report: str
    key: str | None = None
    value: str | None = None


@app.middleware("http")
async def limit_body(request: Request, call_next):
    if request.method == "POST":
        size = request.headers.get("content-length", "")
        if not size.isdigit():
            return JSONResponse({"detail": "The request must state its length."}, 411)
        if int(size) > MAX_BODY:
            return JSONResponse({"detail": "Too large. Send at most 1 MB."}, 413)
    response = await call_next(request)
    response.headers["Cache-Control"] = "no-cache"
    return response


@app.exception_handler(Refused)
async def refused(request: Request, error: Refused):
    return JSONResponse({"detail": str(error)}, 409 if request.url.path == "/api/release" else 422)


@app.exception_handler(RequestValidationError)
async def invalid(_: Request, error: RequestValidationError):
    first = error.errors()[0]
    where = " ".join(str(p) for p in first["loc"] if p != "body")
    if first["type"] == "string_too_long":
        limit = first["ctx"]["max_length"]
        name = "The report SQL" if where == "sql" else where
        return JSONResponse({"detail": f"{name} is too long. The limit is {limit:,} characters."}, 422)
    return JSONResponse({"detail": f"{where}: {first['msg']}"}, 422)


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/api/sample")
def sample():
    return {
        "sql": SAMPLE_SQL,
        "control": CONTROL_SQL,
        "months": [{"id": m, "label": f"{date.fromisoformat(m + '-01'):%B %Y}"} for m in MONTHS.__args__],
        "tables": {t: list(c) for t, c in TABLE_COLUMNS.items()},
        "extracts": {"source": SAMPLE_SOURCE, "report": SAMPLE_REPORT, "key": "PAT_ENC_CSN_ID", "value": "ED_MINUTES"},
    }


@app.post("/api/reconcile")
def post_reconcile(q: Question):
    return reconcile(store, q.sql, q.definition(), q.repairs)


@app.post("/api/fix")
def post_fix(q: FixRequest):
    sql, done, missing = apply_fixes(q.sql, q.causes, q.definition())
    if not done:
        return JSONResponse({"detail": "Your SQL is written differently, so change it by hand as described."}, 409)
    return {"sql": sql, "applied": done, "not_applied": missing}


@app.post("/api/release")
def post_release(q: Question):
    return release(store, q.sql, q.definition(), q.repairs)


@app.post("/api/compare")
def post_compare(x: Extracts):
    return compare(x.source, x.report, x.key, x.value)


@app.get("/")
def page():
    return FileResponse(STATIC / "index.html")


app.mount("/static", StaticFiles(directory=STATIC), name="static")
