from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from . import engine
from .data import OSQUERY_VIEWS, SCHEMA
from .kql import QueryError

app = FastAPI(title="incident-hunt-query-desk")
STATIC = Path(__file__).parent / "static"


class Q(BaseModel):
    lang: str
    text: str = Field(max_length=2000)


class Plan(BaseModel):
    host: str


class Verify(BaseModel):
    path: str
    content: str = Field(max_length=2000)


def _guard(fn, *a):
    try:
        return fn(*a)
    except QueryError as e:
        raise HTTPException(400, str(e)) from e


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


@app.get("/api/schema")
def schema():
    return {"tables": SCHEMA, "osquery": list(OSQUERY_VIEWS), "guided": [{k: s[k] for k in ("id", "question", "lang", "query")} for s in engine.GUIDED]}


@app.get("/api/guided")
def guided():
    return engine.guided()


@app.post("/api/query")
def query(q: Q):
    return _guard(engine.query, q.lang, q.text)


@app.get("/api/coverage")
def coverage():
    return engine.coverage()


@app.post("/api/collect")
def collect(p: Plan):
    return _guard(engine.collection_plan, p.host)


@app.post("/api/verify")
def verify(v: Verify):
    return _guard(engine.verify_artifact, v.path, v.content)
