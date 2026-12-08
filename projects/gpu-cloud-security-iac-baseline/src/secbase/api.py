from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path

from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel, Field

from . import actions, evaluate, llm, pipeline, policytests, service
from .site import count_by_type

STATIC = Path(__file__).parent / "static"
app = FastAPI(title="gpu-cloud-security-iac-baseline", docs_url=None, redoc_url=None)
LEDGER = actions.Ledger()
SESSION = Query(default="anon", max_length=64)


class DecideIn(BaseModel):
    sid: str = Field(default="anon", max_length=64)
    option: str = Field(max_length=60)
    decision: str = Field(pattern="^(approve|reject)$")
    approver: str = Field(default="", max_length=60)


class NarrateIn(BaseModel):
    kind: str = Field(pattern="^(finding|pr|pipeline)$")
    id: str = Field(max_length=120)
    option: str = Field(default="", max_length=60)
    sid: str = Field(default="anon", max_length=64)


@app.exception_handler(actions.ApprovalError)
async def _approval(_: Request, exc: actions.ApprovalError):
    return JSONResponse({"error": str(exc)}, status_code=422)


def _detail(sid: str, fid: str) -> dict:
    d = service.finding_detail(LEDGER.applied(sid), fid)
    if d is None:
        raise HTTPException(404, "unknown finding")
    return d


@app.get("/health")
def health():
    return {"status": "ok", "llm_gateway": bool(os.environ.get("LLM_GATEWAY_URL"))}


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


@app.get("/api/site")
def site(session: str = SESSION):
    desired, actual = service.state_for(LEDGER.applied(session))
    return {"site": "campus-a", "module_version": "1.2.0", "desired": len(desired), "actual": len(actual), "by_type": count_by_type(actual)}


@app.get("/api/analyze")
def analyze(session: str = SESSION):
    a = service.analyze(LEDGER.applied(session))
    return {**a, "decisions": {f["id"]: LEDGER.status(session, f["id"]) for f in a["findings"] if LEDGER.status(session, f["id"])}}


@app.get("/api/finding/{fid:path}")
def finding(fid: str, session: str = SESSION):
    d = _detail(session, fid)
    return {**d, "status": LEDGER.status(session, fid)}


@app.post("/api/decide/{fid:path}")
def decide(fid: str, body: DecideIn):
    d = _detail(body.sid, fid)
    opt = next((o for o in d["options"] if o["id"] == body.option), None)
    if opt is None:
        raise HTTPException(404, "no such option")
    entry = LEDGER.decide(body.sid, fid, opt, body.decision, body.approver)
    after = service.analyze(LEDGER.applied(body.sid))
    return {"audit_entry": entry, "audit": LEDGER.audit(body.sid), "findings_left": len(after["findings"]), "cleared": fid not in {f["id"] for f in after["findings"]}}


@app.get("/api/audit")
def audit(session: str = SESSION):
    return {"audit": LEDGER.audit(session)}


@app.get("/api/pipelines")
def pipelines():
    return [{"id": k, "title": v["title"], "module_version": v["version"], "guided": v["guided"]} for k, v in pipeline.SCENARIOS.items()]


@app.get("/api/pipeline/{name}")
def run_pipeline(name: str):
    if name not in pipeline.SCENARIOS:
        raise HTTPException(404, "unknown scenario")
    return _pipeline(name)


@lru_cache(maxsize=8)
def _pipeline(name: str) -> dict:
    return pipeline.run(name)


@lru_cache(maxsize=1)
def _policy() -> dict:
    return policytests.run()


@app.get("/api/policy-tests")
def policy_tests():
    return _policy()


@lru_cache(maxsize=1)
def _eval() -> dict:
    return evaluate.run()


@app.get("/api/eval")
def eval_report():
    return _eval()


@app.post("/api/narrate")
def narrate(body: NarrateIn, request: Request):
    if body.kind == "pipeline":
        if body.id not in pipeline.SCENARIOS:
            raise HTTPException(404, "unknown scenario")
        facts, template = llm.pipeline_facts(_pipeline(body.id))
    else:
        d = _detail(body.sid, body.id)
        if body.kind == "finding":
            facts, template = llm.finding_facts(d["finding"], d["finding"]["origin"])
        else:
            opt = next((o for o in d["options"] if o["id"] == (body.option or d["recommended"])), None)
            if opt is None:
                raise HTTPException(404, "no such option")
            facts, template = llm.pr_facts(d["finding"], opt, opt["id"] == d["recommended"])
    visitor = (request.headers.get("x-forwarded-for") or (request.client.host if request.client else "")).split(",")[0].strip()
    note = llm.narrate(facts, template, visitor)
    return {"text": note.text, "tier": note.tier, "label": note.label, "grounded": note.grounded}
