from __future__ import annotations

import os
import uuid
from collections import OrderedDict
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from . import agent, llm
from .data import ARTICLES, INCIDENTS, USERS
from .evaluate import evaluate
from .planner import ClaudePlanner, RulesPlanner
from .retrieval import MIN_SCORE, search
from .tools import TOOLS

app = FastAPI(title="ServiceNow incident agent with approval gates")
RUNS: OrderedDict[str, dict] = OrderedDict()
STATIC = Path(__file__).parent / "static"


class RunRequest(BaseModel):
    number: str
    fooled: bool = False


class Decision(BaseModel):
    index: int = Field(ge=0)
    user: str
    approve: bool = True


class Query(BaseModel):
    query: str = Field(max_length=300)
    user: str


def _planner(fooled: bool):
    key = os.environ.get("ANTHROPIC_API_KEY", "")
    return ClaudePlanner(key, TOOLS) if key else RulesPlanner(fooled)


def _record(run_id: str) -> dict:
    if run_id not in RUNS:
        raise HTTPException(404, "that run has expired; run the agent again")
    return RUNS[run_id]


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")


@app.get("/api/state")
def state() -> dict:
    return {"incidents": INCIDENTS, "users": USERS, "planner": _planner(False).label}


@app.post("/api/run")
def run(req: RunRequest) -> dict:
    if req.number not in {i["number"] for i in INCIDENTS}:
        raise HTTPException(404, "unknown incident")
    record = agent.run(req.number, _planner(req.fooled))
    run_id = uuid.uuid4().hex[:12]
    RUNS[run_id] = record
    while len(RUNS) > 200:
        RUNS.popitem(last=False)
    return {"id": run_id, **record}


@app.post("/api/runs/{run_id}/decision")
def decision(run_id: str, d: Decision) -> dict:
    record = _record(run_id)
    if d.index >= len(record["approvals"]):
        raise HTTPException(404, "no such action")
    why = agent.approve(record, d.index, d.user, d.approve)
    if why:
        raise HTTPException(403, why)
    return {"id": run_id, **record}


@app.post("/api/runs/{run_id}/reply")
def reply(run_id: str) -> dict:
    """A caller-facing reply. The model only rewords the cited article; code checks the citation."""
    record = _record(run_id)
    cites = record["result"]["citations"]
    match = next((m for m in record["matches"] if m["article"] in cites), None)
    if not match:
        return {"text": "Thank you. A service desk colleague will look at this and reply to you.", "tier": "offline",
                "label": "fixed template (nothing to cite)"}
    fallback = f"Hello, please try this: {match['text']} (Source: {match['article']})"
    out = llm.chat("Rewrite the knowledge text as a short, polite reply to the caller. Add no steps and no promises. Plain text.",
                   match["text"], fallback, visitor=run_id, max_tokens=180)
    if out["tier"] != "offline" and match["article"] not in out["text"]:
        out["text"] += f" (Source: {match['article']})"
    return out


@app.post("/api/search")
def knowledge(q: Query) -> dict:
    if q.user not in USERS:
        raise HTTPException(404, "unknown user")
    roles = USERS[q.user]["roles"]
    return {"roles": roles, "min_score": MIN_SCORE, "matches": search(q.query, roles, ARTICLES, k=4),
            "readable": sum(bool(set(a["roles"]) & set(roles)) for a in ARTICLES), "total": len(ARTICLES)}


@app.get("/api/eval")
def run_eval() -> dict:
    return evaluate()
