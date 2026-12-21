from __future__ import annotations

import time
from collections import OrderedDict
from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, PlainTextResponse, Response
from pydantic import BaseModel, Field

from . import assess, cicd, codereview, data, design, explain, guard, llm, threatmodel, triage
from .evaluate import run as run_eval

app = FastAPI(title="maritime-fleet-appsec-desk", version="0.1.0")
STATIC = Path(__file__).parent / "static"
MAX_SESSIONS = 300
_sessions: OrderedDict[str, dict[str, Any]] = OrderedDict()
_eval_cache: dict[str, Any] = {}


def _session(sid: str) -> dict[str, Any]:
    s = _sessions.get(sid)
    if s is None:
        s = _sessions[sid] = {"stopped": False, "since": time.strftime("%H:%M:%S", time.gmtime())}
        while len(_sessions) > MAX_SESSIONS:
            _sessions.popitem(last=False)
    _sessions.move_to_end(sid)
    return s


def _visitor(req: Request) -> str:
    fwd = req.headers.get("x-forwarded-for", "")
    return fwd.split(",")[0].strip() or (req.client.host if req.client else "")


class SessionReq(BaseModel):
    session: str = Field(default="anon", max_length=64)


class NoteReq(SessionReq):
    model: bool = True


class DesignReq(BaseModel):
    sample: str | None = Field(default=None, max_length=40)
    facts: dict[str, Any] | None = None
    label: str = Field(default="", max_length=120)


class DesignNoteReq(DesignReq):
    model: bool = True


class ScopeReq(SessionReq):
    method: str = Field(default="GET", max_length=10)
    path: str = Field(default="/", max_length=300)
    host: str | None = Field(default=None, max_length=200)


class TuneReq(BaseModel):
    tuning: dict[str, bool] = Field(default_factory=dict)


class WorkflowReq(BaseModel):
    sample: str | None = Field(default=None, max_length=40)
    workflow: str = Field(default="", max_length=30_000)


class DecideReq(BaseModel):
    finding: str = Field(max_length=20)
    action: str = Field(default="", max_length=20)
    note: str = Field(default="", max_length=2000)
    approver: str = Field(default="", max_length=120)
    evidence: str = Field(default="", max_length=2000)
    days: int = Field(default=0, ge=0, le=365)


class RollupReq(BaseModel):
    decisions: dict[str, dict[str, Any]] = Field(default_factory=dict)


class TriageNoteReq(RollupReq):
    model: bool = True


def _design_facts(req: DesignReq) -> tuple[dict[str, Any], str]:
    if req.sample:
        smp = data.DESIGN_SAMPLES.get(req.sample)
        if smp is None:
            raise HTTPException(404, "unknown design sample")
        return smp["facts"], smp["title"]
    if req.facts is not None:
        return req.facts, req.label or "design facts"
    raise HTTPException(400, "give facts or pick a sample")


@app.get("/health")
def health() -> dict[str, Any]:
    return {"status": "ok", "ok": True, "llm_gateway": llm.enabled()}


@app.get("/api/architecture")
def architecture() -> dict[str, Any]:
    arch = threatmodel.architecture()
    arch["counts"].pop("services_by_id", None)
    arch["portfolio"] = threatmodel.portfolio()
    return arch


@app.get("/api/register/{sid}")
def register_ep(sid: str) -> dict[str, Any]:
    reg = threatmodel.register(sid)
    if reg is None:
        raise HTTPException(404, "unknown service")
    return reg


@app.get("/api/register/{sid}/csv")
def register_csv_ep(sid: str) -> Response:
    text = threatmodel.register_csv(sid)
    if text is None:
        raise HTTPException(404, "unknown service")
    return Response(text, media_type="text/csv", headers={"Content-Disposition": f'attachment; filename="{sid}-register.csv"'})


@app.get("/api/pattern/{sid}")
def pattern_ep(sid: str) -> PlainTextResponse:
    text = threatmodel.pattern_doc(sid)
    if text is None:
        raise HTTPException(404, "unknown service")
    return PlainTextResponse(text, media_type="text/markdown")


