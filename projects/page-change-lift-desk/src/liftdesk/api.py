from __future__ import annotations

from contextlib import asynccontextmanager
from functools import lru_cache
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, PlainTextResponse
from pydantic import BaseModel, Field

from . import checks, estimator, method, own
from .data import TYPES, world


@asynccontextmanager
async def lifespan(_: FastAPI):
    results()
    yield


app = FastAPI(title="page-change-lift-desk", version="0.1.0", lifespan=lifespan)
STATIC = Path(__file__).parent / "static"
Kind = Literal["title_rewrite", "internal_links", "faq_block", "page_speed", "translation_refresh"]


@lru_cache(maxsize=1)
def results() -> dict[str, dict]:
    w = world()
    return {c["id"]: method.measure(w["series"], c["pages"], c["week"], w["pool"]) for c in w["changes"]}


def measured() -> list[dict]:
    out = results()
    return [
        {"id": c["id"], "type": c["type"], "week": c["week"], **{k: out[c["id"]][k] for k in ("log_effect", "log_se", "provisional")}}
        for c in world()["changes"]
        if out[c["id"]]["status"] == "ok"
    ]


def _settled() -> list[dict]:
    return [m for m in measured() if not m["provisional"]]


class Action(BaseModel):
    name: str = Field(min_length=1, max_length=60)
    type: Kind
    clicks_per_week: int = Field(ge=0, le=10_000_000)
    cost: float = Field(ge=1, le=10_000_000, allow_inf_nan=False)


class RankReq(BaseModel):
    actions: list[Action] = Field(min_length=1, max_length=20)
    value_per_click: float = Field(ge=0, le=1000, allow_inf_nan=False)


class OwnReq(BaseModel):
    csv: str = Field(max_length=400_000)
    change_week: int = Field(ge=0, le=own.MAX_WEEKS)


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.get("/api/start")
def start() -> dict:
    w = world()
    return {
        "types": {k: v[0] for k, v in TYPES.items()},
        "changes": [{"id": c["id"], "type": c["type"], "week": c["week"], "pages": len(c["pages"])} for c in w["changes"]],
        "checks": checks.data_checks(w["series"], method.MIN_CLICKS),
    }


@app.get("/api/measure/{change_id}")
def measure(change_id: str) -> dict:
    out = results().get(change_id)
    if out is None:
        raise HTTPException(404, "change_id: unknown")
    truth = next(c["truth"] for c in world()["changes"] if c["id"] == change_id)
    return {**out, "truth_pct": round(100 * truth, 1)}


@app.get("/api/history")
def history() -> dict:
    by_type = []
    for kind in TYPES:
        p = estimator.predict(_settled(), kind)
        runs = [m for m in _settled() if m["type"] == kind]
        ahead = p and {f"{k}_pct": round(100 * p[k], 1) for k in ("gain", "low", "high")}
        by_type.append({
            "type": kind,
            "runs": [{"id": m["id"], **{k: results()[m["id"]][k] for k in ("effect_pct", "low_pct", "high_pct")}} for m in runs],
            "next": ahead,
        })
    return {"types": by_type, "backtest": estimator.backtest(measured(), method.POST_MAX)}


@app.post("/api/rank")
def rank(req: RankReq) -> dict:
    rows = estimator.rank(_settled(), [a.model_dump() for a in req.actions], req.value_per_click)
    return {"rows": rows, "horizon_weeks": estimator.HORIZON_WEEKS}


@app.post("/api/own")
def own_data(req: OwnReq) -> dict:
    try:
        series, changed, pool = own.parse(req.csv)
    except ValueError as e:
        raise HTTPException(422, str(e)) from None
    if not changed:
        raise HTTPException(422, "csv: no page has changed = 1")
    return method.measure(series, changed, req.change_week - own.first_week(req.csv), pool)


@app.get("/api/sample", response_class=PlainTextResponse)
def sample() -> PlainTextResponse:
    w = world()
    change = next(c for c in w["changes"] if c["id"] == "r06")
    lines = ["page,week,clicks,changed"]
    for page in change["pages"] + w["pool"]:
        flag = int(page in change["pages"])
        span = range(change["week"] - 16, change["week"] + 12)
        clicks = w["series"][page]
        lines += [f"{page},{n},{clicks[n]},{flag}" for n in span if clicks[n] is not None]
    return PlainTextResponse("\n".join(lines) + "\n", headers={"Cache-Control": "no-store"})


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")
