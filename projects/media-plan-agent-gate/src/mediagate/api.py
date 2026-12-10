from __future__ import annotations

import itertools
from collections import OrderedDict
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse, Response
from pydantic import BaseModel, Field

from . import llm, tools
from .agent import BASE_PROMPT, PRESETS, Config, run
from .data import BRIEFS, BY_ID
from .evaluate import compare, suite

app = FastAPI(title="Media planning agent eval gate")
STATIC = Path(__file__).parent / "static"
RUNS: OrderedDict[str, dict] = OrderedDict()
_ids = itertools.count(1)


class RunBody(BaseModel):
    brief_id: str
    prompt: str = Field(BASE_PROMPT, max_length=1500)
    planner: Literal["scripted", "model"] = "scripted"


class EvalBody(BaseModel):
    prompt: str = Field(BASE_PROMPT, max_length=1500)


class ApproveBody(BaseModel):
    run_id: str
    approver: str = Field("", max_length=60)


def _visitor(request: Request) -> str:
    return request.headers.get("x-forwarded-for", request.client.host if request.client else "").split(",")[0].strip()


def _run(brief_id: str, config: Config, visitor: str = "") -> dict:
    if brief_id not in BY_ID:
        raise HTTPException(404, "unknown brief")
    result = run(brief_id, config, visitor)
    result["run_id"] = f"run-{next(_ids)}"
    RUNS[result["run_id"]] = result
    while len(RUNS) > 200:
        RUNS.popitem(last=False)
    return result


@app.exception_handler(llm.LimitReached)
def limit(_: Request, __: llm.LimitReached) -> JSONResponse:
    return JSONResponse({"detail": "Free model allowance used up for this hour. The scripted planner still works."}, 429)


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "model_configured": llm.enabled()}


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")


@app.get("/api/info")
def info() -> dict:
    return {"briefs": [b.public() for b in BRIEFS], "presets": PRESETS, "model_configured": llm.enabled()}


@app.post("/api/run")
def run_brief(body: RunBody, request: Request) -> dict:
    return _run(body.brief_id, Config(body.prompt, body.planner), _visitor(request))


@app.post("/api/eval")
def evaluate(body: EvalBody) -> dict:
    return compare(suite(Config()), suite(Config(body.prompt)))


@app.post("/api/approve")
def approve(body: ApproveBody) -> dict:
    result = RUNS.get(body.run_id)
    if not result:
        raise HTTPException(404, "unknown run; run the agents again")
    try:
        return tools.book_plan(result["brief"]["id"], result["line_items"], body.approver)
    except PermissionError as e:
        raise HTTPException(403, str(e)) from e


@app.post("/mcp")
def mcp(message: dict) -> Response:
    reply = tools.mcp(message)
    return JSONResponse(reply) if reply else Response(status_code=202)


@app.get("/.well-known/agent-card.json")
def agent_card(request: Request) -> dict:
    base = f"https://{request.headers.get('host', 'localhost')}"
    return {"protocolVersion": "0.3.0", "name": "Media planning agent", "description": "Drafts a media plan for a brief. Booking stays with a person.",
            "url": f"{base}/a2a", "preferredTransport": "JSONRPC", "version": "0.1.0", "capabilities": {"streaming": False},
            "defaultInputModes": ["application/json"], "defaultOutputModes": ["application/json"],
            "skills": [{"id": "plan_media", "name": "Plan media", "description": "Send a data part {\"brief_id\": ...}", "tags": ["media-planning"]}]}


@app.post("/a2a")
def a2a(message: dict) -> dict:
    mid = message.get("id")

    def error(code: int, text: str) -> dict:
        return {"jsonrpc": "2.0", "id": mid, "error": {"code": code, "message": text}}

    if message.get("method") != "message/send":
        return error(-32601, "method not found")
    try:
        brief_id = next(p["data"]["brief_id"] for p in message["params"]["message"]["parts"] if p.get("kind") == "data")
        known = brief_id in BY_ID
    except (KeyError, TypeError, StopIteration, AttributeError):
        return error(-32602, "send one data part with brief_id")
    if not known:
        return error(-32602, "unknown brief_id")
    result = _run(brief_id, Config())
    return {"jsonrpc": "2.0", "id": mid, "result": {
        "kind": "task", "id": result["run_id"], "contextId": brief_id,
        "status": {"state": "input-required", "message": {"kind": "message", "role": "agent", "messageId": f"{result['run_id']}-1",
                                                          "parts": [{"kind": "text", "text": "Plan drafted. A person must approve the booking."}]}},
        "artifacts": [{"artifactId": "plan", "parts": [{"kind": "data", "data": {"line_items": result["line_items"], "forecast": result["forecast"]}}]}]}}
