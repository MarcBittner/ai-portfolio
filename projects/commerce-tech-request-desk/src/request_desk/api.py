from __future__ import annotations

from datetime import date
from pathlib import Path
from typing import Any, Literal

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from .scoring import AREAS, plan
from .store import Store

app = FastAPI(title="commerce-tech-request-desk", version="0.1.0")
STATIC = Path(__file__).parent / "static"
STORE = Store()
MAX_REQUESTS = 60


class RequestIn(BaseModel):
    title: str = Field(min_length=3, max_length=120)
    area: Literal["storefront", "subscriptions", "customer-service", "fulfillment", "finance", "it-security"]
    requester: str = Field(default="Anonymous", max_length=40)
    kind: Literal["bug", "feature", "question"] = "feature"
    revenue_at_risk_month: int = Field(default=0, ge=0, le=10_000_000)
    savings_month: int = Field(default=0, ge=0, le=10_000_000)
    customers_affected: int = Field(default=0, ge=0, le=10_000_000)
    effort_days: int = Field(default=5, ge=1, le=365)
    compliance: bool = False
    outage_risk: bool = False
    repeatable: bool = False
    human_judgment: Literal["low", "medium", "high"] = "low"


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/api/areas")
def areas() -> list[str]:
    return list(AREAS)


@app.get("/api/requests")
def list_requests() -> list[dict[str, Any]]:
    return STORE.all()


@app.get("/api/requests/{rid}")
def one_request(rid: int) -> dict[str, Any]:
    r = STORE.get(rid)
    if r is None:
        raise HTTPException(404, "no such request")
    return r


@app.post("/api/requests", status_code=201)
def create_request(req: RequestIn) -> dict[str, Any]:
    if len(STORE.all()) >= MAX_REQUESTS:
        raise HTTPException(429, "demo is full; press Reset")
    return STORE.add(req.model_dump())


@app.post("/api/reset")
def reset() -> dict[str, str]:
    STORE.reset()
    return {"status": "reset"}


@app.get("/api/plan")
def make_plan(capacity_days: int = 60) -> dict[str, Any]:
    if not 5 <= capacity_days <= 400:
        raise HTTPException(400, "capacity_days must be 5 to 400")
    return plan(STORE.all(), capacity_days, date.today())


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")
