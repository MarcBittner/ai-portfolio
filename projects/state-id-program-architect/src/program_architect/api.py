from __future__ import annotations

import threading
from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from . import data, explain, intake, llm, rules
from .evaluate import run as run_eval

app = FastAPI(title="state-id-program-architect", version="0.1.0")
STATIC = Path(__file__).parent / "static"
_eval_cache: dict[str, Any] = {}


def _warm() -> None:
    for cid in data.CUSTOMERS:
        rules.recommend(cid)


threading.Thread(target=_warm, daemon=True).start()


def _visitor(req: Request) -> str:
    fwd = req.headers.get("x-forwarded-for", "")
    return fwd.split(",")[0].strip() or (req.client.host if req.client else "")


class Plan(BaseModel):
    customer: str = Field(max_length=40)
    decisions: dict[str, str] | None = None
    extra: list[str] = Field(default_factory=list, max_length=11)
    use_llm: bool = False


class Ask(Plan):
    question: str = Field(max_length=200)


class Text(BaseModel):
    text: str = Field(max_length=1000)
    use_llm: bool = False


def _prepare(req: Plan) -> tuple[dict[str, str], list[str]]:
    if req.customer not in data.CUSTOMERS:
        raise HTTPException(404, "unknown customer")
    d = req.decisions if req.decisions is not None else data.CUSTOMERS[req.customer]["baseline"]
    if not rules.valid_decisions(d):
        raise HTTPException(400, "decisions must choose one known option for every decision")
    if set(req.extra) - set(data.REQS):
        raise HTTPException(400, "unknown requirement id")
    return d, req.extra


@app.get("/health")
def health() -> dict[str, Any]:
    return {"ok": True, "llm_gateway": llm.enabled()}


@app.get("/api/customers")
def customers() -> dict[str, Any]:
    cs = []
    for c in data.CUSTOMERS.values():
        cs.append({**{k: c[k] for k in ("id", "name", "blurb", "budget", "weeks", "baseline", "facts")},
                   "requirements": [{"id": r, "name": data.REQS[r]["name"], "why": data.REQS[r]["why"]}
                                    for r in c["requirements"]]})
    opts = {k: {o: {"label": v[0], "cost": v[1], "weeks": v[2]} for o, v in m.items()}
            for k, m in data.OPTIONS.items()}
    return {"customers": cs, "options": opts, "order": data.BASE_ORDER,
            "catalogue": {k: v["name"] for k, v in data.REQS.items()},
            "questions": explain.QUESTIONS, "procurement_limit": data.PROCUREMENT_LIMIT,
            "bid_weeks": data.BID_WEEKS}


@app.post("/api/check")
def check(req: Plan) -> dict[str, Any]:
    d, extra = _prepare(req)
    return rules.evaluate(req.customer, d, extra)


@app.post("/api/recommend")
def recommend(req: Plan) -> dict[str, Any]:
    _, extra = _prepare(req)
    return rules.recommend(req.customer, extra)


@app.post("/api/brief")
def brief(req: Plan, request: Request) -> dict[str, Any]:
    d, extra = _prepare(req)
    res = rules.evaluate(req.customer, d, extra)
    rec = rules.recommend(req.customer, extra)
    return {"brief": explain.brief(req.customer, res, rec, req.use_llm, _visitor(request)),
            "facts": explain.brief_facts(req.customer, res, rec)}


@app.post("/api/ask")
def ask(req: Ask, request: Request) -> dict[str, Any]:
    d, extra = _prepare(req)
    topic = explain.topic_for(req.question)
    if topic is None:
        return {"topic": None, "answer": {
            "text": "No topic matched. Ask about replacing the records system, wallets, privacy, "
                    "the first 90 days, or the cheapest fix.", "source": "offline rules"}}
    res = rules.evaluate(req.customer, d, extra)
    rec = rules.recommend(req.customer, extra)
    return {"topic": topic,
            "answer": explain.answer(topic, req.customer, d, res, rec, req.use_llm, _visitor(request))}


@app.post("/api/intake")
def intake_ep(req: Text, request: Request) -> dict[str, Any]:
    r = intake.intake(req.text, req.use_llm, _visitor(request))
    return {**r, "named": [{"id": i, "name": data.REQS[i]["name"]} for i in r["matches"]]}


@app.get("/api/eval")
def eval_ep() -> dict[str, Any]:
    if "r" not in _eval_cache:
        _eval_cache["r"] = run_eval()
    return _eval_cache["r"]


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")
