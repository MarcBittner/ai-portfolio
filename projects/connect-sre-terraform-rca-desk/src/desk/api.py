from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse

from desk import __version__, engine
from desk.fixtures import DR_DRILLS, INCIDENTS, PLANS

STATIC = Path(__file__).parent / "static"
app = FastAPI(title="connect-sre-terraform-rca-desk", version=__version__)


def _get(table: dict, key: str) -> str:
    if key not in table:
        raise HTTPException(404, f"unknown id {key!r}")
    return key


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "version": __version__, "plans": len(PLANS), "incidents": len(INCIDENTS), "drills": len(DR_DRILLS)}


@app.get("/api/catalog")
def catalog() -> dict:
    return {"plans": [{"id": k, "title": v["title"]} for k, v in PLANS.items()],
            "incidents": [{"id": k, "title": v["title"]} for k, v in INCIDENTS.items()],
            "drills": [{"id": k, "title": v["title"]} for k, v in DR_DRILLS.items()]}


@app.get("/api/plan/{pid}")
def plan(pid: str) -> dict:
    return engine.review_plan(_get(PLANS, pid))


@app.get("/api/rca/{iid}")
def rca(iid: str) -> dict:
    return engine.rca(_get(INCIDENTS, iid))


@app.get("/api/dr/{did}")
def dr(did: str) -> dict:
    return engine.dr(_get(DR_DRILLS, did))


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")
