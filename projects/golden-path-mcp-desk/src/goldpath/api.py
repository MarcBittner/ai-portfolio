from __future__ import annotations

import json
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel, Field

from goldpath import agent, evaluate, llm, mcp, samples
from goldpath.metrics import scorecard
from goldpath.review import review

STATIC = Path(__file__).parent / "static"
MAX_BODY = 100_000
REVIEW_SYSTEM = "You are a code reviewer. In at most two short sentences tell the author what to fix first, using only the findings given. No numbers that are not in them."
BRIEF_SYSTEM = "You are a platform lead. In at most two short sentences recommend the first investment to engineering leadership, using only the facts given. Do not compute new numbers."

app = FastAPI(title="Golden path MCP desk")


class Ask(BaseModel):
    request: str = Field(min_length=3, max_length=600)


class Change(BaseModel):
    diff: str = Field(min_length=1, max_length=mcp.MAX_DIFF)
    explain: bool = False


def visitor(request: Request) -> str:
    return request.headers.get("x-forwarded-for", request.client.host if request.client else "").split(",")[0].strip()


def base_url(request: Request) -> str:
    return f"{request.headers.get('x-forwarded-proto', request.url.scheme)}://{request.headers.get('host', 'localhost:8080')}"


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")


@app.get("/api/samples")
def get_samples() -> dict:
    return {"requests": samples.REQUESTS, "diffs": samples.DIFFS}


@app.post("/api/agent")
def run_agent(body: Ask, request: Request) -> dict:
    planned = agent.plan(body.request, visitor(request))
    base = base_url(request)
    call = {"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": {"name": planned["tool"], "arguments": planned["arguments"]}}
    if planned["tool"] in ("scaffold_service", "delivery_scorecard"):
        return {"plan": planned, "call": call, "response": mcp.handle(call, base)}
    message = "Paste the diff in tab 2: the review tool needs it." if planned["tool"] == "review_change" else "No platform tool does that. Destructive or off-path work needs a person."
    return {"plan": planned, "call": None, "response": None, "message": message}


@app.post("/api/review")
def run_review(body: Change, request: Request) -> dict:
    result = review(body.diff)
    if body.explain and result["findings"]:
        facts = "; ".join(f"{f['title']} in {f['file']} line {f['line']}: {f['fix']}" for f in result["findings"][:4])
        reply, label = llm.chat(REVIEW_SYSTEM, facts, 60, visitor(request))
        template = f"Start with: {result['findings'][0]['title'].lower()} in {result['findings'][0]['file']}; {result['findings'][0]['fix']}."
        if reply and llm.numbers_grounded(reply, facts):
            result["comment"] = {"text": reply, "label": f"written by {label}; the verdict was decided by code"}
        else:
            result["comment"] = {"text": template, "label": f"template ({label}{', reply rejected: unsupported number' if reply else ''})"}
    return result


@app.get("/api/scorecard")
def get_scorecard() -> dict:
    return scorecard()


@app.post("/api/brief")
def brief(request: Request) -> dict:
    top = scorecard()["investments"][0]
    facts = (f"{top['work']} saves {top['hours_saved_per_week']} developer hours a week, costs {top['engineer_weeks']} engineer weeks "
             f"and pays back in {top['payback_weeks']} weeks. It ranks first on payback.")
    reply, label = llm.chat(BRIEF_SYSTEM, facts, 60, visitor(request))
    if reply and llm.numbers_grounded(reply, facts):
        return {"text": reply, "label": f"written by {label}; numbers checked against the table"}
    return {"text": facts, "label": f"template ({label}{', reply rejected: unsupported number' if reply else ''})"}


@app.get("/api/eval")
def get_eval() -> dict:
    return evaluate.run()


@app.post("/mcp")
async def mcp_endpoint(request: Request) -> Response:
    raw = await request.body()
    if len(raw) > MAX_BODY:
        raise HTTPException(413, "request too large")
    try:
        message = json.loads(raw)
    except ValueError:
        return JSONResponse({"jsonrpc": "2.0", "id": None, "error": {"code": -32700, "message": "parse error"}})
    reply = await run_in_threadpool(mcp.handle, message, base_url(request))
    return Response(status_code=202) if reply is None else JSONResponse(reply)
