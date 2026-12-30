from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import HTMLResponse
from pydantic import BaseModel, ConfigDict, Field

from . import deal
from .data import DELIVERED, GAME, MECHANICS, STAGES, TODAY

app = FastAPI(title="Platform deal desk", docs_url=None, redoc_url=None)
PAGE = Path(__file__).parent / "static" / "index.html"


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)


class Terms(Strict):
    fee: float = Field(ge=0, le=1e8)
    rewards_cost: float = Field(ge=0, le=1e8)
    media: float = Field(ge=0, le=1e8)
    impressions: float = Field(ge=1, le=1e10)
    ctr_pct: float = Field(ge=0, le=100)
    install_pct: float = Field(ge=0, le=100)
    incremental_pct: float = Field(ge=0, le=100)
    d30_pct: float = Field(ge=0, le=100)
    target_cost: float = Field(gt=0, le=1e6)


class Offer(Strict):
    terms: Terms
    mechanics: list[str] = Field(max_length=len(MECHANICS))


class Delivered(Strict):
    impressions: float = Field(ge=0, le=1e10)
    ctr_pct: float = Field(ge=0, le=100)
    install_pct: float = Field(ge=0, le=100)
    d30_pct: float = Field(ge=0, le=100)


def _deal(deal_id):
    d = deal.get(deal_id)
    if d is None:
        raise HTTPException(404, "No such deal")
    return d


def _mechanics(names):
    unknown = [m for m in names if m not in MECHANICS]
    if unknown:
        raise HTTPException(422, f"mechanics: unknown value {unknown[0]!r}")
    return list(dict.fromkeys(names))


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/", response_class=HTMLResponse)
def index():
    return PAGE.read_text()


@app.get("/api/board")
def board():
    return {"today": TODAY.isoformat(), "game": GAME, "stages": STAGES,
            "mechanics": MECHANICS, "deals": deal.board()}


@app.post("/api/deals/{deal_id}/evaluate")
def evaluate(deal_id: str, offer: Offer):
    d = _deal(deal_id)
    return {**deal.value(offer.terms.model_dump()),
            "policy": deal.policy(d["platform"], _mechanics(offer.mechanics))}


@app.post("/api/deals/{deal_id}/brief")
def brief(deal_id: str, offer: Offer):
    d = _deal(deal_id)
    try:
        return {"text": deal.brief(d, offer.terms.model_dump(), _mechanics(offer.mechanics))}
    except ValueError as e:
        raise HTTPException(409, str(e)) from None


@app.post("/api/deals/{deal_id}/review")
def review(deal_id: str, delivered: Delivered):
    return deal.review(_deal(deal_id), delivered.model_dump())


@app.get("/api/delivered/{deal_id}")
def delivered(deal_id: str):
    if deal_id not in DELIVERED:
        raise HTTPException(404, "Nothing delivered yet")
    return DELIVERED[deal_id]
