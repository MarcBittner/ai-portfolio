from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, Response
from pydantic import BaseModel, Field

from . import evals, mcp
from .agent import Agent
from .data import FINDINGS, USERS

app = FastAPI(title="release-remediation-agent")
agent = Agent()


class Start(BaseModel):
    finding_id: str
    user: str = "dev"


class Decision(BaseModel):
    run_id: str
    user: str
    approve: bool


class Query(BaseModel):
    query: str = Field(min_length=1, max_length=300)
    user: str = "dev"
    strategy: str = "hybrid+rerank"


def known(table: dict, key: str) -> str:
    if key not in table:
        raise HTTPException(404, f"unknown: {key}")
    return key


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/")
def index():
    return FileResponse(Path(__file__).parent / "static" / "index.html")


@app.get("/api/findings")
def findings():
    return [{"id": i, **{k: f[k] for k in ("release", "severity", "title", "detail")}} for i, f in FINDINGS.items()]


@app.post("/api/runs")
def start(body: Start):
    return agent.start(known(FINDINGS, body.finding_id), known(USERS, body.user))


@app.post("/api/decisions")
def decide(body: Decision):
    known(USERS, body.user)
    try:
        return agent.decide(body.run_id, body.user, body.approve)
    except PermissionError as e:
        raise HTTPException(403, str(e)) from e
    except (LookupError, KeyError) as e:
        raise HTTPException(409, "this run is not waiting for a decision") from e


@app.post("/api/search")
def search(body: Query):
    if body.strategy not in agent.index.STRATEGIES:
        raise HTTPException(404, "unknown strategy")
    return agent.index.search(body.query, USERS[known(USERS, body.user)]["role"], body.strategy)


@app.get("/api/audit")
def audit():
    return agent.audit[-20:]


@lru_cache(maxsize=1)
def _report():
    return evals.report()


@app.get("/api/evals")
def run_evals():
    return _report()


@app.post("/mcp")
def mcp_endpoint(message: dict):
    reply = mcp.handle(message)
    return Response(status_code=202) if reply is None else reply
