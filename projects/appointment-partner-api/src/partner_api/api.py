"""HTTP surface: the partner GraphQL endpoint and the page's helpers."""

from __future__ import annotations

from collections import OrderedDict
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel, Field

from . import events, graph, llm, review
from .data import APPS, SAMPLE_REQUESTS, SCOPES, businesses

app = FastAPI(title="appointment-partner-api", version="0.1.0")
STATIC = Path(__file__).parent / "static"


class Workspace:
    def __init__(self) -> None:
        self.businesses = businesses()
        self.grants: dict[tuple[str, str], set[str]] = {}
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
    business: str


def check(ws: Workspace, t: Target) -> None:
    if t.app not in APPS or t.business not in ws.businesses:
        raise HTTPException(404, "unknown app or business")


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
    business: str
    mode: str
    dedupe: bool = False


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
            "businesses": {k: v["name"] for k, v in businesses().items()},
            "requests": SAMPLE_REQUESTS}


@app.post("/api/install")
def install(body: Install, request: Request) -> dict:
    ws = space(request)
    check(ws, body)
    granted = set(body.scopes) & set(APPS[body.app]["requested"])
    ws.grants[(body.app, body.business)] = granted
    ws.audit.add(body.app, body.business, "install", "ok", sorted(granted))
    return {"granted": sorted(granted)}


@app.post("/graphql")
def run_graphql(body: Query, request: Request) -> dict:
    ws = space(request)
    check(ws, body)
    granted = ws.grants.get((body.app, body.business))
    if granted is None:
        ws.audit.add(body.app, body.business, "graphql", "not_installed", [])
        raise HTTPException(403, "this business has not installed the app")
    result = graph.execute(body.query, ws.businesses[body.business], granted)
    ws.audit.add(body.app, body.business, "graphql", result["status"], result["denied"])
    return result | {"granted": sorted(granted)}


@app.post("/api/review")
def scope_review(body: Review, request: Request) -> dict:
    requested = [s for s in body.requested if s in SCOPES]
    return review.scope_review(body.pitch, requested, body.use_model, visitor(request))


@app.post("/api/webhooks")
def webhooks(body: Hooks, request: Request) -> dict:
    ws = space(request)
    if body.business not in ws.businesses or body.mode not in events.MODES:
        raise HTTPException(404, "unknown business or mode")
    return events.deliver(ws.businesses[body.business]["appointments"], body.mode, body.dedupe)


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
