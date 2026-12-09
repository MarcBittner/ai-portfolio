from __future__ import annotations

from dataclasses import asdict
from pathlib import Path
from typing import Annotated, Literal

from fastapi import Depends, FastAPI, Header, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel, Field

from .control import Sessions, Workspace
from .engine import AppDatabase
from .plans import PLANS

app = FastAPI(title="App database service")
sessions = Sessions()
INDEX = Path(__file__).parent / "static" / "index.html"


class NewApp(BaseModel):
    name: str = Field(min_length=1, max_length=40, pattern=r"^[a-z0-9][a-z0-9-]*$")
    description: str = Field(min_length=3, max_length=300)


class Query(BaseModel):
    sql: str = Field(min_length=1, max_length=4000)


class PlanChange(BaseModel):
    plan: Literal["free", "pro"]


class Drill(BaseModel):
    kind: Literal["runaway", "fill_disk", "cross_tenant", "burst"]


def workspace(x_session: Annotated[str, Header(max_length=64)] = "anonymous") -> Workspace:
    return sessions.get(x_session)


Space = Annotated[Workspace, Depends(workspace)]


def find(space: Workspace, app_id: str) -> AppDatabase:
    found = space.apps.get(app_id)
    if not found:
        raise HTTPException(404, "no such app; create it again")
    return found


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/")
def index():
    return FileResponse(INDEX)


@app.get("/api/state")
def state(space: Space):
    return {"apps": [a.usage() for a in list(space.apps.values())], "plans": [p.public() for p in PLANS.values()]}


@app.post("/api/apps")
def create(body: NewApp, space: Space, request: Request):
    visitor = request.headers.get("x-forwarded-for", "").split(",")[0].strip()
    return space.provision(body.name, body.description, visitor)


@app.post("/api/apps/{app_id}/query")
def query(app_id: str, body: Query, space: Space):
    target = find(space, app_id)
    result = target.query(body.sql)
    payload = {"result": asdict(result), "app": target.usage()}
    if result.code == "rate_limited":
        return JSONResponse(payload, status_code=429, headers={"Retry-After": str(max(1, round(result.retry_after)))})
    return payload


@app.post("/api/apps/{app_id}/plan")
def change_plan(app_id: str, body: PlanChange, space: Space):
    target = find(space, app_id)
    reason = target.set_plan(body.plan)
    if reason:
        raise HTTPException(409, reason)
    return {"app": target.usage()}


@app.post("/api/apps/{app_id}/drill")
def drill(app_id: str, body: Drill, space: Space):
    return space.drill(find(space, app_id), body.kind)
