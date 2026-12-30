from functools import lru_cache
from pathlib import Path

from fastapi import FastAPI, Query
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from . import core, data

app = FastAPI(title="District process primitives", docs_url=None, redoc_url=None, openapi_url=None)


@lru_cache(maxsize=1)
def base():
    reqs = data.requests()
    return reqs, core.classify(reqs)


class Plan(BaseModel):
    dropped: list[str] = Field(default_factory=list, max_length=60)


@app.get("/")
def index():
    return FileResponse(Path(__file__).parent / "static" / "index.html")


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/api/setup")
def setup():
    reqs, rows = base()
    return {"districts": data.DISTRICTS, "primitives": data.PRIMITIVES, "steps": rows, "requests": len(reqs), "cruft": [r["key"] for r in rows if r["kind"] == "cruft"]}


@app.post("/api/replay")
def replay(plan: Plan):
    reqs, rows = base()
    dropped = set(plan.dropped)
    return {"template": core.template(rows, dropped), "result": core.replay(dropped, reqs), "steps_before": len(rows), "steps_after": len(rows) - len(dropped & {r["key"] for r in rows})}


@app.get("/api/decide")
def decide(min_use: int = Query(60, ge=10, le=100), min_paying: int = Query(2, ge=0, le=5), max_upkeep: float = Query(2.0, ge=0, le=10)):
    return core.decide(min_use, min_paying, max_upkeep)
