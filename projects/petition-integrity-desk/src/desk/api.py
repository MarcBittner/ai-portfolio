import secrets
from collections import OrderedDict
from datetime import date
from pathlib import Path
from typing import Annotated

from fastapi import Cookie, Depends, FastAPI, HTTPException, Response
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field, field_validator

from .engine import REASONS, Desk, Signer, launch_night

MAX_VISITORS = 200
app = FastAPI(title="Petition integrity desk")
desks: OrderedDict[str, Desk] = OrderedDict()


def desk(response: Response, visitor: str | None = Cookie(default=None)) -> Desk:
    if visitor not in desks:
        visitor = secrets.token_urlsafe(16)
        desks[visitor] = Desk()
        response.set_cookie("visitor", visitor, httponly=True, samesite="lax")
        while len(desks) > MAX_VISITORS:
            desks.popitem(last=False)
    desks.move_to_end(visitor)
    return desks[visitor]


Own = Annotated[Desk, Depends(desk)]


class Signature(BaseModel):
    name: str = Field(min_length=3, max_length=80)
    birth_date: date
    street: str = Field(min_length=3, max_length=120)
    state: str = Field(pattern="^[A-Z]{2}$")
    email: str = Field(pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$", max_length=120)
    citizen: bool
    device: str = Field(min_length=3, max_length=64)
    form_seconds: float = Field(ge=0, le=86400)

    @field_validator("birth_date")
    @classmethod
    def plausible(cls, v: date) -> date:
        if not date(1900, 1, 1) <= v <= date(2028, 11, 7):
            raise ValueError("birth date out of range")
        return v


class Vendor(BaseModel):
    up: bool


class Decision(BaseModel):
    approve: bool


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/")
def index():
    return FileResponse(Path(__file__).parent / "static" / "index.html")


@app.get("/api/summary")
def summary(d: Own):
    return d.summary()


@app.post("/api/sign")
def sign(body: Signature, d: Own):
    signer = Signer(**{**body.model_dump(), "birth_date": body.birth_date.isoformat()})
    try:
        return d.sign(signer)
    except OverflowError as e:
        raise HTTPException(409, str(e)) from e


@app.post("/api/launch-night")
def attack(d: Own):
    try:
        result = launch_night(d)
    except OverflowError as e:
        raise HTTPException(409, str(e)) from e
    return result | d.summary()


@app.post("/api/review/{receipt}")
def review(receipt: str, body: Decision, d: Own):
    try:
        return d.review(receipt, body.approve)
    except KeyError as e:
        raise HTTPException(404, e.args[0]) from e
    except ValueError as e:
        raise HTTPException(409, str(e)) from e


@app.get("/api/receipt/{receipt}")
def receipt_lookup(receipt: str, d: Own):
    entry = d.current().get(receipt.strip().upper())
    if not entry:
        raise HTTPException(404, "No signature has that receipt code.")
    return {"receipt": entry["receipt"], "outcome": entry["outcome"], "why": REASONS[entry["reason"]], "entry": entry["number"]}


@app.get("/api/ledger")
def ledger(d: Own):
    return d.entries


@app.get("/api/verify")
def verify(d: Own):
    return d.verify()


@app.post("/api/tamper")
def tamper(d: Own):
    try:
        return {"altered_entry": d.tamper()}
    except ValueError as e:
        raise HTTPException(409, str(e)) from e


@app.post("/api/restore")
def restore(d: Own):
    d.restore()
    return d.verify()


@app.post("/api/vendor")
def vendor(body: Vendor, d: Own):
    d.vendor_up = body.up
    return d.summary()


@app.post("/api/reset")
def reset(d: Own):
    d.__init__(d.state)
    return d.summary()
