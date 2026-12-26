import json
import os
from dataclasses import asdict, replace
from datetime import date
from pathlib import Path
from typing import Annotated, Literal

from fastapi import FastAPI, HTTPException, Request
from fastapi import Path as PathParam
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import ai, billing, db, language, policy
from .policy import Handoff, Reading

app = FastAPI(title="Renewal reply negotiator")
WEB = Path(os.environ.get("WEB_DIST", Path(__file__).parents[2] / "web" / "dist"))

AccountId = Annotated[int, PathParam(ge=1, le=1_000_000)]

ANSWERS = {
    "en": ("That works for us. Please go ahead.", "Thanks, but this is still too expensive for us."),
    "de": ("Einverstanden, bitte so verlängern.", "Danke, aber das ist uns immer noch zu teuer."),
}


class Send(BaseModel):
    offer_id: int
    text: str = Field(min_length=1, max_length=2000)


class Mail(BaseModel):
    text: str = Field(min_length=1, max_length=600, pattern=r"\S")


class Approval(BaseModel):
    discount_percent: float = Field(ge=0, le=60, allow_inf_nan=False)
    years: Literal[1, 2]


@app.exception_handler(RequestValidationError)
def wrong_input(_request, _error) -> JSONResponse:
    return JSONResponse({"detail": "Not accepted. The entry is empty, too long or not a valid value."}, 422)


def row(c, account_id: int) -> dict:
    a = c.execute("SELECT * FROM accounts WHERE id = ?", (account_id,)).fetchone()
    if not a:
        raise HTTPException(404, "No such account")
    return dict(a) | {"renews_on": date.fromisoformat(a["renews_on"])}


def offer_row(c, account_id: int, state: str):
    return c.execute("SELECT * FROM offers WHERE account_id = ? AND state = ? ORDER BY id DESC LIMIT 1",
                     (account_id, state)).fetchone()


def last_mail(c, account_id: int):
    return c.execute("SELECT * FROM messages WHERE account_id = ? ORDER BY id DESC LIMIT 1", (account_id,)).fetchone()


def view(c, account_id: int) -> dict:
    a = row(c, account_id)
    sent, draft = offer_row(c, account_id, "sent"), offer_row(c, account_id, "draft")
    steps = []
    for i, s in enumerate(policy.STEPS):
        unit = policy.unit_price(a, i, s.max_bp)
        steps.append({"name": s.name, "condition": s.condition, "unit_cents": unit,
                      "under_floor": unit < a["floor_cents"]})
    out = {k: a[k] for k in ("id", "name", "contact", "lang", "seats", "active_seats", "unit_cents", "floor_cents",
                             "renews_on", "status", "person_reason")}
    return out | {
        "person_price": bool(a["person_price"]),
        "days_left": (a["renews_on"] - date.today()).days,
        "contract_cents": a["seats"] * a["unit_cents"],
        "reading": json.loads(a["reading"]) if a["reading"] else None,
        "messages": [dict(m) for m in c.execute(
            "SELECT id, sender, body, sent_on FROM messages WHERE account_id = ? ORDER BY id", (account_id,))],
        "steps": steps,
        "on_table": {"id": sent["id"]} | asdict(db.load(sent["terms"])),
        "draft": draft and {"id": draft["id"], "text": draft["text"], "source": draft["source"], "note": draft["note"]}
        | asdict(db.load(draft["terms"])),
        "billing_orders": [dict(o) for o in c.execute(
            "SELECT order_key, seats, years, total_cents FROM billing_orders WHERE account_id = ?", (account_id,))]}


def receive(c, a: dict, text: str) -> None:
    c.execute("INSERT INTO messages (account_id, sender, body, sent_on) VALUES (?,'customer',?,?)",
              (a["id"], text, date.today().isoformat()))
    c.execute("UPDATE offers SET state = 'dropped' WHERE account_id = ? AND state = 'draft'", (a["id"],))
    c.execute("UPDATE accounts SET status = ?, reading = NULL WHERE id = ?",
              ("agreed" if language.accepts(text, a["contact"]) else "waiting", a["id"]))


