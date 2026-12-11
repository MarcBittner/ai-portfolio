from __future__ import annotations

import uuid
from collections import OrderedDict
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from . import builder, catalog, engine, evals, llm

app = FastAPI(title="Practice waitlist automation")
PAGE = Path(__file__).parent / "static" / "index.html"
SESSIONS: OrderedDict[str, engine.Engine] = OrderedDict()
MAX_SESSIONS = 200


class DraftIn(BaseModel):
    text: str = Field(min_length=3, max_length=500)
    use_model: bool = True


class RunIn(BaseModel):
    rule: dict
    scenario: str = "normal"


class ActIn(BaseModel):
    session: str
    run: str
    approve: bool = True


@app.get("/")
def index() -> FileResponse:
    return FileResponse(PAGE)


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "model_configured": llm.enabled()}


@app.get("/api/catalog")
def get_catalog() -> dict:
    return {"triggers": catalog.TRIGGERS, "actions": catalog.ACTIONS, "scenarios": engine.SCENARIOS}


@app.post("/api/draft")
def draft(body: DraftIn, request: Request) -> dict:
    out = builder.draft(body.text, request.headers.get("x-forwarded-for", "")[:64], body.use_model)
    if out["status"] == "ok":
        out["dry_run"] = engine.dry_run(out["rule"])
    return out


@app.post("/api/run")
def run(body: RunIn) -> dict:
    try:
        eng, result = engine.start(body.rule, body.scenario)
    except (ValueError, KeyError, TypeError) as e:
        raise HTTPException(422, str(e)) from e
    session = uuid.uuid4().hex
    SESSIONS[session] = eng
    while len(SESSIONS) > MAX_SESSIONS:
        SESSIONS.popitem(last=False)
    return {"session": session, **eng.view(result)}


def _act(body: ActIn, fn) -> dict:
    eng = SESSIONS.get(body.session)
    if not eng or body.run not in eng.runs:
        raise HTTPException(404, "That run has expired. Run it again.")
    try:
        result = fn(eng)
    except ValueError as e:
        raise HTTPException(409, str(e)) from e
    return {"session": body.session, **eng.view(result)}


@app.post("/api/retry")
def retry(body: ActIn) -> dict:
    return _act(body, lambda e: e.retry(body.run))


@app.post("/api/decide")
def decide(body: ActIn) -> dict:
    return _act(body, lambda e: e.decide(body.run, body.approve))


@app.get("/api/eval")
def run_eval() -> dict:
    return evals.run()
