"""Stateless: every request carries the files and rules, so no visitor sees another's data."""
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse, PlainTextResponse
from pydantic import BaseModel, Field

from . import access, handoff, samples, sql
from .pipeline import RULES, BadFile, Run, money

app = FastAPI(title="Lakehouse handoff desk", docs_url=None, redoc_url=None, openapi_url=None)
STATIC = Path(__file__).parent / "static"
MAX_BODY = 600_000


@app.middleware("http")
async def guard(request: Request, call_next):
    length = request.headers.get("content-length", "0")
    if request.method == "POST" and (not length.isdigit() or int(length) > MAX_BODY
                                     or "transfer-encoding" in request.headers):
        return JSONResponse({"detail": "Too large for this page"}, status_code=413)
    response = await call_next(request)
    response.headers["Cache-Control"] = "private, no-store"
    return response


class Load(BaseModel):
    files: dict[str, str]
    rules: dict[str, bool] = Field(default_factory=dict)


class Trace(Load):
    region: str = Field(max_length=100)
    month: str = Field(max_length=10)


class Table(Load):
    role: str = Field(max_length=40)
    table: str = Field(max_length=40)


def _run(load: Load) -> Run:
    try:
        return Run(load.files, load.rules)
    except BadFile as e:
        raise HTTPException(422, str(e)) from e


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


@app.get("/api/setup")
def setup():
    return {"samples": samples.SAMPLES, "rules": RULES, "platform": handoff.PLATFORM,
            "lineage": sql.LINEAGE, "tables": access.TABLES,
            "roles": {k: v["label"] for k, v in access.ROLES.items()}}


@app.get("/api/sample/{name}")
def sample(name: str):
    if name not in samples.SAMPLES:
        raise HTTPException(404, "unknown sample")
    return samples.files(name)


@app.post("/api/run")
def run_load(load: Load):
    run = _run(load)
    report = [{**r, "amount": money(r.pop("amount_cents"))} for r in run.report()]
    return {"published": run.published, "checks": run.checks, "log": run.log, "sql": run.statements,
            "report": report}


@app.post("/api/trace")
def trace(req: Trace):
    return _run(req).trace(req.region, req.month)


@app.post("/api/table")
def table(req: Table):
    if req.role not in access.ROLES or req.table not in access.TABLES:
        raise HTTPException(404, "unknown role or table")
    return access.read(_run(req), req.role, req.table)


@app.post("/api/handoff")
def paper(load: Load):
    return PlainTextResponse(handoff.paper(_run(load)), media_type="text/markdown")
