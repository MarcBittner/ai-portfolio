import time
from datetime import date
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import db, evals, llm, model
from .data import CUSTOMERS, DISCOUNT_DAYS, DISCOUNT_PCT, SCENARIOS
from .match import AUTO_THRESHOLD, CHECKS, propose

app = FastAPI(title="ar-cash-application-agent")
STATIC = Path(__file__).parent / "static"


def _visitor(request: Request) -> str:
    fwd = request.headers.get("x-forwarded-for", "")
    return fwd.split(",")[0].strip() or (request.client.host if request.client else "")


class PaymentIn(BaseModel):
    payer: str = Field(max_length=120)
    amount: int = Field(gt=0, le=100_000_000_00)
    date: str
    method: str = Field(default="ACH", max_length=20)
    text: str = Field(max_length=2000)
    use_model: bool = True


class ApproveIn(BaseModel):
    id: str
    option: int = 0
    reason: str = ""


class RejectIn(BaseModel):
    id: str
    reason: str = ""


class IdIn(BaseModel):
    id: str


class EvalIn(BaseModel):
    disable: list[str] = []


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/api/state")
def state():
    return {
        "gateway": bool(llm.gateway_url()), "checks": CHECKS, "threshold": AUTO_THRESHOLD,
        "terms": f"{DISCOUNT_PCT}/{DISCOUNT_DAYS} net 30", "customers": CUSTOMERS,
        "invoices": db.invoices(), "queue": db.queue(), "audit": db.audit(),
        "scenarios": [{"id": k, **v} for k, v in SCENARIOS.items()],
    }


@app.post("/api/match")
def match(body: PaymentIn, request: Request):
    try:
        date.fromisoformat(body.date)
    except ValueError as e:
        raise HTTPException(422, "date must be YYYY-MM-DD") from e
    pay = body.model_dump(exclude={"use_model"})
    t0 = time.time()
    picker = model.make_picker(_visitor(request)) if body.use_model and llm.gateway_url() else None
    proposal = propose(pay, db.invoices(), picker=picker)
    proposal["seconds"] = round(time.time() - t0, 1)
    pid = db.save_payment(pay, proposal)
    posted = proposal["decision"] == "AUTO" and db.post(pid, proposal["lines"], "agent", "auto-post", f"confidence {proposal['confidence']:.2f}, {proposal['source']}")
    if proposal["decision"] == "AUTO" and not posted:
        proposal["decision"], proposal["reason"] = "QUEUE", "ledger changed since matching"
    return {"id": pid, "posted": posted, **proposal}


@app.post("/api/approve")
def approve(body: ApproveIn):
    row = db.get_payment(body.id)
    if not row:
        raise HTTPException(404, "unknown payment")
    p = row["proposal"]
    if body.option == 0:
        lines = p["lines"]
    elif 0 < body.option <= len(p["alternatives"]):
        lines = p["alternatives"][body.option - 1]
    else:
        raise HTTPException(422, "unknown option")
    if not lines:
        raise HTTPException(409, "nothing to apply: choose a candidate set or reject the payment")
    if len(body.reason.strip()) < 10:
        raise HTTPException(409, "a written reason of at least 10 characters is required to post a queued payment")
    if not db.post(body.id, lines, "person", "approve", body.reason.strip()):
        raise HTTPException(409, "payment already handled, or an invoice balance changed")
    return {"posted": sum(ln["apply"] for ln in lines)}


@app.post("/api/reject")
def reject(body: RejectIn):
    if not db.get_payment(body.id):
        raise HTTPException(404, "unknown payment")
    if not db.reject(body.id, "person", body.reason.strip() or "rejected"):
        raise HTTPException(409, "payment already handled")
    return {"rejected": True}


@app.post("/api/note")
def note(body: IdIn, request: Request):
    row = db.get_payment(body.id)
    if not row:
        raise HTTPException(404, "unknown payment")
    return model.draft_note(row["proposal"], _visitor(request))


@app.post("/api/reset")
def reset():
    db.reset()
    return {"reset": True}


@app.post("/api/eval")
def run_eval(body: EvalIn):
    bad = set(body.disable) - set(CHECKS)
    if bad:
        raise HTTPException(422, f"unknown checks {sorted(bad)}")
    return evals.run(frozenset(body.disable))


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


if (STATIC / "assets").is_dir():
    app.mount("/assets", StaticFiles(directory=STATIC / "assets"), name="assets")