def store_draft(c, account_id: int, offer: policy.Offer, written: tuple[str, str, str]) -> None:
    c.execute("INSERT INTO offers (account_id, state, terms, text, source, note) VALUES (?,'draft',?,?,?,?)",
              (account_id, db.dump(offer), *written))
    c.execute("UPDATE accounts SET status = 'drafted' WHERE id = ?", (account_id,))


def unchanged(c, account_id: int, mail_id: int, status: str) -> None:
    if last_mail(c, account_id)["id"] != mail_id or row(c, account_id)["status"] != status:
        raise HTTPException(409, "This thread changed while the reply was being written. Look at it again.")


def visitor(request: Request) -> str:
    return request.headers.get("x-forwarded-for", "").split(",")[0]


@app.get("/health")
def health() -> dict:
    with db.connect() as c:
        c.execute("SELECT 1 FROM accounts LIMIT 1").fetchone()
    return {"status": "ok"}


@app.get("/api/desk")
def desk() -> dict:
    db.refresh()
    with db.connect() as c:
        accounts = [view(c, r["id"]) for r in c.execute("SELECT id FROM accounts ORDER BY id").fetchall()]
    renewed = [a for a in accounts if a["status"] == "renewed"]
    return {"accounts": accounts,
            "totals": {"up_for_renewal_cents": sum(a["contract_cents"] for a in accounts),
                       "renewed_cents": sum(a["billing_orders"][0]["total_cents"] for a in renewed),
                       "renewed": len(renewed)}}


@app.get("/api/accounts/{account_id}")
def account(account_id: AccountId) -> dict:
    with db.connect() as c:
        return view(c, account_id)


@app.post("/api/accounts/{account_id}/draft")
def draft(account_id: AccountId, request: Request) -> dict:
    with db.connect() as c:
        a = row(c, account_id)
        if a["status"] == "drafted":
            return view(c, account_id)
        if a["status"] != "waiting":
            raise HTTPException(409, "There is no customer email waiting for an answer here")
        mail, current = last_mail(c, account_id), db.load(offer_row(c, account_id, "sent")["terms"])

    # No transaction is open while the model works; `unchanged` catches whatever happened meanwhile.
    reading, source, note = ai.read_reply(mail["body"], visitor(request))
    offer = handoff = written = None
    try:
        offer = policy.next_offer(a, reading, current, date.today())
        # A model that was silent a moment ago is not asked again: the reader would wait twice for nothing.
        again = None if note in (ai.NOT_CONNECTED, ai.NO_ANSWER) else ai.gateway
        written = ai.write_reply(offer, a["contact"], a["lang"], visitor(request), again)
    except Handoff as h:
        handoff = h

    with db.connect() as c:
        unchanged(c, account_id, mail["id"], "waiting")
        c.execute("UPDATE accounts SET reading = ? WHERE id = ?",
                  (json.dumps(asdict(reading) | {"source": source, "note": note}), account_id))
        if handoff:
            c.execute("UPDATE accounts SET status = 'person', person_reason = ?, person_price = ? WHERE id = ?",
                      (str(handoff), handoff.price, account_id))
        else:
            store_draft(c, account_id, offer, written)
        return view(c, account_id)


@app.post("/api/accounts/{account_id}/send")
def send(account_id: AccountId, body: Send) -> dict:
    with db.connect() as c:
        a, d = row(c, account_id), offer_row(c, account_id, "draft")
        if not d or d["id"] != body.offer_id:
            raise HTTPException(409, "This draft is out of date. The thread has moved on.")
        offer = db.load(d["terms"])
        wrong = language.problems(body.text, offer, a["lang"])
        if wrong:
            raise HTTPException(422, {"message": "Not sent. The email promises something outside the offer, or leaves "
                                      "a term out.", "problems": wrong})
        c.execute("UPDATE offers SET state = 'sent', text = ? WHERE id = ?", (body.text, d["id"]))
        c.execute("INSERT INTO messages (account_id, sender, body, sent_on) VALUES (?,'agent',?,?)",
                  (account_id, body.text, date.today().isoformat()))
        receive(c, a, ANSWERS[a["lang"]][0 if offer.total_cents <= a["budget_cents"] else 1])
        return view(c, account_id)


