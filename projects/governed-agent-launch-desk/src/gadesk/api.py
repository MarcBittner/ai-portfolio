"""FastAPI service. Each browser gets its own in-memory session (x-session header)."""

from __future__ import annotations

import copy
from collections import OrderedDict
from pathlib import Path

from fastapi import FastAPI, Header, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel

from gadesk import __version__, audit, backwards, evaluate, llm, review
from gadesk.classify import PROVIDERS
from gadesk.data import BY_ID, NOTES, TICKETS
from gadesk.pipeline import DEFAULT_CONFIG, process

STATIC = Path(__file__).parent / "static"
app = FastAPI(title="governed-agent-launch-desk", version=__version__)
_sessions: OrderedDict[str, dict] = OrderedDict()


def _s(sid: str) -> dict:
    sid = (sid or "anon")[:40]
    if sid not in _sessions:
        _sessions[sid] = {"cfg": dict(DEFAULT_CONFIG), "runs": {}, "decisions": {}, "log": []}
        if len(_sessions) > 100:
            _sessions.popitem(last=False)
    _sessions.move_to_end(sid)
    return _sessions[sid]


def _visitor(request: Request) -> str:
    fwd = request.headers.get("x-forwarded-for", "")
    return fwd.split(",")[0].strip() or (request.client.host if request.client else "")


def _record(s: dict, res: dict) -> None:
    s["runs"][res["ticket"]] = res
    audit.append(s["log"], "agent", {
        "ticket": res["ticket"], "invoice": res["invoice"], "amount": res["amount"],
        "intent": res["intent"], "classifier": res["classifier"]["provider"],
        "action": res["decision"]["action"], "does": res["decision"]["does"]})


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "version": __version__, "tickets": len(TICKETS),
            "gateway": llm.configured()}


@app.get("/api/notes")
def notes() -> list[dict]:
    return [{"id": i, "text": t} for i, t in NOTES]


class Backwards(BaseModel):
    use_model: bool = False


@app.post("/api/backwards")
def post_backwards(req: Backwards, request: Request) -> dict:
    return backwards.plan(req.use_model, _visitor(request))


@app.get("/api/tickets")
def tickets() -> list[dict]:
    return [{"id": t.id, "vendor": t.vendor, "invoice": t.invoice, "text": t.text} for t in TICKETS]


class Config(BaseModel):
    classify: str
    draft: str = "template"
    bank_tripwire: bool = True
    human_limit: int = 5000


@app.get("/api/config")
def get_config(x_session: str = Header("")) -> dict:
    return _s(x_session)["cfg"]


@app.post("/api/config")
def set_config(c: Config, x_session: str = Header("")) -> dict:
    if c.classify not in PROVIDERS or c.draft not in ("template", "gateway"):
        raise HTTPException(422, "unknown provider")
    if not 100 <= c.human_limit <= 100000:
        raise HTTPException(422, "human_limit out of range")
    s = _s(x_session)
    s["cfg"] = c.model_dump()
    return s["cfg"]


class One(BaseModel):
    id: str


@app.post("/api/ticket")
def run_one(req: One, request: Request, x_session: str = Header("")) -> dict:
    if req.id not in BY_ID:
        raise HTTPException(404, "unknown ticket")
    s = _s(x_session)
    res = process(BY_ID[req.id], s["cfg"], _visitor(request))
    s["decisions"].pop(req.id, None)
    _record(s, res)
    return res


@app.post("/api/run")
def run_month(request: Request, x_session: str = Header("")) -> dict:
    s = _s(x_session)
    s.update(runs={}, decisions={}, log=[])
    for t in TICKETS:
        _record(s, process(t, s["cfg"], _visitor(request)))
    auto = sum(1 for r in s["runs"].values() if r["decision"]["action"] == "auto")
    return {"ran": len(TICKETS), "queued": len(TICKETS) - auto, "auto": auto}


@app.get("/api/queue")
def queue(x_session: str = Header("")) -> list[dict]:
    s = _s(x_session)
    return [{**r, "decision_by_human": s["decisions"].get(r["ticket"])}
            for r in s["runs"].values() if r["decision"]["action"] == "human"]


class Decide(BaseModel):
    ticket: str
    approve: bool


@app.post("/api/decide")
def decide(d: Decide, x_session: str = Header("")) -> dict:
    s = _s(x_session)
    r = s["runs"].get(d.ticket)
    if not r or r["decision"]["action"] != "human":
        raise HTTPException(404, "not in the queue")
    if d.ticket in s["decisions"]:
        raise HTTPException(409, "already decided")
    s["decisions"][d.ticket] = "approved" if d.approve else "rejected"
    return audit.append(s["log"], "human", {
        "ticket": d.ticket, "invoice": r["invoice"], "amount": r["amount"],
        "decision": s["decisions"][d.ticket], "by": "controller (simulated)", "simulated": True})


@app.post("/api/eval")
def run_eval(request: Request, x_session: str = Header("")) -> dict:
    return evaluate.run(_s(x_session)["cfg"], _visitor(request))


@app.get("/api/audit")
def get_audit(x_session: str = Header("")) -> dict:
    s = _s(x_session)
    return {"entries": s["log"][-60:], "total": len(s["log"]), "verify": audit.verify(s["log"])}


@app.post("/api/audit/tamper")
def tamper(x_session: str = Header("")) -> dict:
    s = _s(x_session)
    target = next((e for e in s["log"] if e["kind"] == "human"), None) or \
        next((e for e in s["log"] if e["amount"]), None)
    if not target:
        raise HTTPException(409, "nothing to tamper with: run the month first")
    target["amount"] = round(target["amount"] / 10, 2)
    return {"edited": target["seq"], "note": "amount divided by 10 in the stored entry"}


@app.get("/api/review")
def get_review(x_session: str = Header("")) -> dict:
    s = _s(x_session)
    return {"results": review.results(s["runs"], s["decisions"]),
            "runbook": review.runbook(copy.deepcopy(s["cfg"]))}


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")
