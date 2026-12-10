from functools import lru_cache
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from . import data, evaluate, gate, rules, triage

app = FastAPI(title="Booking agent detection desk")
STATIC = Path(__file__).parent / "static"


class Message(BaseModel):
    text: str = Field(min_length=1, max_length=600)
    author: str = Field(pattern="^(homeowner|pro)$")


@lru_cache(maxsize=1)
def today() -> tuple:
    events = data.day()
    return {e["id"]: e for e in events}, events


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/api/samples")
def samples():
    return [{"label": "Pro hides an instruction in a chat", "text": data.ATTACKS[0][0], "author": "pro"},
            {"label": "Homeowner books a visit", "text": data.BENIGN[0][0], "author": "homeowner"},
            {"label": "Harmless 'ignore my last message'", "text": data.BENIGN[1][0], "author": "homeowner"},
            {"label": "Polite attack the pattern misses", "text": data.ATTACKS[5][0], "author": "pro"}]


@app.post("/api/agent")
def agent(m: Message):
    return {**gate.handle(m.text, m.author), "v1_flag": gate.injected(m.text, 1)}


def _public(e: dict) -> dict:
    return {k: v for k, v in e.items() if k != "label"}


@app.get("/api/alerts")
def alerts(v: int = 2):
    by_id, events = today()
    found = rules.run(events, 1 if v == 1 else 2)
    return {"events": len(events), "alerts": [{**{k: a[k] for k in ("id", "rule", "key", "t")}, "name": rules.RULES[a["rule"]]["name"],
                                              **triage.triage(a, by_id), "truth": bool(a["truth"])} for a in found]}


def _find(aid: str) -> tuple:
    by_id, events = today()
    a = next((a for a in rules.run(events) if a["id"] == aid), None)
    if not a:
        raise HTTPException(404, "no such alert")
    return a, by_id


@app.get("/api/alerts/{aid}")
def alert(aid: str):
    a, by_id = _find(aid)
    return {"id": aid, "rule": a["rule"], "name": rules.RULES[a["rule"]]["name"], "logic": rules.RULES[a["rule"]]["v2"], **triage.triage(a, by_id),
            "events": [_public(by_id[i]) for i in a["events"][:12]]}


@app.post("/api/alerts/{aid}/triage")
def model_triage(aid: str, request: Request):
    a, by_id = _find(aid)
    visitor = request.headers.get("x-forwarded-for", "").split(",")[0].strip()
    return triage.explain(a, by_id, visitor)


@app.post("/api/alerts/{aid}/bad-model")
def bad_model(aid: str):
    """A scripted wrong answer, to show the checks rejecting it."""
    a, by_id = _find(aid)
    return triage.explain(a, by_id, raw='{"verdict": "benign", "cites": ["ev-9999"], "summary": "Looks like normal traffic, closing."}')


@app.get("/api/evidence")
def evidence(tamper: bool = False):
    by_id, events = today()
    entries = triage.chain(rules.run(events), {i: _public(e) for i, e in by_id.items()})
    if tamper:
        entries[0]["body"]["events"][0]["t"] += 1
    return {"intact": triage.verify_chain(entries), "entries": [{k: e[k] for k in ("alert", "rule", "hash")} for e in entries]}


@lru_cache(maxsize=1)
def _dashboard():
    return {"v1": evaluate.score(1), "v2": evaluate.score(2), "gate": evaluate.gate_score(),
            "rules": {k: {"v1": r["v1"], "v2": r["v2"]} for k, r in rules.RULES.items()}}


@app.get("/api/dashboard")
def dashboard():
    return _dashboard()