@app.post("/api/accounts/{account_id}/customer")
def customer(account_id: AccountId, body: Mail) -> dict:
    with db.connect() as c:
        a = row(c, account_id)
        if a["status"] not in ("waiting", "drafted"):
            raise HTTPException(409, "This renewal is no longer being negotiated by the agent")
        receive(c, a, body.text)
        return view(c, account_id)


@app.post("/api/accounts/{account_id}/approve")
def approve(account_id: AccountId, body: Approval, request: Request) -> dict:
    with db.connect() as c:
        a = row(c, account_id)
        if a["status"] != "person" or not a["person_price"]:
            raise HTTPException(409, "No price decision is waiting here")
        mail, current = last_mail(c, account_id), db.load(offer_row(c, account_id, "sent")["terms"])
    saved = json.loads(a["reading"])
    seats, _ = policy.seats_for(a, Reading(seats=saved["seats"]), current)
    try:
        offer = policy.one_off(a, round(body.discount_percent * 100), body.years, replace(current, seats=seats),
                               date.today())
    except ValueError as err:
        raise HTTPException(422, str(err)) from err
    written = ai.write_reply(offer, a["contact"], a["lang"], visitor(request))
    with db.connect() as c:
        unchanged(c, account_id, mail["id"], "person")
        store_draft(c, account_id, offer, written)
        return view(c, account_id)


def order_for(c, a: dict) -> dict:
    offer = db.load(offer_row(c, a["id"], "sent")["terms"])
    # One key per renewal, not per attempt, so billing can recognise a repeat.
    return {"key": f"renewal-{a['id']}-{a['renews_on']}", "account_id": a["id"], "seats": offer.seats,
            "years": offer.years, "total_cents": offer.total_cents}


def set_status(account_id: int, old: str, new: str) -> dict:
    with db.connect() as c:
        c.execute("UPDATE accounts SET status = ? WHERE id = ? AND status = ?", (new, account_id, old))
        return view(c, account_id)


@app.post("/api/accounts/{account_id}/billing")
def write_billing(account_id: AccountId) -> dict:
    with db.connect() as c:
        a = row(c, account_id)
        if a["status"] == "billing_unknown":
            raise HTTPException(409, "The last write has no answer yet. Check billing before writing again.")
        if a["status"] != "agreed":
            raise HTTPException(409, "Only an agreed renewal can be written to billing")
        order = order_for(c, a)
        # Saved before the call: a crash during the call leaves the renewal in doubt, never silently unwritten.
        c.execute("UPDATE accounts SET status = 'billing_unknown' WHERE id = ?", (account_id,))
    try:
        billing.create(**order)
    except billing.Timeout as err:
        raise HTTPException(424, "Billing did not answer in time. The order may or may not be saved.") from err
    except billing.Conflict as err:
        raise HTTPException(409, "Billing holds a different order for this renewal. A person has to look.") from err
    return set_status(account_id, "billing_unknown", "renewed")


@app.post("/api/accounts/{account_id}/billing/check")
def check_billing(account_id: AccountId) -> dict:
    with db.connect() as c:
        a = row(c, account_id)
        if a["status"] != "billing_unknown":
            raise HTTPException(409, "Nothing is in doubt for this renewal")
        order = order_for(c, a)
    saved = billing.find(order["key"])
    if saved and saved != {"order_key": order["key"], **{k: v for k, v in order.items() if k != "key"}}:
        raise HTTPException(409, "Billing holds a different order for this renewal. A person has to look.")
    return set_status(account_id, "billing_unknown", "renewed" if saved else "agreed")


@app.post("/api/reset")
def reset() -> dict:
    db.reset()
    return {"status": "reset"}


if WEB.is_dir():
    app.mount("/", StaticFiles(directory=WEB, html=True), name="web")