@app.post("/api/register/{sid}/note")
def register_note_ep(sid: str, req: NoteReq, request: Request) -> dict[str, Any]:
    reg = threatmodel.register(sid)
    if reg is None:
        raise HTTPException(404, "unknown service")
    return explain.register_note(reg["app"], reg["rows"], reg["summary"], req.model, _visitor(request))


@app.get("/api/design/samples")
def design_samples() -> dict[str, Any]:
    return {"samples": data.DESIGN_SAMPLES}


@app.post("/api/design")
def design_ep(req: DesignReq) -> dict[str, Any]:
    facts, label = _design_facts(req)
    return {**design.review(facts), "label": label}


@app.post("/api/design/note")
def design_note_ep(req: DesignNoteReq, request: Request) -> dict[str, Any]:
    facts, label = _design_facts(req)
    review = design.review(facts)
    return {**explain.design_note(label, review, req.model, _visitor(request)), "verdict": review["verdict"]}


@app.post("/api/code/review")
def code_review_ep() -> dict[str, Any]:
    return codereview.review()


@app.post("/api/assess")
def assess_ep(req: SessionReq) -> dict[str, Any]:
    return assess.run(stopped=_session(req.session)["stopped"])


@app.post("/api/assess/kill")
def assess_kill(req: SessionReq) -> dict[str, Any]:
    s = _session(req.session)
    s["stopped"] = True
    return {"stopped": True, "since": s["since"]}


@app.post("/api/assess/reset")
def assess_reset(req: SessionReq) -> dict[str, Any]:
    _session(req.session)["stopped"] = False
    return {"stopped": False}


@app.post("/api/assess/scope")
def assess_scope(req: ScopeReq) -> dict[str, Any]:
    from .target import Target
    return guard.scope_probe(req.method, req.path, req.host, Target())


@app.get("/api/cicd/knobs")
def cicd_knobs() -> dict[str, Any]:
    return {"knobs": cicd.KNOBS, "tools": cicd.TOOLS, "samples": cicd.workflow_samples()}


@app.post("/api/cicd/scan")
def cicd_scan(req: TuneReq) -> dict[str, Any]:
    allowed = {k["id"] for k in cicd.KNOBS}
    if any(k not in allowed for k in req.tuning):
        raise HTTPException(400, "unknown tuning knob")
    return cicd.scan(req.tuning)


@app.get("/api/workflow/samples")
def workflow_samples() -> dict[str, Any]:
    return {"samples": cicd.workflow_samples()}


@app.post("/api/workflow/review")
def workflow_review(req: WorkflowReq) -> dict[str, Any]:
    text = req.workflow
    if req.sample:
        smp = cicd.WORKFLOW_SAMPLES.get(req.sample)
        if smp is None:
            raise HTTPException(404, "unknown workflow sample")
        text = smp["workflow"]
    if not text.strip():
        raise HTTPException(400, "give a workflow or pick a sample")
    return cicd.review_workflow(text)


@app.get("/api/triage")
def triage_ep() -> dict[str, Any]:
    reg = triage.build_register()
    return {**reg, "summary": triage.rollup({})}


@app.get("/api/triage/csv")
def triage_csv_ep() -> Response:
    return Response(triage.register_csv(), media_type="text/csv",
                    headers={"Content-Disposition": 'attachment; filename="triage-register.csv"'})


@app.post("/api/triage/decide")
def triage_decide(req: DecideReq) -> dict[str, Any]:
    finding = triage.finding_by_id(req.finding)
    if finding is None:
        raise HTTPException(404, "unknown finding")
    return triage.decide(finding, req.action, req.note, req.approver, req.evidence, req.days)


@app.post("/api/triage/rollup")
def triage_rollup(req: RollupReq) -> dict[str, Any]:
    return triage.rollup(req.decisions)


@app.post("/api/triage/note")
def triage_note(req: TriageNoteReq, request: Request) -> dict[str, Any]:
    summary = triage.rollup(req.decisions)
    top = triage.build_register()["findings"][:4]
    return explain.triage_note(summary, top, req.model, _visitor(request))


@app.get("/api/eval")
def eval_ep() -> dict[str, Any]:
    if "r" not in _eval_cache:
        _eval_cache["r"] = run_eval()
    return _eval_cache["r"]


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")
