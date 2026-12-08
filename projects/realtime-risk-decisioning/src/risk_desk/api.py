from __future__ import annotations

import copy
from collections import OrderedDict
from pathlib import Path

from fastapi import FastAPI, Header, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from . import agent, audit, evaluate, llm, ops
from .data import SAMPLES, history
from .engine import BASE_RULES, backtest, decide, describe

app = FastAPI(title="Real-time risk decisioning")
ROWS = history()
_SESSIONS: OrderedDict[str, dict] = OrderedDict()


def session(sid: str) -> dict:
    s = _SESSIONS.get(sid)
    if s is None:
        s = _SESSIONS[sid] = {"rules": copy.deepcopy(BASE_RULES), "pending": None, "log": []}
        while len(_SESSIONS) > 200:
            _SESSIONS.popitem(last=False)
    _SESSIONS.move_to_end(sid)
    return s


def visitor(request: Request) -> str:
    fwd = request.headers.get("x-forwarded-for", "")
    return fwd.split(",")[-1].strip() or (request.client.host if request.client else "")


def public_rules(s: dict) -> list[dict]:
    return [{**r, "text": describe(r)} for r in s["rules"]]


class DecideIn(BaseModel):
    sample: str


class DraftIn(BaseModel):
    request: str = Field(min_length=5, max_length=400)


class ApproveIn(BaseModel):
    approver: str = Field(min_length=2, max_length=40)


class DrillIn(BaseModel):
    scenario: str


@app.get("/health")
def health():
    return {"ok": True, "llm_gateway": llm.enabled()}


@app.get("/")
def index():
    return FileResponse(Path(__file__).parent / "static" / "index.html")


@app.get("/api/state")
def state(x_session: str = Header("anon")):
    return {"samples": SAMPLES, "rules": public_rules(session(x_session)),
            "scenarios": ops.SCENARIOS, "guided_request": evaluate.GUIDED_REQUEST,
            "history": len(ROWS)}


@app.post("/api/decide")
def api_decide(body: DecideIn, x_session: str = Header("anon")):
    if body.sample not in SAMPLES:
        raise HTTPException(404, "unknown sample")
    s, txn = session(x_session), SAMPLES[body.sample]["txn"]
    result = decide(txn, s["rules"])
    audit.append(s["log"], "engine", "decision", {"txn": txn["id"], **result})
    return {"txn": txn, **result, "template_note": agent.template_note(txn, result, s["rules"])}


@app.post("/api/explain")
def api_explain(body: DecideIn, request: Request, x_session: str = Header("anon")):
    """Separate from the decision so a slow or dead model never delays a verdict."""
    if body.sample not in SAMPLES:
        raise HTTPException(404, "unknown sample")
    rules, txn = session(x_session)["rules"], SAMPLES[body.sample]["txn"]
    return agent.explain(txn, decide(txn, rules), rules, visitor(request))


@app.post("/api/rules/draft")
def api_draft(body: DraftIn, request: Request, x_session: str = Header("anon")):
    s = session(x_session)
    draft = agent.draft_rule(body.request, visitor(request))
    s["pending"] = None
    if draft["rule"]:
        rule = {**draft["rule"], "id": f"NEW-{len(s['rules']) - len(BASE_RULES) + 1:03d}",
                "domain": "fraud"}
        draft["rule"] = {**rule, "text": describe(rule)}
        draft["backtest"] = backtest(ROWS, s["rules"], rule)
        if draft["backtest"]["passed"]:
            s["pending"] = rule
    audit.append(s["log"], "agent", "rule_drafted",
                 {"rule": draft["rule"] and draft["rule"]["text"], "gate_passed": s["pending"] is not None})
    return draft


@app.post("/api/rules/approve")
def api_approve(body: ApproveIn, x_session: str = Header("anon")):
    s = session(x_session)
    rule, s["pending"] = s["pending"], None
    if rule is None:
        raise HTTPException(409, "no rule has passed the release gate")
    s["rules"].append(rule)
    audit.append(s["log"], body.approver, "rule_approved", {"id": rule["id"], "rule": describe(rule)})
    return {"rules": public_rules(s)}


@app.post("/api/drill")
def api_drill(body: DrillIn, x_session: str = Header("anon")):
    if body.scenario not in ops.SCENARIOS:
        raise HTTPException(404, "unknown scenario")
    s = session(x_session)
    out = ops.drill(ROWS, s["rules"], body.scenario)
    audit.append(s["log"], "operator", "drill", {"scenario": body.scenario, "p99_ms": out["p99_ms"]})
    return out


@app.get("/api/audit")
def api_audit(x_session: str = Header("anon")):
    log = session(x_session)["log"]
    return {"entries": log[-12:], "chain": audit.verify(log)}


@app.post("/api/audit/tamper")
def api_tamper(x_session: str = Header("anon")):
    """Edits a copy of the log, never the log itself."""
    log = copy.deepcopy(session(x_session)["log"])
    if not log:
        raise HTTPException(409, "nothing logged yet")
    log[0]["detail"] = {"edited": "verdict changed after the fact"}
    return {"chain": audit.verify(log)}


@app.get("/api/eval")
def api_eval():
    return evaluate.run()


@app.post("/api/reset")
def api_reset(x_session: str = Header("anon")):
    _SESSIONS.pop(x_session, None)
    return {"rules": public_rules(session(x_session))}
