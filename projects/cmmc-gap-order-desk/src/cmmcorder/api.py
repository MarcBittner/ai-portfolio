from datetime import date, timedelta
from pathlib import Path
from typing import Literal

from fastapi import FastAPI
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel, ConfigDict, Field

from . import company, rules
from .cyber_essentials import AREA_OF, AREAS

app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
STATIC = Path(__file__).parent / "static"


class Ask(BaseModel):
    model_config = ConfigDict(extra="forbid")
    open: dict[str, Literal["no", "partial"]] = Field(max_length=rules.TOTAL)
    hours: dict[str, int] = Field(default_factory=dict, max_length=rules.TOTAL)
    contract: date = Field(ge=date(2025, 1, 1), le=date(2035, 12, 31))
    week: int = Field(ge=1, le=80)


@app.middleware("http")
async def headers(request, call_next):
    if int(request.headers.get("content-length") or 0) > 20_000:
        return JSONResponse({"error": "Request too large."}, 413)
    response = await call_next(request)
    response.headers["Cache-Control"] = "no-store"
    response.headers["X-Content-Type-Options"] = "nosniff"
    return response


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/api/start")
def start():
    return {
        "requirements": [
            {**r, "ce": AREA_OF.get(r["id"]), "two_level": r["id"] in rules.TWO_LEVEL} for r in rules.REQS
        ],
        "areas": list(AREAS),
        "open": company.OPEN,
        "hours": company.HOURS,
        "week": company.WEEK_HOURS,
        "contract": (date.today() + timedelta(days=company.CONTRACT_DAYS)).isoformat(),
    }


@app.post("/api/plan")
def plan(ask: Ask):
    unknown = [k for k in [*ask.open, *ask.hours] if k not in rules.BY_ID]
    bad = [k for k, s in ask.open.items() if s == "partial" and k not in rules.TWO_LEVEL]
    if unknown or bad or any(not 1 <= h <= 999 for h in ask.hours.values()):
        return JSONResponse({"error": "A requirement number or an hour figure is not valid. Hours run from 1 to 999."}, 422)
    return rules.plan(ask.open, company.HOURS | ask.hours, ask.contract, ask.week, date.today())


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")
