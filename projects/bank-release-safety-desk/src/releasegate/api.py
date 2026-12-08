from __future__ import annotations

import os
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel, Field

from . import evaluate as ev
from . import llm, rollout, rules
from .data import SAMPLES
from .intake import IntakeError
from .session import MAX_CALLS, Session, SessionError, Store, window_text

STATIC = Path(__file__).parent / "static"
MAX_BODY = 20_000

app = FastAPI(title="bank-release-safety-desk", docs_url=None, redoc_url=None)
store = Store()


class DraftIn(BaseModel):
    session: str
    sample: str | None = None
    text: str | None = Field(default=None, max_length=4000)


class FixIn(BaseModel):
    session: str
    rule_id: str | None = None


class BudgetIn(BaseModel):
    session: str
    used_min: float = Field(ge=0, le=60)


class ApproveIn(BaseModel):
    session: str
    approver: str = Field(default="", max_length=80)


class ExplainIn(BaseModel):
    session: str
    rule_id: str


@app.exception_handler(SessionError)
async def _session_error(_: Request, exc: SessionError):
    return JSONResponse({"error": exc.message}, status_code=exc.status)


@app.middleware("http")
async def _limit_body(request: Request, call_next):
    if int(request.headers.get("content-length") or 0) > MAX_BODY:
        return JSONResponse({"error": "request too large"}, status_code=413)
    return await call_next(request)


def _visitor(request: Request) -> str:
    return request.headers.get("x-forwarded-for", request.client.host if request.client else "").split(",")[0].strip()


def _spend(s: Session) -> None:
    if s.calls >= MAX_CALLS:
        raise HTTPException(429, "model note limit reached for this session")
    s.calls += 1


@app.get("/health")
def health():
    return {"status": "ok", "llm_gateway": bool(os.environ.get("LLM_GATEWAY_URL"))}


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


@app.get("/api/samples")
def samples():
    return {"samples": [{"id": k, **v} for k, v in SAMPLES.items()], "slo_pct": rules.SLO_PCT, "budget_min": rules.BUDGET_MIN}


@app.post("/api/draft")
def draft(body: DraftIn):
    if body.text:
        text, source = body.text, "your request"
    elif body.sample in SAMPLES:
        text, source = SAMPLES[body.sample]["text"], f"sample: {body.sample}"
    else:
        raise HTTPException(404, "unknown sample")
    try:
        s = Session(text, source)
    except IntakeError as exc:
        raise HTTPException(422, str(exc)) from exc
    store.put(body.session, s)
    return s.snapshot()


@app.get("/api/state")
def state(session: str):
    return store.get(session).snapshot()


@app.post("/api/fix")
def fix(body: FixIn):
    s = store.get(body.session)
    s.fix(body.rule_id)
    return s.snapshot()


@app.post("/api/budget")
def budget(body: BudgetIn):
    s = store.get(body.session)
    s.set_budget(body.used_min)
    return s.snapshot()


@app.post("/api/explain")
def explain(body: ExplainIn, request: Request):
    s = store.get(body.session)
    found = next((f for f in s.findings() if f["rule_id"] == body.rule_id), None)
    if found is None:
        raise HTTPException(404, "that finding is not open")
    _spend(s)
    rule = rules.RULES[found["rule_id"]]
    out = llm.explain(rule.title, s.spec["service"], found["facts"], rule.fix_text, rule.meaning, _visitor(request))
    return {"rule_id": found["rule_id"], **out.__dict__}


@app.post("/api/notice")
def notice(body: FixIn, request: Request):
    s = store.get(body.session)
    _spend(s)
    pl = s.plan()
    out = llm.notice(s.spec["service"], window_text(s.spec), len(pl["rings"]), pl["rollback_min"], _visitor(request))
    return out.__dict__


@app.post("/api/simulate")
def simulate(body: FixIn):
    s = store.get(body.session)
    pl = s.plan()
    return {"plan": pl, "result": rollout.simulate(s.spec, pl, s.ctx)}


@app.post("/api/approve")
def approve(body: ApproveIn):
    s = store.get(body.session)
    s.approve(body.approver)
    return s.snapshot()


@app.post("/api/release")
def release(body: FixIn):
    s = store.get(body.session)
    sim = s.do_release()
    return {"result": sim, **s.snapshot()}


@app.get("/api/record")
def record(session: str):
    return store.get(session).record()


@app.get("/api/eval")
def run_eval():
    return ev.run()
