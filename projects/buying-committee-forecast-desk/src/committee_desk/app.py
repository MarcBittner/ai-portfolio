from datetime import date, timedelta
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import data, engine

STATIC = Path(__file__).parent / "static"

app = FastAPI(title="Buying committee forecast desk")
app.mount("/static", StaticFiles(directory=STATIC), name="static")

Show = Literal["pain", "success_criteria", "test_passed", "budget", "security", "paper"]


class Touch(BaseModel):
    date: date
    person: str
    kind: str = Field(max_length=40)
    note: str = Field(default="", max_length=300)
    shows: list[Show] = []


class Extra(BaseModel):
    """Activity the visitor added. It travels with each request, so visitors never see each other's."""

    touches: dict[str, list[Touch]] = {}


def _deals(extra: Extra):
    known = {a["id"]: a for a in data.ACCOUNTS}
    for account_id, touches in extra.touches.items():
        if account_id not in known:
            raise HTTPException(404, "unknown account")
        if len(touches) > 50:
            raise HTTPException(422, "too many activities for one account")
        ids = {p["id"] for p in known[account_id]["people"]}
        for t in touches:
            if t.person not in ids:
                raise HTTPException(422, "that person is not on this account")
            if not data.AS_OF - timedelta(days=365) <= t.date <= data.AS_OF:
                raise HTTPException(422, f"date must be in the year up to {data.AS_OF.isoformat()}")
    return [
        engine.assess(a, [t.model_dump(mode="json") for t in extra.touches.get(a["id"], [])])
        for a in data.ACCOUNTS
    ]


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


@app.post("/api/desk")
def desk(extra: Extra):
    deals = _deals(extra)
    return {"as_of": data.AS_OF.isoformat(), "summary": engine.summary(deals), "deals": deals,
            "shows": engine.SHOWS}


@app.get("/api/prospects")
def prospects():
    return engine.rank_prospects(data.PROSPECTS)
