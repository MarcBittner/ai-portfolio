from __future__ import annotations

import re
from functools import lru_cache
from pathlib import Path
from typing import Any

from fastapi import FastAPI, Header, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from . import actions, llm
from .agent import investigate, numbers
from .evaluate import run as run_eval
from .evidence import resolve
from .generate import SCENARIOS, build, catalog, public
from .retrieve import search
from .runbook import BY_ID

app = FastAPI(title="gpu-fabric-network-monitor", version="0.1.0")
STATIC = Path(__file__).parent / "static"
LIMIT_LABEL = "offline rules (the shared model is busy or a visitor limit is reached; try again shortly)"


def _visitor(req: Request) -> str:
    fwd = req.headers.get("x-forwarded-for", "")
    return fwd.split(",")[0].strip() or (req.client.host if req.client else "")


def _inc(iid: str, seed: int) -> dict[str, Any]:
    if iid not in SCENARIOS or not 0 <= seed < 100:
        raise HTTPException(404, f"unknown incident {iid}#{seed}")
    return build(iid, seed)


class InvestigateReq(BaseModel):
    incident: str
    seed: int = 0
    use_llm: bool = False


class ActionReq(BaseModel):
    incident: str
    seed: int = 0
    action: str


class DecideReq(BaseModel):
    action: str
    approve: bool


class AskReq(BaseModel):
    question: str = Field(min_length=3, max_length=300)
    use_llm: bool = False


@app.get("/health")
def health() -> dict[str, Any]:
    return {"ok": True, "llm_gateway": llm.enabled()}


@app.get("/api/incidents")
def incidents() -> list[dict[str, Any]]:
    return catalog()


@app.get("/api/incidents/{iid}")
def incident(iid: str, seed: int = 0) -> dict[str, Any]:
    return public(_inc(iid, seed))


def _summary(res: dict, visitor: str) -> dict[str, str]:
    c, rec = res["conclusion"], res["recommendation"]
    base = c["text"]
    if not llm.enabled():
        return {"text": base, "source": llm.source_label(None, asked=False)}
    facts = f"{c['text']} Action needed: {'no' if rec['no_action'] else 'yes, ask for approval'}."
    try:
        reply = llm.chat("You brief a network on-call engineer in two short sentences. Use only the facts given, "
                         "name the link or switch, and say whether action is needed.", facts, visitor, 70)
    except llm.LimitReached:
        return {"text": base, "source": LIMIT_LABEL}
    if reply and any(e in reply.text for e in c["entities"]) and numbers(reply.text) <= numbers(facts):
        return {"text": reply.text, "source": llm.source_label(reply)}
    return {"text": base, "source": llm.source_label(reply, rejected=reply is not None)}


@app.post("/api/investigate")
def run_investigation(req: InvestigateReq, request: Request) -> dict[str, Any]:
    res = investigate(_inc(req.incident, req.seed))
    res["summary"] = _summary(res, _visitor(request)) if req.use_llm else \
        {"text": res["conclusion"]["text"], "source": llm.source_label(None, asked=False)}
    return res


@app.post("/api/summary")
def summary(req: InvestigateReq, request: Request) -> dict[str, str]:
    return _summary(investigate(_inc(req.incident, req.seed)), _visitor(request))


@app.get("/api/evidence")
def evidence(incident: str, id: str, seed: int = 0) -> dict[str, Any]:
    try:
        return resolve(_inc(incident, seed), id)
    except (KeyError, ValueError):
        raise HTTPException(404, f"evidence {id} does not resolve") from None


def _sid(x_session: str | None) -> str:
    return (x_session or "anon")[:64]


@app.post("/api/actions/propose")
def propose(req: ActionReq, x_session: str | None = Header(None)) -> dict[str, Any]:
    rec = investigate(_inc(req.incident, req.seed))["recommendation"]
    try:
        return actions.propose(_sid(x_session), rec, req.action)
    except actions.UnknownAction as e:
        raise HTTPException(400, str(e)) from None


@app.post("/api/actions/decide")
def decide(req: DecideReq, x_session: str | None = Header(None)) -> dict[str, Any]:
    try:
        return actions.decide(_sid(x_session), req.action, req.approve)
    except actions.UnknownAction:
        raise HTTPException(404, "action was never proposed") from None


@app.post("/api/actions/execute")
def execute(req: DecideReq, x_session: str | None = Header(None)) -> dict[str, Any]:
    try:
        return actions.execute(_sid(x_session), req.action)
    except actions.NotApproved:
        raise HTTPException(409, "refused: the action has not been approved") from None
    except actions.UnknownAction:
        raise HTTPException(404, "action was never proposed") from None


@app.get("/api/actions/state")
def action_state(x_session: str | None = Header(None)) -> dict[str, Any]:
    return actions.state(_sid(x_session))


@app.post("/api/ask")
def ask(req: AskReq, request: Request) -> dict[str, Any]:
    hits = search(req.question, 3)
    out: dict[str, Any] = {"sections": [{k: h[k] for k in ("id", "title", "text", "score")} for h in hits]}
    if not hits:
        return {**out, "answer": "No runbook section matches.", "source": llm.source_label(None, asked=False)}
    top = hits[0]
    offline = f"Best match {top['id']} ({top['title']}): {top['text']}"
    if not (req.use_llm and llm.enabled()):
        return {**out, "answer": offline, "source": llm.source_label(None, asked=False)}
    ctx = "\n".join(f"[{h['id']}] {h['text'][:230]}" for h in hits[:2])
    try:
        reply = llm.chat("Answer the engineer's question in two sentences from the runbook sections only and cite "
                         "section ids in square brackets.", f"Question: {req.question}\n{ctx}", _visitor(request), 80)
    except llm.LimitReached:
        return {**out, "answer": offline, "source": LIMIT_LABEL}
    if reply:
        cited = set(re.findall(r"\[([A-Z-]+/[0-9.]+)\]", reply.text))
        if cited and cited <= {h["id"] for h in hits[:2]} and numbers(reply.text) <= numbers(ctx):
            return {**out, "answer": reply.text, "source": llm.source_label(reply)}
    return {**out, "answer": offline, "source": llm.source_label(reply, rejected=reply is not None)}


@lru_cache(maxsize=1)
def _eval() -> dict[str, Any]:
    return run_eval()


@app.get("/api/eval")
def eval_report() -> dict[str, Any]:
    return _eval()


@app.get("/api/runbook/{doc}/{sec}")
def runbook(doc: str, sec: str) -> dict[str, Any]:
    s = BY_ID.get(f"{doc}/{sec}")
    if not s:
        raise HTTPException(404, "no such section")
    return s


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")
