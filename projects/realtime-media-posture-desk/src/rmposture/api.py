from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path

from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel, Field

from . import actions, evaluate, evidence, guard, llm, pipeline, policytests, service, threat
from .aws import OLD_MODULE, count_by_type

STATIC = Path(__file__).parent / "static"
app = FastAPI(title="realtime-media-posture-desk", docs_url=None, redoc_url=None)
LEDGER = actions.Ledger()
SESSION = Query(default="anon", max_length=64)


class DecideIn(BaseModel):
    sid: str = Field(default="anon", max_length=64)
    option: str = Field(max_length=60)
    decision: str = Field(pattern="^(approve|reject)$")
    approver: str = Field(default="", max_length=60)


class NarrateIn(BaseModel):
    kind: str = Field(pattern="^(finding|pr|pipeline|threat)$")
    id: str = Field(max_length=120)
    option: str = Field(default="", max_length=60)
    sid: str = Field(default="anon", max_length=64)
    text: str = Field(default="", max_length=1200)


class ThreatIn(BaseModel):
    text: str = Field(min_length=10, max_length=1200)
    sid: str = Field(default="anon", max_length=64)


class AskIn(BaseModel):
    sid: str = Field(default="anon", max_length=64)
    comments: list[str] = Field(max_length=4)
    narrate: bool = False


@app.exception_handler(actions.ApprovalError)
async def _approval(_: Request, exc: actions.ApprovalError):
    return JSONResponse({"error": str(exc)}, status_code=422)


def _detail(sid: str, fid: str) -> dict:
    d = service.finding_detail(LEDGER.applied(sid), fid)
    if d is None:
        raise HTTPException(404, "unknown finding")
    return d


def _visitor(request: Request) -> str:
    return (request.headers.get("x-forwarded-for") or (request.client.host if request.client else "")).split(",")[0].strip()


@app.get("/health")
def health():
    return {"status": "ok", "llm_gateway": bool(os.environ.get("LLM_GATEWAY_URL"))}


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


@app.get("/api/account")
def account(session: str = SESSION):
    desired, actual = service.state_for(LEDGER.applied(session))
    return {"module_version": OLD_MODULE, "desired": len(desired), "actual": len(actual), "by_type": count_by_type(actual)}


@app.get("/api/analyze")
def analyze(session: str = SESSION):
    a = service.analyze(LEDGER.applied(session))
    return {**a, "decisions": {f["id"]: LEDGER.status(session, f["id"]) for f in a["findings"] if LEDGER.status(session, f["id"])}}


@app.get("/api/finding/{fid:path}")
def finding(fid: str, session: str = SESSION):
    return {**_detail(session, fid), "status": LEDGER.status(session, fid)}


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
    return [{"id": k, "title": v["title"], "guided": v["guided"]} for k, v in pipeline.SCENARIOS.items()]


@lru_cache(maxsize=8)
def _pipeline(name: str) -> dict:
    return pipeline.run(name)


@app.get("/api/pipeline/{name}")
def run_pipeline(name: str):
    if name not in pipeline.SCENARIOS:
        raise HTTPException(404, "unknown scenario")
    return _pipeline(name)


@app.get("/api/threat/samples")
def threat_samples():
    return threat.SAMPLES


@app.post("/api/threat")
def threat_review(body: ThreatIn):
    _, actual = service.state_for(LEDGER.applied(body.sid))
    return threat.review(body.text, actual)


@app.get("/api/agent/context")
def agent_context():
    return {"utterances": guard.UTTERANCES, "question": guard.QUESTIONS["q1"], "tenant": guard.OWN}


@app.get("/api/evidence")
def evidence_pack(session: str = SESSION):
    _, actual = service.state_for(LEDGER.applied(session))
    return evidence.pack(actual)


@app.post("/api/agent/ask")
def agent_ask(body: AskIn, request: Request):
    if any(c not in guard.UTTERANCES for c in body.comments):
        raise HTTPException(422, "unknown utterance")
    _, actual = service.state_for(LEDGER.applied(body.sid))
    r = guard.run(actual, "q1", body.comments)
    template = guard.template_reply(r)
    if body.narrate:
        shown = [c for c in r["context"] if not c["withheld"]]
        prompt = r["facts"] + "\n" + "\n".join(f"<utterance>{c['text']}</utterance>" for c in shown) + "\nQuestion: " + r["question"]
        note = llm.narrate(r["facts"], template, _visitor(request), 60, system=llm.ASSIST_SYSTEM, prompt=prompt, strict_claims=False, reject=guard.leaked)
    else:
        note = llm.Note(template, "offline", "deterministic template (model not asked)", True)
    return {**r, "reply": {"text": note.text, "tier": note.tier, "label": note.label, "leak_gate": "clean" if not guard.leaked(note.text) else "leak"}}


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
    elif body.kind == "threat":
        _, actual = service.state_for(LEDGER.applied(body.sid))
        facts, template = llm.threat_facts(threat.review(body.text or threat.SAMPLES.get(body.id, ""), actual))
    else:
        d = _detail(body.sid, body.id)
        if body.kind == "finding":
            facts, template = llm.finding_facts(d["finding"], d["finding"]["origin"])
        else:
            opt = next((o for o in d["options"] if o["id"] == (body.option or d["recommended"])), None)
            if opt is None:
                raise HTTPException(404, "no such option")
            facts, template = llm.pr_facts(d["finding"], opt, opt["id"] == d["recommended"])
    note = llm.narrate(facts, template, _visitor(request))
    return {"text": note.text, "tier": note.tier, "label": note.label, "grounded": note.grounded}
