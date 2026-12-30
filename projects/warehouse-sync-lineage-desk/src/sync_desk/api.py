from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel, Field

from . import compare as reconcile
from . import flow, govern

app = FastAPI(title="Record sync and lineage desk", version="0.1.0")
PAGE = Path(__file__).parent / "static" / "index.html"
MAX_CHARS = 500_000


class Guards(BaseModel):
    upsert: bool = False
    version_check: bool = False
    retry: bool = False
    dead_letter: bool = False


class Extracts(BaseModel):
    source: str = Field(max_length=MAX_CHARS)
    target: str = Field(max_length=MAX_CHARS)
    key: str = Field(min_length=1, max_length=100)


def refuse(field: str, message: str) -> JSONResponse:
    return JSONResponse({"error": {"field": field, "message": message}}, status_code=422)


@app.exception_handler(RequestValidationError)
async def invalid(_: Request, error: RequestValidationError) -> JSONResponse:
    first = error.errors()[0]
    return refuse(str(first["loc"][-1]), first["msg"])


@app.get("/")
def page() -> FileResponse:
    return FileResponse(PAGE)


@app.get("/health")
def health() -> dict:
    return {"ok": True}


@app.post("/api/run")
def run(guards: Guards) -> dict:
    return flow.run(guards.model_dump())


@app.get("/api/lineage")
def lineage(field: str = "billing.time_entry.hours"):
    if field not in govern.SOURCE_FIELDS:
        return refuse("field", f"unknown source field; one of: {', '.join(govern.SOURCE_FIELDS)}")
    return {"fields": govern.SOURCE_FIELDS, **govern.impact(field)}


@app.get("/api/access")
def access(role: str = "ANALYST"):
    if role not in govern.ROLES:
        return refuse("role", f"unknown role; one of: {', '.join(govern.ROLES)}")
    return {"roles": list(govern.ROLES), "sql": govern.snowflake_sql(), **govern.view(role)}


@app.post("/api/compare")
def compare(extracts: Extracts):
    try:
        return reconcile.compare(extracts.source, extracts.target, extracts.key)
    except reconcile.BadInput as error:
        return refuse(error.field, str(error))
