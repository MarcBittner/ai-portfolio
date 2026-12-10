from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from . import evaluate, llm, platform, record, runs, spec
from .samples import SAMPLES

STATIC = Path(__file__).parent / "static"
app = FastAPI(title="tenant-onboarding-isolation-proof", docs_url=None, redoc_url=None)
store = runs.Store()

SESSION = Field(min_length=8, max_length=64, pattern=r"^[A-Za-z0-9_-]+$")


class RunIn(BaseModel):
    session: str = SESSION
    request: str = Field(min_length=10, max_length=600)
    fault: str = Field(default="", max_length=30)


class SessionIn(BaseModel):
    session: str = SESSION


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
            "faults": [{"id": k, "title": v[0]} for k, v in platform.FAULTS.items()]}


@app.post("/api/run")
def run(body: RunIn, request: Request) -> dict:
    if body.fault and body.fault not in platform.FAULTS:
        raise HTTPException(404, "unknown fault")
    reply, tier, label = llm.chat(spec.SYSTEM, body.request, spec.MAX_TOKENS, _visitor(request))
    proposed = spec.model_json(reply)
    if reply and not proposed:
        label = f"{label}: reply was not usable JSON, parser used"
    wanted, source, rejected = spec.merge(body.request, proposed)
    result = runs.run(wanted, spec.risks(body.request), body.fault)
    store.put(body.session, result)
    public = {k: v for k, v in result.items() if not k.startswith("_")}
    return {**public, "spec": spec.as_dict(wanted), "source": source, "rejected": rejected,
            "model": {"tier": tier, "label": label}}


def _act(action, session: str) -> dict:
    try:
        return action(session)
    except runs.ChangeError as exc:
        raise HTTPException(409, str(exc)) from exc


@app.post("/api/approve")
def approve(body: SessionIn) -> dict:
    return _act(store.approve, body.session)


@app.post("/api/offboard")
def offboard(body: SessionIn) -> dict:
    return _act(store.offboard, body.session)


@app.post("/api/record")
def decision_record(body: SessionIn, request: Request) -> dict:
    return _act(lambda s: record.write(store._get(s), _visitor(request)), body.session)


@app.get("/api/eval")
def eval_report() -> dict:
    return evaluate.run()
