from __future__ import annotations

from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from . import llm
from .agent import BUDGET_MS, STAGES, extract_pasted, run_call
from .data import BY_ID, CALL_TYPES, PASTE_SAMPLE, PAYERS, SCENARIOS
from .evaluate import run as run_eval

app = FastAPI(title="payer-call-agent-desk", version="0.1.0")
STATIC = Path(__file__).parent / "static"


def _visitor(req: Request) -> str:
    fwd = req.headers.get("x-forwarded-for", "")
    return fwd.split(",")[0].strip() or (req.client.host if req.client else "")


class CallReq(BaseModel):
    scenario: str
    use_llm: bool = False


class PasteReq(BaseModel):
    text: str = Field(min_length=10, max_length=3000)
    call_type: str = "claim_status"
    use_llm: bool = False


@app.get("/health")
def health() -> dict[str, Any]:
    return {"ok": True, "llm_gateway": llm.enabled()}


@app.get("/api/scenarios")
def scenarios() -> dict[str, Any]:
    return {
        "scenarios": [{"id": s["id"], "title": s["title"], "payer": s["payer"], "payer_name": PAYERS[s["payer"]]["name"], "call_type": s["call_type"],
                       "call_label": CALL_TYPES[s["call_type"]]["label"], "hard": s["hard"]} for s in SCENARIOS],
        "payers": {k: {"name": v["name"], "style": v["style"]} for k, v in PAYERS.items()},
        "call_types": {k: v["label"] for k, v in CALL_TYPES.items()},
        "paste_sample": PASTE_SAMPLE,
        "latency": {"budget_ms": BUDGET_MS, "stages": STAGES},
    }


@app.post("/api/call")
def call(req: CallReq, request: Request) -> dict[str, Any]:
    if req.scenario not in BY_ID:
        raise HTTPException(404, "unknown scenario")
    try:
        return run_call(req.scenario, req.use_llm, _visitor(request))
    except llm.LimitReached as e:
        raise HTTPException(429, "The free model has reached its allowance for now. Untick the model box and the rules path still works.") from e


@app.post("/api/paste")
def paste(req: PasteReq, request: Request) -> dict[str, Any]:
    if req.call_type not in CALL_TYPES:
        raise HTTPException(422, "unknown call_type")
    try:
        return extract_pasted(req.text, req.call_type, req.use_llm, _visitor(request))
    except llm.LimitReached as e:
        raise HTTPException(429, "The free model has reached its allowance for now. Untick the model box and the rules path still works.") from e


@app.get("/api/eval")
def evaluation() -> dict[str, Any]:
    return run_eval()


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")
