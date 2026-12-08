"""FastAPI service: investigations, the query engine, approvals, a small MCP
workflow and the static notebook UI. State is in memory and rebuilt on start."""

from __future__ import annotations

import json
import time
import uuid
from collections import OrderedDict
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel

from pipewatch import __version__, evaluate, llm, narrate, postmortem, query, skills
from pipewatch.agent import events_for, investigate
from pipewatch.events import SCENARIOS

STATIC = Path(__file__).parent / "static"
MAX_INVESTIGATIONS = 200

app = FastAPI(title="event-pipeline-reliability-agent", version=__version__)
_inv: OrderedDict[str, dict] = OrderedDict()
_audit: list[dict] = []
_eval_cache: dict = {}


def _visitor(request: Request) -> str:
    fwd = request.headers.get("x-forwarded-for", "")
    return (fwd.split(",")[0].strip() or (request.client.host if request.client else ""))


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
    return [{"id": s.id, "title": s.title, "blurb": s.blurb, "stage": s.alert_stage,
             "signal": s.alert_signal, "guided": s.guided} for s in SCENARIOS.values()]


class StartReq(BaseModel):
    scenario: str
    seed: int = 0


@app.post("/api/investigations")
def start(req: StartReq) -> dict:
    return _start(req.scenario, req.seed % 1000)


@app.get("/api/investigations/{inv_id}")
def get_investigation(inv_id: str) -> dict:
    return _get(inv_id)


@app.get("/api/investigations/{inv_id}/cells/{cell_id}")
def get_cell(inv_id: str, cell_id: str) -> dict:
    for c in _get(inv_id)["cells"]:
        if c["id"] == cell_id:
            return c
    raise HTTPException(404, "unknown cell")


@app.get("/api/investigations/{inv_id}/postmortem")
def get_postmortem(inv_id: str) -> dict:
    return {"markdown": postmortem.draft(_get(inv_id))}


@app.post("/api/investigations/{inv_id}/narrate")
def narrate_inv(inv_id: str, request: Request) -> dict:
    inv = _get(inv_id)
    inv["narrative"] = narrate.narrate(inv, _visitor(request))
    return inv["narrative"]


class QueryReq(BaseModel):
    scenario: str
    seed: int = 0
    spec: dict


def _run_query(scenario: str, seed: int, spec: dict) -> dict:
    if scenario not in SCENARIOS:
        raise HTTPException(404, f"unknown scenario {scenario!r}")
    try:
        return query.run(events_for(scenario, seed % 1000), spec)
    except query.QueryError as exc:
        raise HTTPException(422, str(exc)) from exc


@app.post("/api/query")
def run_query(req: QueryReq) -> dict:
    return _run_query(req.scenario, req.seed, req.spec)


class AskReq(BaseModel):
    scenario: str
    seed: int = 0
    question: str


@app.post("/api/ask")
def ask(req: AskReq, request: Request) -> dict:
    sc = SCENARIOS.get(req.scenario)
    if sc is None:
        raise HTTPException(404, "unknown scenario")
    written = narrate.ask(req.question[:200], sc.alert_stage, _visitor(request))
    return {**written, "result": _run_query(req.scenario, req.seed, written["spec"])}


def _decide(inv_id: str, decision: str) -> dict:
    inv = _get(inv_id)
    p = inv["proposal"]
    if p is None:
        raise HTTPException(409, "this investigation proposes no action")
    if p["status"] != "pending":
        raise HTTPException(409, f"action already {p['status']}")
    if decision == "approve" and not p["policy_ok"]:
        failed = "; ".join(c["rule"] for c in p["policy"] if not c["ok"])
        raise HTTPException(409, f"blocked by policy: {failed}")
    p["status"] = "executed (simulated)" if decision == "approve" else "rejected"
    entry = {"at": int(time.time()), "investigation": inv_id, "action": p["kind"],
             "target": p["target"], "decision": decision, "actor": "visitor",
             "status": p["status"]}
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
    {"name": "list_incidents", "description": "List the seeded pipeline incidents.",
     "inputSchema": {"type": "object", "properties": {}}},
    {"name": "run_query", "description": "Run a query over a scenario's pipeline observations.",
     "inputSchema": {"type": "object", "required": ["scenario", "spec"], "properties": {
         "scenario": {"type": "string"}, "spec": {"type": "object"}}}},
    {"name": "investigate", "description": "Investigate a scenario's alert; returns the "
     "notebook, the conclusion and a proposed action (never executed here).",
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
                   "serverInfo": {"name": "event-pipeline-reliability-agent",
                                  "version": __version__}})
    if method == "tools/list":
        return ok({"tools": TOOLS})
    if method == "tools/call":
        name, args = params.get("name"), params.get("arguments") or {}
        try:
            if name == "list_incidents":
                out = scenarios()
            elif name == "run_query":
                out = _run_query(args.get("scenario", ""), 0, args.get("spec") or {})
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
