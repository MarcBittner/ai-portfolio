from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import FileResponse, PlainTextResponse
from pydantic import BaseModel, Field

from . import own
from .data import QUARTER, accounts
from .play import play
from .score import flags, forecast, plan, score

app = FastAPI(title="smb-territory-week-desk", version="0.1.0")
STATIC = Path(__file__).parent / "static"


class OwnReq(BaseModel):
    csv: str = Field(max_length=60_000)
    hours: int = Field(ge=1, le=60)


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.get("/", include_in_schema=False)
def page() -> FileResponse:
    return FileResponse(STATIC / "index.html")


@app.get("/api/plan")
def week(hours: int = Query(20, ge=1, le=60)) -> dict:
    return plan(list(accounts()), hours)


@app.get("/api/account/{account_id}")
def account(account_id: str) -> dict:
    a = next((a for a in accounts() if a["id"] == account_id), None)
    if not a:
        raise HTTPException(404, "no such account")
    s = score(a)
    return {**s, "play": play(s)}


@app.get("/api/forecast")
def quarter(clean_only: bool = False) -> dict:
    return forecast(list(accounts()), QUARTER, clean_only)


@app.get("/api/sample", response_class=PlainTextResponse)
def sample() -> str:
    return own.SAMPLE


@app.post("/api/own")
def mine(req: OwnReq) -> dict:
    try:
        rows = own.read(req.csv)
    except ValueError as e:
        raise HTTPException(422, str(e)) from None
    out = plan(rows, req.hours)
    out["flagged"] = [{"account": a["account"], "flags": f} for a in rows if a["stage"] != "Prospect" and (f := flags(a))]
    return out
