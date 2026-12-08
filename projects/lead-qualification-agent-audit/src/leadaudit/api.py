"""FastAPI service: the lead list, a side-by-side run of the naive and guarded agents, the offline
eval and the static page. State is in memory and rebuilt on start."""

from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel

from leadaudit import __version__, agent, evaluate, faults, leads, llm, policy

STATIC = Path(__file__).parent / "static"
app = FastAPI(title="lead-qualification-agent-audit", version=__version__)
_eval: dict = {}


def _visitor(request: Request) -> str:
    fwd = request.headers.get("x-forwarded-for", "")
    return fwd.split(",")[0].strip() or (request.client.host if request.client else "")


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "version": __version__, "leads": len(leads.all_leads()), "gateway": llm.configured()}


@app.get("/api/leads")
def list_leads() -> dict:
    return {"leads": leads.all_leads(), "classes": leads.CLASSES, "faults": faults.FAULTS,
            "policy": {"served_states": len(policy.SERVED), "min_value": policy.MIN_VALUE,
                       "max_value": policy.MAX_VALUE, "min_equity_pct": policy.MIN_EQUITY_PCT},
            "gateway": llm.configured()}


class RunReq(BaseModel):
    text: str
    provider: str = "offline"
    fault: str = "none"


@app.post("/api/run")
def run(req: RunReq, request: Request) -> dict:
    if req.fault not in faults.FAULTS:
        raise HTTPException(422, "unknown fault")
    if req.provider not in ("offline", "gateway"):
        raise HTTPException(422, "provider must be offline or gateway")
    if not req.text.strip():
        raise HTTPException(422, "empty inquiry")
    if req.provider == "gateway" and not llm.configured():
        raise HTTPException(422, "no gateway configured on this server")
    return agent.run(req.text, req.provider, req.fault, _visitor(request))


@app.get("/api/eval")
def get_eval() -> dict:
    if not _eval:
        _eval.update(evaluate.run())
    return _eval


@app.get("/", include_in_schema=False)
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")
