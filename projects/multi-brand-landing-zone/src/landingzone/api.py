from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from . import audit, burn, evaluate, gates, intent, llm, note, render
from .samples import SAMPLES

STATIC = Path(__file__).parent / "static"
app = FastAPI(title="multi-brand-landing-zone", docs_url=None, redoc_url=None)
store = audit.Store()

SESSION = Field(min_length=8, max_length=64, pattern=r"^[A-Za-z0-9_-]+$")


class PlanIn(BaseModel):
    session: str = SESSION
    request: str = Field(min_length=10, max_length=600)


class ChangeIn(BaseModel):
    session: str = SESSION
    approver: str = Field(default="reviewer", min_length=1, max_length=40)


class AlertIn(BaseModel):
    scenario: str
    slo: float = Field(default=99.9, ge=99.0, le=99.99)


def _visitor(request: Request) -> str:
    return request.headers.get("x-forwarded-for", "").split(",")[0].strip() or "anon"


@app.get("/health")
def health() -> dict:
    return {"ok": True}


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")


@app.get("/api/samples")
def samples() -> dict:
    return {"samples": [{"id": k, "title": t, "request": r} for k, (t, r) in SAMPLES.items()],
            "scenarios": [{"id": k, "brand": v[0], "title": v[1]} for k, v in burn.SCENARIOS.items()]}


@app.post("/api/plan")
def plan(body: PlanIn, request: Request) -> dict:
    reply, tier, label = llm.chat(intent.SYSTEM, body.request, intent.MAX_TOKENS, _visitor(request))
    proposed = intent.model_json(reply)
    if reply and not proposed:
        label = f"{label}: reply was not usable JSON, parser used"
    wanted, source, rejected = intent.merge(body.request, proposed)
    results = gates.evaluate(wanted, intent.risks(body.request))
    session = store.get(body.session)
    return {"intent": intent.as_dict(wanted), "source": source, "rejected": rejected,
            "model": {"tier": tier, "label": label}, "gates": results,
            "estimate": gates.estimate(wanted), "files": render.render(wanted),
            "change": session.propose(wanted.brand, results), "audit": session.log}


def _act(session_id: str, action) -> dict:
    session = store.get(session_id)
    try:
        change = action(session)
    except audit.ChangeError as exc:
        raise HTTPException(409, str(exc)) from exc
    return {"change": change, "audit": session.log}


@app.post("/api/changes/{change_id}/approve")
def approve(change_id: str, body: ChangeIn) -> dict:
    return _act(body.session, lambda s: s.approve(change_id, body.approver))


@app.post("/api/changes/{change_id}/sync")
def sync(change_id: str, body: ChangeIn) -> dict:
    return _act(body.session, lambda s: s.sync(change_id))


@app.post("/api/alerts")
def alerts(body: AlertIn, request: Request) -> dict:
    if body.scenario not in burn.SCENARIOS:
        raise HTTPException(404, "unknown scenario")
    result = burn.run(body.scenario, body.slo)
    return {**result, "note": note.write(result, _visitor(request))}


@app.get("/api/eval")
def eval_report() -> dict:
    return evaluate.run()
