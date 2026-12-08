from __future__ import annotations

import os
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel, Field

from . import actions as ac
from . import analysis as an
from . import evaluate as ev
from . import fleet as fl
from . import llm
from . import roadmap as rm
from . import triage as tg

STATIC = Path(__file__).parent / "static"
MAX_BODY = 20_000

app = FastAPI(title="infra-strategy-advisor", docs_url=None, redoc_url=None)


class Weights(BaseModel):
    cost: float = Field(default=1, ge=0, le=10)
    reliability: float = Field(default=1, ge=0, le=10)
    security: float = Field(default=1, ge=0, le=10)


class Decide(BaseModel):
    decision: str = Field(pattern="^(approve|reject)$")
    by: str = Field(default="platform-oncall", max_length=40)


@app.exception_handler(ac.ActionError)
async def _action_error(_: Request, exc: ac.ActionError):
    return JSONResponse({"error": str(exc)}, status_code=409)


@app.middleware("http")
async def _limit_body(request: Request, call_next):
    if int(request.headers.get("content-length") or 0) > MAX_BODY:
        return JSONResponse({"error": "request too large"}, status_code=413)
    return await call_next(request)


def _visitor(request: Request) -> str:
    return (request.headers.get("x-forwarded-for") or (request.client.host if request.client else "")).split(",")[0].strip()


def _case(cid: str) -> dict:
    if cid not in tg.CASES:
        raise HTTPException(404, "unknown case")
    return tg.CASES[cid]


@app.get("/health")
def health():
    return {"status": "ok", "llm_gateway": bool(os.environ.get("LLM_GATEWAY_URL"))}


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


@app.get("/api/fleet")
def fleet():
    return {"clusters": an.upgrades()["clusters"], "budgets": an.budgets(), "cost": an.cost(), "upgrades": an.upgrades(),
            "identity": an.identity(), "latest": an.upgrades()["latest"], "presets": rm.PRESETS, "tenants": fl.TENANTS}


@app.post("/api/roadmap")
def roadmap(w: Weights):
    return rm.document((w.cost, w.reliability, w.security))


@app.post("/api/roadmap/draft")
def draft(w: Weights, request: Request):
    weights = (w.cost, w.reliability, w.security)
    ranked = rm.rank(weights)
    fs = rm.facts(ranked)
    out = llm.rationale(fs, rm.template(ranked, fs), _visitor(request))
    return {**rm.document(weights, out.text), "tier": out.tier, "label": out.label, "grounded": out.grounded, "reject_reason": out.reason}


@app.get("/api/cases")
def cases():
    return {"cases": [{"id": c["id"], "cluster": c["cluster"], "alert": c["alert"], "guided": c["guided"]} for c in tg.CASES.values()]}


@app.get("/api/case/{cid}")
def case(cid: str):
    c = _case(cid)
    return {"case": {k: v for k, v in c.items() if k != "label"}, "investigation": tg.investigate(c)}


@app.get("/api/case/{cid}/ref")
def case_ref(cid: str, ref: str):
    row = tg.resolve(_case(cid), ref[:80])
    if row is None:
        raise HTTPException(404, "that evidence reference does not resolve")
    return row


@app.get("/api/case/{cid}/opinion")
def opinion(cid: str, request: Request):
    c = _case(cid)
    res = tg.investigate(c)
    return {**llm.opinion(c, res["cause"], _visitor(request)), "code_cause_title": res["cause_title"]}


@app.get("/api/case/{cid}/brief")
def case_brief(cid: str, request: Request):
    c = _case(cid)
    res = tg.investigate(c)
    out = llm.narrate(tg.facts(c, res), tg.template(c, res), _visitor(request))
    return {"text": out.text, "tier": out.tier, "label": out.label, "grounded": out.grounded}


@app.post("/api/actions/{cid}/propose")
def propose(cid: str):
    return ac.propose(cid)


@app.post("/api/actions/{pid}/decide")
def decide(pid: str, body: Decide):
    return ac.decide(pid, body.decision, body.by)


@app.get("/api/audit")
def audit():
    return {"proposals": list(ac.PROPOSALS.values())[-20:], "log": ac.AUDIT[-40:], "approvers": list(ac.APPROVERS)}


@app.get("/api/eval")
def run_eval():
    return ev.run()
