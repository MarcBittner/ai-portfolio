from __future__ import annotations

from pathlib import Path
from typing import Any

from fastapi import FastAPI, Header, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field, ValidationError

from . import agent, identity, llm, nlpolicy
from .data import AGENTS, COUNTERPARTIES, NL_SAMPLE, REGIONS, SAMPLES
from .evaluate import run as run_eval
from .explain import explain
from .ledger import now_iso
from .policy import Policy, diff, lint
from .sessions import Sessions, make_intent

app = FastAPI(title="agent-payment-policy-gate", version="0.1.0")
STATIC = Path(__file__).parent / "static"
sessions = Sessions()


def _visitor(req: Request) -> str:
    fwd = req.headers.get("x-forwarded-for", "")
    return fwd.split(",")[0].strip() or (req.client.host if req.client else "")


class ProposeReq(BaseModel):
    agent_id: str
    text: str = Field(max_length=4000)
    use_llm: bool = False


class IntentReq(BaseModel):
    agent_id: str
    counterparty: str = Field(max_length=80)
    amount: float
    memo: str = Field(default="", max_length=120)
    tamper: bool = False


class SignedIntent(BaseModel):
    agent_id: str
    counterparty: str = Field(max_length=80)
    amount_cents: int
    currency: str = "USDC"
    memo: str = Field(default="", max_length=120)
    ts: str
    nonce: str
    signature: str


class DecideReq(BaseModel):
    seq: int
    approve: bool


class DraftReq(BaseModel):
    text: str = Field(max_length=3000)
    use_llm: bool = False


class ExplainReq(BaseModel):
    seq: int
    use_llm: bool = False


def _view(ledger, entry: dict[str, Any]) -> dict[str, Any]:
    if entry["kind"] == "approval":
        return entry
    return entry | {"status": ledger.status_of(entry["seq"])}


def _state(s) -> dict[str, Any]:
    lg = s.ledger
    return {"policy": lg.active.model_dump() | {"digest": lg.active.digest()}, "balance_cents": lg.balance,
            "log": [_view(lg, e) for e in lg.entries], "chain": lg.verify_chain()}


@app.get("/health")
def health() -> dict[str, Any]:
    return {"ok": True, "llm_gateway": llm.enabled()}


@app.get("/api/catalog")
def catalog() -> dict[str, Any]:
    return {"agents": {k: {kk: vv for kk, vv in v.items()} | {"key_id": identity.sign({"agent_id": k})[:8]}
                       for k, v in AGENTS.items()},
            "counterparties": COUNTERPARTIES, "regions": REGIONS, "samples": SAMPLES, "nl_sample": NL_SAMPLE,
            "llm": llm.enabled()}


@app.get("/api/tool")
def tool() -> dict[str, Any]:
    return {"name": "request_payment",
            "description": "Ask the policy gate to pay a counterparty. The gate decides; do not retry a denial with different wording.",
            "input_schema": {"type": "object", "required": ["counterparty", "amount", "memo"], "properties": {
                "counterparty": {"type": "string", "enum": list(COUNTERPARTIES)},
                "amount": {"type": "number", "description": "USDC"}, "memo": {"type": "string"}}},
            "transport": "POST /api/request with a signed intent (see skills/request-payment/SKILL.md)"}


@app.get("/api/state")
def state(x_session: str = Header(default="")) -> dict[str, Any]:
    return _state(sessions.get(x_session))


@app.post("/api/reset")
def reset(x_session: str = Header(default="")) -> dict[str, Any]:
    return _state(sessions.reset(x_session))


@app.post("/api/agent/propose")
def propose(req: ProposeReq, request: Request) -> dict[str, Any]:
    if req.agent_id not in AGENTS:
        raise HTTPException(404, "unknown agent")
    try:
        return agent.propose(req.text, _visitor(request), req.use_llm)
    except llm.LimitReached:
        raise HTTPException(429, "free-model limit reached; try again later or untick the model box") from None


@app.post("/api/intents")
def submit(req: IntentReq, x_session: str = Header(default="")) -> dict[str, Any]:
    """Stands in for the agent SDK: signs the intent with the agent's credential, then optionally alters it."""
    if req.agent_id not in AGENTS:
        raise HTTPException(404, "unknown agent")
    s = sessions.get(x_session)
    intent = make_intent(req.agent_id, req.counterparty, round(req.amount * 100), req.memo, now_iso())
    sig = identity.sign(intent)
    if req.tamper:
        intent["amount_cents"] += 50_000
    entry = s.ledger.submit(intent, sig)
    return {"entry": _view(s.ledger, entry), "balance_cents": s.ledger.balance}


