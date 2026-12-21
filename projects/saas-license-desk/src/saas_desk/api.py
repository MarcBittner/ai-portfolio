from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import FileResponse, PlainTextResponse
from pydantic import BaseModel

from . import core, data

app = FastAPI(title="saas-license-desk")
STATIC = Path(__file__).parent / "static"


class Ticket(BaseModel):
    text: str


class Reclaim(BaseModel):
    finding_id: str


@app.get("/health")
def health() -> dict:
    return {"ok": True}


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")


@app.get("/api/summary")
def summary() -> dict:
    return core.summary()


@app.get("/api/roster")
def roster() -> list[dict]:
    return [core.STATE.emp(r[0]) for r in data.ROSTER]


@app.get("/api/apps")
def apps() -> list[dict]:
    return core.app_table()


@app.get("/api/reconcile")
def reconcile() -> dict:
    return core.reconcile()


@app.post("/api/reclaim")
def reclaim(body: Reclaim) -> dict:
    try:
        return core.reclaim(body.finding_id)
    except KeyError:
        raise HTTPException(404, "unknown finding") from None
    except ValueError as e:
        raise HTTPException(409, str(e)) from None


@app.post("/api/reset")
def reset() -> dict:
    core.STATE.reset()
    return core.summary()


@app.get("/api/hire")
def hire(role: str, name: str = "New hire") -> dict:
    try:
        return core.hire(role, name)
    except ValueError as e:
        raise HTTPException(404, str(e)) from None


@app.get("/api/roles")
def roles() -> list[str]:
    return list(data.NEW_HIRE_STACKS)


@app.get("/api/forecast")
def forecast(new_hires: int = Query(10, ge=0, le=200)) -> dict:
    return core.forecast(new_hires)


@app.post("/api/triage")
def triage(t: Ticket) -> dict:
    if not t.text.strip():
        raise HTTPException(422, "empty request")
    return core.triage(t.text)


@app.get("/api/sop/{kind}")
def sop(kind: str) -> dict:
    try:
        return core.sop(kind)
    except KeyError:
        raise HTTPException(404, "unknown SOP") from None


@app.get("/api/register.csv")
def register() -> PlainTextResponse:
    return PlainTextResponse(core.export_csv(), media_type="text/csv")
