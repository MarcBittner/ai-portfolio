from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel, Field

from . import agent, data, evals, mcp, semantic
from .pipeline import Warehouse

WEB = Path(__file__).parent / "web"
state = {}


@asynccontextmanager
async def lifespan(_app):
    state["warehouse"] = Warehouse()
    yield


app = FastAPI(title="Purchasing answers desk", lifespan=lifespan)


def warehouse():
    return state["warehouse"]


class Load(BaseModel):
    feed: str


class Question(BaseModel):
    question: str = Field(min_length=1, max_length=200)
    role: str = "ops"


def visitor(request):
    return request.headers.get("x-forwarded-for", "anon").split(",")[0]


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/")
def index():
    return FileResponse(WEB / "index.html")


@app.get("/api/overview")
def overview():
    return {"load": warehouse().first_load, "feeds": data.FEEDS, "model": agent.model_configured(),
            "roles": {k: r["label"] for k, r in semantic.ROLES.items()},
            "metrics": {k: {"label": v["label"], "means": v["means"]} for k, v in semantic.METRICS.items()},
            "splits": {k: v["label"] for k, v in semantic.SPLITS.items()},
            "monitoring": agent.monitoring()}


@app.post("/api/load")
def load(body: Load):
    try:
        return warehouse().run(body.feed)
    except ValueError as error:
        raise HTTPException(422, str(error)) from error


@app.get("/api/metric")
def metric(metric: str, role: str = "ops", split: str = "week", weeks: int = 4):
    try:
        return semantic.query(warehouse(), role, metric, split, weeks)
    except semantic.Denied as denial:
        raise HTTPException(403, str(denial)) from denial
    except ValueError as error:
        raise HTTPException(422, str(error)) from error


@app.post("/api/ask")
def ask(body: Question, request: Request):
    if body.role not in semantic.ROLES:
        raise HTTPException(422, "unknown role")
    answer = agent.ask(warehouse(), body.role, body.question, visitor(request))
    return {**answer, "monitoring": agent.monitoring()}


@app.post("/api/evals")
def run_evals(request: Request):
    return evals.run(warehouse(), visitor(request))


@app.post("/mcp")
async def serve_mcp(request: Request):
    role = mcp.TOKENS.get(request.headers.get("authorization", "").removeprefix("Bearer "))
    if role is None:
        return JSONResponse({"error": "send a bearer token"}, 401)
    try:
        message = await request.json()
    except ValueError:
        return JSONResponse({"jsonrpc": "2.0", "id": None, "error": {"code": -32700, "message": "parse error"}}, 400)
    reply = mcp.handle(warehouse(), role, message)
    return Response(status_code=202) if reply is None else JSONResponse(reply)
