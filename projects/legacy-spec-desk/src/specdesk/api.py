from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import HTMLResponse, JSONResponse
from pydantic import BaseModel, Field

from . import data, engine, tools

app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
jobs = engine.Jobs()
PAGE = Path(__file__).parent / "static" / "index.html"


class Source(BaseModel):
    rules: str = Field(max_length=4000)
    schema_sql: str = Field(max_length=2000)
    run_id: str = Field(default="", max_length=40)
    crash_after: int | None = Field(default=None, ge=1, le=4)


class Approved(Source):
    approved: list[str] = Field(max_length=80)


@app.middleware("http")
async def no_store(request, call_next):
    response = await call_next(request)
    response.headers["Cache-Control"] = "no-store"
    return response


@app.get("/", response_class=HTMLResponse)
def page():
    return PAGE.read_text()


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/api/sample")
def sample():
    return {"rules": data.RULES, "schema_sql": data.SCHEMA, "cases": data.CASES}


@app.post("/api/run")
def run(source: Source):
    return jobs.run(source.rules, source.schema_sql, source.crash_after, run_id=source.run_id)


@app.post("/api/package")
def build(body: Approved):
    out = engine.package(jobs.run(body.rules, body.schema_sql, flaky=False), body.approved)
    return JSONResponse(out, status_code=409 if out["refused"] else 200)


@app.post("/api/tool/{name}")
def tool(name: str):
    return tools.call(name[:40])
