"""FastAPI service: tickets, the query explainer, investigations, approvals, a small MCP
endpoint and the static page. State is in memory and rebuilt on start."""

from __future__ import annotations

import json
import time
import uuid
from collections import OrderedDict
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel

from tsdb_expert import __version__, evaluate, llm, narrate, skills, tsdb
from tsdb_expert.agent import case_for, investigate
from tsdb_expert.sim import SCENARIOS

STATIC = Path(__file__).parent / "static"
MAX_INVESTIGATIONS = 200

app = FastAPI(title="metrics-support-expert-agent", version=__version__)
_inv: OrderedDict[str, dict] = OrderedDict()
_audit: list[dict] = []
_eval_cache: dict = {}


def _visitor(request: Request) -> str:
    fwd = request.headers.get("x-forwarded-for", "")
    return fwd.split(",")[0].strip() or (request.client.host if request.client else "")


def _get(inv_id: str) -> dict:
    if inv_id not in _inv:
        raise HTTPException(404, "unknown investigation")
    return _inv[inv_id]


def _start(scenario: str, seed: int) -> dict:
    if scenario not in SCENARIOS:
        raise HTTPException(404, f"unknown scenario {scenario!r}")
    inv = investigate(scenario, seed)
    inv["id"] = "inv-" + uuid.uuid4().hex[:8]
    _inv[inv["id"]] = inv
    while len(_inv) > MAX_INVESTIGATIONS:
        _inv.popitem(last=False)
    return inv


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "version": __version__, "scenarios": len(SCENARIOS),
            "gateway": llm.configured()}


@app.get("/api/scenarios")
def scenarios() -> list[dict]:
    return [{"id": s.id, "title": s.title, "blurb": s.blurb, "guided": s.guided,
             "ticket": case_for(s.id, 0).ticket} for s in SCENARIOS.values()]


class StartReq(BaseModel):
    scenario: str
    seed: int = 0


@app.post("/api/investigations")
def start(req: StartReq) -> dict:
    return _start(req.scenario, req.seed % 1000)


@app.get("/api/investigations/{inv_id}")
def get_investigation(inv_id: str) -> dict:
    return _get(inv_id)


@app.post("/api/investigations/{inv_id}/narrate")
def narrate_inv(inv_id: str, request: Request) -> dict:
    inv = _get(inv_id)
    inv["narrative"] = narrate.narrate(inv, _visitor(request))
    return inv["narrative"]


class ExplainReq(BaseModel):
    scenario: str
    seed: int = 0
    query: str
    range: str = "1h"
    step: str = "1m"


def _explain(scenario: str, seed: int, query: str, rng: str, step: str) -> dict:
    if scenario not in SCENARIOS:
        raise HTTPException(404, f"unknown scenario {scenario!r}")
    try:
        return tsdb.explain(case_for(scenario, seed % 1000), query, rng, step)
    except tsdb.QueryError as exc:
        raise HTTPException(422, str(exc)) from exc


@app.post("/api/explain")
def explain(req: ExplainReq) -> dict:
    return _explain(req.scenario, req.seed, req.query, req.range, req.step)


def _decide(inv_id: str, decision: str) -> dict:
    inv = _get(inv_id)
    p = inv["proposal"]
    if p is None:
        raise HTTPException(409, "this investigation proposes no action")
    if p["status"] != "pending":
        raise HTTPException(409, f"action already {p['status']}")
    p["status"] = "approved (simulated)" if decision == "approve" else "rejected"
    entry = {"at": int(time.time()), "investigation": inv_id, "action": p["kind"],
             "decision": decision, "actor": "visitor", "status": p["status"]}
    _audit.append(entry)
    return {"proposal": p, "audit": entry}


@app.post("/api/investigations/{inv_id}/approve")
def approve(inv_id: str) -> dict:
    return _decide(inv_id, "approve")


@app.post("/api/investigations/{inv_id}/reject")
def reject(inv_id: str) -> dict:
    return _decide(inv_id, "reject")


@app.get("/api/audit")
def audit() -> list[dict]:
    return _audit[-50:]


@app.get("/api/skills")
def list_skills() -> list[dict]:
    return [{k: v for k, v in s.items() if k != "sections"} | {
        "sections": [x["heading"] for x in s["sections"]]} for s in skills.load().values()]


@app.get("/api/skills/{skill_id}")
def get_skill(skill_id: str) -> dict:
    if skill_id not in skills.load():
        raise HTTPException(404, "unknown skill")
    return skills.load()[skill_id]


@app.get("/api/eval")
def get_eval() -> dict:
    if not _eval_cache:
        _eval_cache.update(evaluate.run())
    return _eval_cache


TOOLS = [
    {"name": "list_tickets", "description": "List the seeded support tickets.",
     "inputSchema": {"type": "object", "properties": {}}},
    {"name": "explain_query", "description": "Reproduce a query in a ticket's simulated "
     "database and return series matched, samples scanned and estimated cost.",
     "inputSchema": {"type": "object", "required": ["scenario", "query"], "properties": {
         "scenario": {"type": "string"}, "query": {"type": "string"},
         "range": {"type": "string"}, "step": {"type": "string"}}}},
    {"name": "investigate", "description": "Investigate a ticket; returns the notebook, the "
     "diagnosis, a draft reply and a proposed change (never applied here).",
     "inputSchema": {"type": "object", "required": ["scenario"],
                     "properties": {"scenario": {"type": "string"}}}},
]


@app.post("/mcp")
async def mcp(request: Request) -> dict:
    msg = await request.json()
    mid, method, params = msg.get("id"), msg.get("method", ""), msg.get("params") or {}

    def ok(result):
        return {"jsonrpc": "2.0", "id": mid, "result": result}

    def err(code, text):
        return {"jsonrpc": "2.0", "id": mid, "error": {"code": code, "message": text}}

    if method == "initialize":
        return ok({"protocolVersion": "2024-11-05", "capabilities": {"tools": {}},
                   "serverInfo": {"name": "metrics-support-expert-agent",
                                  "version": __version__}})
    if method == "tools/list":
        return ok({"tools": TOOLS})
    if method == "tools/call":
        name, args = params.get("name"), params.get("arguments") or {}
        try:
            if name == "list_tickets":
                out = scenarios()
            elif name == "explain_query":
                out = _explain(args.get("scenario", ""), 0, args.get("query", ""),
                               args.get("range", "1h"), args.get("step", "1m"))
            elif name == "investigate":
                out = _start(args.get("scenario", ""), 0)
            else:
                return err(-32601, f"unknown tool {name!r}")
        except HTTPException as exc:
            return ok({"isError": True, "content": [{"type": "text", "text": exc.detail}]})
        return ok({"content": [{"type": "text", "text": json.dumps(out)}]})
    return err(-32601, f"unknown method {method!r}")


@app.get("/", include_in_schema=False)
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")
