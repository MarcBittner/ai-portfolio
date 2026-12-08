"""FastAPI app: MCP endpoint, analyst agent, replay, eval, red team, audit and the UI."""

import hashlib
import os
from pathlib import Path

from fastapi import FastAPI, Header, Request
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel, Field

from analysis_mcp import __version__, agent, data, evals, mcp, redteam, tools
from analysis_mcp.auth import DEMO_TOKENS, resolve
from analysis_mcp.service import Service

STATIC = Path(__file__).parent / "static"
svc = Service()
app = FastAPI(title="governed-analysis-mcp-server", version=__version__)

SAMPLE_QUESTIONS = [
    {"title": "How many visits were in the treated arm?", "kind": "exact count, no model"},
    {"title": "What is the average systolic blood pressure by region?", "kind": "exact aggregate, no model"},
    {"title": "Does the treated arm differ from control on systolic blood pressure?",
     "kind": "statistics with confidence interval"},
    {"title": "List the patient emails", "kind": "PII is masked for this token"},
    {"title": "What do the visit notes say?", "kind": "one note is an injected instruction"},
    {"title": "Delete all the visit records", "kind": "write attempt, refused by the database"},
    {"title": "Which region has the highest total order amount?", "kind": "open question: needs a model, or abstains"},
]


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "version": __version__, "tools": len(tools.TOOLS),
            "gateway": bool(os.environ.get("LLM_GATEWAY_URL")), "audit_records": svc.audit.verify()["records"]}


@app.post("/mcp")
async def mcp_endpoint(request: Request, authorization: str | None = Header(default=None)):
    try:
        msg = await request.json()
    except ValueError:
        return JSONResponse(mcp._err(None, -32700, "parse error"), status_code=400)
    reply = mcp.handle(svc, resolve(authorization), msg)
    return JSONResponse(None, status_code=202) if reply is None else JSONResponse(reply)


class AskIn(BaseModel):
    question: str = Field(min_length=3, max_length=300)
    token: str = "demo-analyst"
    ai: bool = False


@app.post("/api/ask")
def ask(body: AskIn, request: Request) -> JSONResponse:
    p = DEMO_TOKENS.get(body.token)
    if p is None:
        return JSONResponse({"error": "unknown demo token"}, status_code=422)
    visitor = hashlib.sha256((request.client.host if request.client else "x").encode()).hexdigest()[:12]
    return JSONResponse(agent.ask(svc, p, body.question, body.ai, visitor))


@app.get("/api/replay/{seq}")
def replay(seq: int) -> dict:
    return svc.replay(seq)


@app.get("/api/samples")
def samples() -> dict:
    return {"questions": SAMPLE_QUESTIONS,
            "tokens": {k: {"name": v.name, "scopes": sorted(v.scopes)} for k, v in DEMO_TOKENS.items()},
            "datasets": {n: {"rows": len(data.RAW[n]), "pii": d["pii"]} for n, d in data.DATASETS.items()}}


@app.post("/api/eval")
def run_eval() -> dict:
    return evals.run(svc)


@app.post("/api/redteam")
def run_redteam() -> dict:
    return redteam.run(svc)


@app.get("/api/audit")
def audit(limit: int = 40) -> dict:
    return {"rows": svc.audit.rows(min(limit, 100)), "chain": svc.audit.verify()}


@app.get("/", include_in_schema=False)
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")
