from functools import lru_cache
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from . import __version__, llm, policy
from .accounts import ACCOUNTS, NOW
from .agent import run_turn
from .decide import contact_decision, settlement_candidates
from .evaluate import run as run_eval
from .store import Store

STATIC = Path(__file__).parent / "static"

GUIDED = [
    {"label": "1 · What are my options?", "message": "What are my options?"},
    {"label": "2 · That is too much for me", "message": "That is too much for me"},
    {"label": "3 · OK, I accept", "message": "OK, I accept"},
    {"label": "4 · I dispute this debt", "message": "I don't owe this, it's not my debt"},
    {"label": "5 · Stop calling me", "message": "Please stop calling me."},
    {"label": "6 · I'll call my lawyer", "message": "I'm going to call my lawyer."},
    {"label": "7 · I can only do half of that", "message": "I can only do half of that"},
]


class Turn(BaseModel):
    session: str = Field(min_length=4, max_length=64)
    account_id: str
    message: str = Field(min_length=1, max_length=400)
    bad_model: bool = False


class Approve(BaseModel):
    note: str = Field(default="", max_length=300)


def visitor(request: Request) -> str:
    fwd = request.headers.get("x-forwarded-for", "")
    return fwd.split(",")[0].strip() or (request.client.host if request.client else "")


def create_app(store: Store | None = None) -> FastAPI:
    st = store or Store()
    app = FastAPI(title="recovery-negotiation-agent", version=__version__)

    def acct(account_id: str):
        a = ACCOUNTS.get(account_id)
        if not a:
            raise HTTPException(404, "no such account")
        return a

    @app.get("/health")
    def health() -> dict:
        return {"status": "ok", "version": __version__, "gateway": bool(llm.gateway_url())}

    @app.get("/api/accounts")
    def accounts() -> dict:
        return {"now_utc": NOW.strftime("%Y-%m-%d %H:%M"), "guided": GUIDED,
                "accounts": [{"id": a.id, "name": a.name, "balance": a.balance, "days_past_due": a.days_past_due,
                              "segment": a.segment, "story": a.story, **{k: contact_decision(a)[k] for k in ("action",)}}
                             for a in ACCOUNTS.values()]}

    @app.get("/api/accounts/{account_id}")
    def account(account_id: str) -> dict:
        a = acct(account_id)
        return {"account": {**a.__dict__, "capacity": a.capacity, "segment": a.segment},
                "contact": contact_decision(a), "settlements": settlement_candidates(a),
                "policy": {"window": policy.WINDOW, "call_cap_7d": policy.CALL_CAP_7D, "lump_floor": policy.LUMP_FLOOR,
                           "plan_floor": policy.PLAN_FLOOR, "min_monthly": policy.MIN_MONTHLY}}

    @app.post("/api/turn")
    def turn(body: Turn, request: Request) -> dict:
        return run_turn(st, acct(body.account_id), body.session, body.message, body.bad_model, visitor(request))

    @app.get("/api/review")
    def review() -> list[dict]:
        return st.reviews[-50:]

    @app.post("/api/review/{review_id}/approve")
    def approve(review_id: int, body: Approve) -> dict:
        if len(body.note.strip()) < 3:
            raise HTTPException(422, "a reviewer note is required")
        with st.lock:
            r = st.approve(review_id, body.note.strip())
            if not r:
                raise HTTPException(404, "no pending review with that id")
            st.log(r["session"], r["account"], "review_approved", {"review": review_id, "note": body.note.strip()})
        return r

    @app.get("/api/audit")
    def audit(session: str = "") -> dict:
        rows = [e for e in st.audit if not session or e["session"] == session][-100:]
        return {"chain": st.verify_chain(), "entries": rows}

    @app.get("/api/eval")
    def evaluation() -> dict:
        return _eval()

    @app.get("/", include_in_schema=False)
    def index() -> FileResponse:
        return FileResponse(STATIC / "index.html")

    return app


@lru_cache(maxsize=1)
def _eval() -> dict:
    return run_eval()


app = create_app()
