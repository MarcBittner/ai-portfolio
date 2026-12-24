import logging
import os
import threading
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Annotated, Literal

import psycopg
from fastapi import Depends, FastAPI, Header, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from psycopg_pool import PoolTimeout
from pydantic import AfterValidator, BaseModel, Field, StringConstraints

from . import attacks, claims, db
from .bank import Bank

log = logging.getLogger("payonce")
ANSWER_WITHIN = 60  # seconds a claim may stay open before the recovery job asks the bank
MAX_CENTS = 100_000_000
LABELS = {"payer": "From", "payee": "To", "memo": "Memo", "amount_cents": "Amount", "presses": "Presses at once"}


def printable(text: str) -> str:
    if not text.isprintable():
        raise ValueError("use plain text without line breaks")
    return text


Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=60), AfterValidator(printable)]
Memo = Annotated[str, StringConstraints(strip_whitespace=True, max_length=80), AfterValidator(printable)]
Key = Annotated[str, Header(min_length=8, max_length=80, pattern=r"^[\w-]+$")]
Cents = Annotated[int, Field(gt=0, le=MAX_CENTS, strict=True)]


class NewCheck(BaseModel):
    payer: Name
    payee: Name
    amount_cents: Cents
    memo: Memo = ""


class Deposit(BaseModel):
    kind: Literal["instant", "ach"]
    bank: Literal["answers", "loses_answer", "loses_request", "refuses"] = "answers"


class Paper(BaseModel):
    amount_cents: Cents


class Attack(BaseModel):
    amount_cents: Cents = 125_000
    presses: int = Field(20, ge=2, le=40, strict=True)


@asynccontextmanager
async def lifespan(app: FastAPI):
    app.state.pool = db.open_pool()
    stop = threading.Event()

    def sweep():
        rounds = 0
        while not stop.wait(2):
            try:
                claims.recover_all(app.state.pool, Bank(app.state.pool), ANSWER_WITHIN)
                rounds += 1
                if rounds % 150 == 0:
                    db.tidy(app.state.pool)
            except Exception:
                log.exception("recovery round failed, the next one tries again")

    worker = threading.Thread(target=sweep, daemon=True)
    worker.start()
    yield
    stop.set()
    worker.join(5)
    app.state.pool.close()


app = FastAPI(title="Pay-once check lab", lifespan=lifespan)
one_at_a_time = threading.BoundedSemaphore(1)


def pool_of(request: Request):
    return request.app.state.pool


Pool = Annotated[object, Depends(pool_of)]


def the_check(check_id: str, pool: Pool) -> dict:
    check = claims.get_check(pool, check_id) if check_id.isprintable() else None
    if not check:
        raise HTTPException(404, "This check is gone. The demo deletes checks after a while")
    return check


Check = Annotated[dict, Depends(the_check)]


@app.exception_handler(claims.NotAllowed)
async def not_allowed(_: Request, e: claims.NotAllowed):
    return JSONResponse({"detail": f"{e}."}, 409)


@app.exception_handler(RequestValidationError)
async def invalid(_: Request, e: RequestValidationError):
    first = e.errors()[0]
    field = str(first["loc"][-1])
    if field == "amount_cents":
        text = "must be from $0.01 to $1,000,000.00"
    elif first["type"] == "string_too_short":
        text = "must not be empty"
    elif first["type"] == "string_too_long":
        text = f"must be {first['ctx']['max_length']} characters or fewer"
    else:
        text = first["msg"].removeprefix("Value error, ")
    return JSONResponse({"detail": f"{LABELS.get(field, field.replace('_', ' '))}: {text}."}, 422)


@app.exception_handler(PoolTimeout)
@app.exception_handler(psycopg.OperationalError)
async def no_database(_: Request, __: Exception):
    return JSONResponse({"detail": "The database is not answering. Try again in a moment."}, 424)


@app.get("/health")
def health(pool: Pool):
    with pool.connection() as c:
        c.execute("SELECT 1")
    return {"status": "ok"}


@app.get("/api/attacks")
def list_attacks(pool: Pool):
    return {
        "attacks": [{"id": k, "name": n, "what": w} for k, (n, w) in attacks.ATTACKS.items()],
        "index": attacks.the_index(pool),
    }


@app.post("/api/attacks/{name}")
def run_attack(name: str, body: Attack, pool: Pool):
    if name not in attacks.ATTACKS:
        raise HTTPException(404, "There is no such attack.")
    if not one_at_a_time.acquire(timeout=10):
        raise HTTPException(409, "Other visitors are running attacks. Try again in a moment.")
    try:
        return attacks.attack(pool, name, body.amount_cents, body.presses)
    finally:
        one_at_a_time.release()


@app.post("/api/checks")
def write(body: NewCheck, x_visitor: Key, idempotency_key: Key, pool: Pool):
    check = claims.write_check(pool, x_visitor, idempotency_key, body.payer, body.payee, body.amount_cents, body.memo)
    return claims.view(pool, Bank(pool), check)


@app.delete("/api/checks")
def forget(x_visitor: Key, pool: Pool):
    with pool.connection() as c, c.transaction():
        c.execute("DELETE FROM bank_transfers WHERE check_id IN (SELECT id FROM checks WHERE owner = %s)", (x_visitor,))
        gone = c.execute("DELETE FROM checks WHERE owner = %s", (x_visitor,)).rowcount
    return {"deleted": gone}


@app.get("/api/checks/{check_id}")
def show(check: Check, pool: Pool):
    return claims.view(pool, Bank(pool), check)


@app.post("/api/checks/{check_id}/deposit")
def deposit(check: Check, body: Deposit, pool: Pool):
    claims.deposit(pool, Bank(pool, body.bank), check, body.kind)
    return claims.view(pool, Bank(pool), check)


@app.post("/api/checks/{check_id}/recover")
def recover(check: Check, pool: Pool):
    claims.recover(pool, Bank(pool), check)
    return claims.view(pool, Bank(pool), check)


@app.post("/api/checks/{check_id}/void")
def void(check: Check, pool: Pool):
    claims.void(pool, check)
    return claims.view(pool, Bank(pool), check)


@app.post("/api/checks/{check_id}/paper")
def paper(check: Check, pool: Pool):
    claims.print_copy(pool, check)
    return claims.view(pool, Bank(pool), check)


@app.post("/api/checks/{check_id}/paper/cancel")
def cancel(check: Check, pool: Pool):
    claims.cancel_paper(pool, check)
    return claims.view(pool, Bank(pool), check)


@app.post("/api/checks/{check_id}/paper/present")
def present(check: Check, body: Paper, pool: Pool):
    claims.present_paper(pool, Bank(pool), check, body.amount_cents)
    return claims.view(pool, Bank(pool), check)


@app.post("/api/checks/{check_id}/returned")
def returned(check: Check, pool: Pool):
    claims.bank_returns(pool, Bank(pool), check)
    return claims.view(pool, Bank(pool), check)


dist = Path(os.environ.get("WEB_DIST", Path(__file__).parents[2] / "web" / "dist"))
if dist.is_dir():
    app.mount("/", StaticFiles(directory=dist, html=True), name="web")
