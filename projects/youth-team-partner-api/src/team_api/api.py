"""HTTP surface: the partner GraphQL endpoint and the page's helpers."""

from __future__ import annotations

import time
from collections import OrderedDict
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel, Field

from . import events, graph, limits, llm, review
from .data import APPS, SAMPLE_REQUESTS, SCOPES, teams

app = FastAPI(title="youth-team-partner-api", version="0.1.0")
STATIC = Path(__file__).parent / "static"


class Workspace:
    def __init__(self) -> None:
        self.teams = teams()
        self.grants: dict[tuple[str, str], set[str]] = {}
        self.buckets: dict[tuple[str, str], limits.Bucket] = {}
        self.audit = events.Audit()


SPACES: OrderedDict[str, Workspace] = OrderedDict()


def visitor(request: Request) -> str:
    return request.headers.get("x-visitor-id", "public")[:64]


def space(request: Request) -> Workspace:
    key = visitor(request)
    ws = SPACES.pop(key, None) or Workspace()
    SPACES[key] = ws
    while len(SPACES) > 200:
        SPACES.popitem(last=False)
    return ws


class Target(BaseModel):
    app: str
    team: str


def check(ws: Workspace, t: Target) -> None:
    if t.app not in APPS or t.team not in ws.teams:
        raise HTTPException(404, "unknown app or team")


class Install(Target):
    scopes: list[str] = Field(max_length=10)


class Query(Target):
    query: str = Field(max_length=graph.MAX_QUERY)


class Review(BaseModel):
    pitch: str = Field(min_length=5, max_length=600)
    requested: list[str] = Field(max_length=10)
    use_model: bool = False


class Ask(BaseModel):
    request: str = Field(min_length=5, max_length=600)
    use_model: bool = False


class Hooks(BaseModel):
    team: str
    mode: str
    dedupe: bool = False


class Burst(BaseModel):
    n: int = Field(default=15, ge=1, le=40)


@app.exception_handler(llm.LimitReached)
def limit(*_) -> JSONResponse:
    return JSONResponse({"detail": "free model limit reached; untick the model box"}, 429)


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")


@app.get("/api/overview")
def overview() -> dict:
    return {"apps": APPS, "scopes": SCOPES, "sdl": graph.SDL.strip(), "max_cost": graph.MAX_COST,
            "teams": {k: f"{v['name']} ({v['ageGroup']})" for k, v in teams().items()},
            "requests": SAMPLE_REQUESTS, "rate_policy": limits.burst(1)["policy"]}


@app.post("/api/install")
def install(body: Install, request: Request) -> dict:
    ws = space(request)
    check(ws, body)
    granted = set(body.scopes) & set(APPS[body.app]["requested"])
    ws.grants[(body.app, body.team)] = granted
    ws.audit.add(body.app, body.team, "install", "ok", sorted(granted))
    return {"granted": sorted(granted)}


@app.post("/graphql", response_model=None)
def run_graphql(body: Query, request: Request) -> dict | JSONResponse:
    ws = space(request)
    check(ws, body)
    key = (body.app, body.team)
    granted = ws.grants.get(key)
    if granted is None:
        ws.audit.add(body.app, body.team, "graphql", "not_installed", [])
        raise HTTPException(403, "this team has not installed the app")
    now = time.monotonic()
    ok, retry = ws.buckets.setdefault(key, limits.Bucket(now)).take(now)
    if not ok:
        ws.audit.add(body.app, body.team, "graphql", "rate_limited", [])
        return JSONResponse({"detail": f"rate limited: {limits.burst(1)['policy']}; retry in {retry} s"},
                            429, headers={"Retry-After": str(retry)})
    result = graph.execute(body.query, ws.teams[body.team], granted)
    old = [d["field"] for d in result["deprecated"]]
    ws.audit.add(body.app, body.team, "graphql", result["status"], result["denied"], old)
    headers = {"Deprecation": "true", "Sunset": graph.SUNSET} if old else {}
    return JSONResponse(result | {"granted": sorted(granted)}, headers=headers)


@app.post("/api/burst")
def burst(body: Burst) -> dict:
    return limits.burst(body.n)


@app.get("/api/deprecations")
def deprecations(request: Request) -> dict:
    ws = space(request)
    return {"sunset": graph.SUNSET, "usage": ws.audit.deprecated_usage()}


@app.post("/api/review")
def scope_review(body: Review, request: Request) -> dict:
    requested = [s for s in body.requested if s in SCOPES]
    return review.scope_review(body.pitch, requested, body.use_model, visitor(request))


@app.post("/api/webhooks")
def webhooks(body: Hooks, request: Request) -> dict:
    ws = space(request)
    if body.team not in ws.teams or body.mode not in events.MODES:
        raise HTTPException(404, "unknown team or mode")
    return events.deliver(ws.teams[body.team]["games"], body.mode, body.dedupe)


@app.get("/api/audit")
def audit(request: Request) -> dict:
    ws = space(request)
    return {"rows": ws.audit.rows[-30:], "broken_at": ws.audit.verify(), "health": ws.audit.health()}


@app.post("/api/audit/tamper")
def tamper(request: Request) -> dict:
    ws = space(request)
    if not ws.audit.rows:
        raise HTTPException(409, "nothing in the log yet")
    row = ws.audit.rows[len(ws.audit.rows) // 2]
    row["result"] = "ok" if row["result"] != "ok" else "forbidden"
    return audit(request)


@app.post("/api/triage")
def triage(body: Ask, request: Request) -> dict:
    return review.triage(body.request, body.use_model, visitor(request))
