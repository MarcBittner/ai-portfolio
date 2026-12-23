import os
from pathlib import Path
from typing import Literal

import psycopg
from fastapi import FastAPI, HTTPException, Request
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import agent, db, evals, tools

app = FastAPI(title="Royalty answer desk")
WEB = Path(os.environ.get("WEB_DIST", Path(__file__).parents[2] / "web" / "dist"))


class Ask(BaseModel):
    question: str = Field(min_length=3, max_length=300)
    context: dict[str, str | None] = {}


class Payment(BaseModel):
    artist_id: int
    period: str


class Decision(BaseModel):
    approve: bool
    reviewer: str = Field(min_length=2, max_length=60)


class Check(BaseModel):
    change: Literal["current", "exact_words", "no_reserve"]


@app.get("/health")
def health() -> dict:
    with db.connect() as c:
        c.execute("SELECT 1")
    return {"status": "ok"}


@app.get("/api/desk")
def desk() -> dict:
    with db.connect() as c:
        roster = []
        for a in tools.roster(c):
            q = tools.ledger(c, a)[db.PERIODS[-1]]
            roster.append({"id": a["id"], "name": a["name"], "term_ends": a["term_ends"], "hold": a["hold_reason"],
                           "gross": q["gross"], "payable": q["payable"], "unrecouped": q["unrecouped_after"]})
        approvals = c.execute("SELECT p.id, a.name, p.period, p.amount::float AS amount, p.status FROM approvals p "
                              "JOIN artists a ON a.id = p.artist_id ORDER BY p.id DESC").fetchall()
        audit = c.execute("SELECT at, actor, event FROM audit ORDER BY id DESC LIMIT 20").fetchall()
        stats = c.execute("SELECT count(*) AS asked, count(*) FILTER (WHERE outcome = 'refused') AS refused, "
                          "count(*) FILTER (WHERE outcome = 'draft rejected') AS rejected, "
                          "COALESCE(percentile_cont(0.5) WITHIN GROUP (ORDER BY ms), 0)::int AS median_ms "
                          "FROM runs").fetchone()
    return {"period": db.PERIODS[-1], "roster": roster, "approvals": approvals, "audit": audit, "stats": stats}


@app.post("/api/ask")
def ask(body: Ask, request: Request) -> dict:
    with db.connect() as c:
        visitor = request.headers.get("x-forwarded-for", request.client.host if request.client else "")
        result = agent.answer(c, body.question, body.context, visitor=visitor.split(",")[0])
        c.execute("INSERT INTO runs (outcome, ms) VALUES (%s, %s)", (result["outcome"], result["ms"]))
    return result


@app.post("/api/approvals", status_code=201)
def request_payment(body: Payment) -> dict:
    with db.connect() as c:
        artist = next((a for a in tools.roster(c) if a["id"] == body.artist_id), None)
        if not artist or body.period not in db.PERIODS:
            raise HTTPException(404, "No such artist or period")
        if artist["hold_reason"]:
            raise HTTPException(409, f"Payment is on hold. {artist['hold_reason']}")
        amount = tools.ledger(c, artist)[body.period]["payable"]
        if amount <= 0:
            raise HTTPException(409, "Nothing is payable: the advance is not yet recouped")
        try:
            row = c.execute("INSERT INTO approvals (artist_id, period, amount) VALUES (%s,%s,%s) RETURNING id",
                            (body.artist_id, body.period, amount)).fetchone()
        except psycopg.errors.UniqueViolation:
            raise HTTPException(409, "That payment has already been sent for approval") from None
        c.execute("INSERT INTO audit (actor, event) VALUES ('Desk agent', %s)",
                  (f"Proposed {agent.money(amount)} to {artist['name']} for {body.period}",))
    return {"id": row["id"], "amount": amount}


@app.post("/api/approvals/{approval_id}/decide")
def decide(approval_id: int, body: Decision) -> dict:
    status = "approved" if body.approve else "rejected"
    with db.connect() as c:
        row = c.execute("UPDATE approvals SET status = %s WHERE id = %s AND status = 'waiting' RETURNING id",
                        (status, approval_id)).fetchone()
        if not row:
            raise HTTPException(409, "That payment is not waiting for a decision")
        c.execute("INSERT INTO audit (actor, event) VALUES (%s, %s)",
                  (body.reviewer.strip(), f"{status.title()} payment request {approval_id}"))
    return {"status": status}


@app.post("/api/release-check")
def release_check(body: Check) -> dict:
    with db.connect() as c:
        return evals.run(c, body.change)


@app.post("/api/reset")
def reset() -> dict:
    db.reset()
    return {"status": "reset"}


if WEB.is_dir():
    app.mount("/", StaticFiles(directory=WEB, html=True))