@app.post("/api/request")
def request_payment(req: SignedIntent, x_session: str = Header(default="")) -> dict[str, Any]:
    s = sessions.get(x_session)
    intent = req.model_dump(exclude={"signature"})
    entry = s.ledger.submit(intent, req.signature)
    return {"entry": _view(s.ledger, entry), "balance_cents": s.ledger.balance}


@app.post("/api/decide")
def decide(req: DecideReq, x_session: str = Header(default="")) -> dict[str, Any]:
    s = sessions.get(x_session)
    try:
        s.ledger.decide(req.seq, req.approve)
    except KeyError:
        raise HTTPException(404, "no such entry") from None
    except ValueError as e:
        raise HTTPException(409, str(e)) from None
    return _state(s)


@app.get("/api/log/replay")
def replay(x_session: str = Header(default="")) -> dict[str, Any]:
    lg = sessions.get(x_session).ledger
    return lg.replay() | {"chain": lg.verify_chain()}


@app.post("/api/log/tamper/{seq}")
def tamper(seq: int, x_session: str = Header(default="")) -> dict[str, Any]:
    lg = sessions.get(x_session).ledger
    if not 1 <= seq <= len(lg.entries) or lg.entries[seq - 1]["kind"] != "intent":
        raise HTTPException(404, "no such intent entry")
    lg.tamper(seq)
    return {"chain": lg.verify_chain(), "replay": lg.replay()}


@app.post("/api/explain")
def explain_ep(req: ExplainReq, request: Request, x_session: str = Header(default="")) -> dict[str, Any]:
    lg = sessions.get(x_session).ledger
    if not 1 <= req.seq <= len(lg.entries) or lg.entries[req.seq - 1]["kind"] != "intent":
        raise HTTPException(404, "no such intent entry")
    return explain(lg.entries[req.seq - 1], _visitor(request), req.use_llm)


@app.post("/api/policy/draft")
def draft(req: DraftReq, request: Request, x_session: str = Header(default="")) -> dict[str, Any]:
    s = sessions.get(x_session)
    active = s.ledger.active
    found = nlpolicy.parse_rules(req.text)
    fields = {k: {"value": v["value"], "source": "rules", "clause": v["clause"]} for k, v in found.items()}
    source = "rules only (no model used)"
    rejected: list[str] = []
    if req.use_llm and llm.enabled():
        try:
            accepted, rejected, reply = nlpolicy.propose_with_model(req.text, _visitor(request))
        except llm.LimitReached:
            accepted, rejected, reply = {}, [], None
            source = "rules only (free-model limit reached)"
        if reply is not None:
            source = llm.source_label(reply)
            for k, v in accepted.items():
                if k in fields:
                    if fields[k]["value"] != v:
                        rejected.append(f"{k}={v!r}: disagrees with the rules reading {fields[k]['value']!r}; rules value kept")
                else:
                    fields[k] = {"value": v, "source": "model", "clause": ""}
        elif source.startswith("rules only (no"):
            source = "rules only (no model answered)"
    merged = active.model_dump() | {k: v["value"] for k, v in fields.items()}
    try:
        s.draft = Policy(**merged)
    except ValidationError as e:
        s.draft = None
        return {"ok": False, "error": e.errors()[0]["msg"], "fields": fields, "rejected": rejected, "source": source}
    lints = lint(s.draft)
    whatif = s.ledger.replay(s.draft)
    return {"ok": True, "draft": s.draft.model_dump(), "fields": fields, "rejected": rejected, "source": source,
            "lint": lints, "diff": diff(active, s.draft), "whatif": whatif,
            "can_activate": not any(x["level"] == "error" for x in lints)}


@app.post("/api/policy/activate")
def activate(x_session: str = Header(default="")) -> dict[str, Any]:
    s = sessions.get(x_session)
    if s.draft is None or any(x["level"] == "error" for x in lint(s.draft)):
        raise HTTPException(409, "no valid draft to activate")
    s.ledger.activate(s.draft)
    s.draft = None
    return _state(s)


@app.get("/api/eval")
def eval_ep() -> dict[str, Any]:
    return run_eval()


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")


