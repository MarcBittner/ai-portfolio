"""HTTP layer. Nothing a visitor sends is kept: every request carries its own files."""

import time
from functools import lru_cache
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import model, planner, record, replay

HERE = Path(__file__).parent
BUDGET_SECONDS = 8.0
MAX_BODY = 800_000

app = FastAPI(title="SIEM ingest cut planner")
app.mount("/static", StaticFiles(directory=HERE / "static"), name="static")


@lru_cache(maxsize=1)
def sample():
    return {k: (HERE / "sample" / f"{k}.yml").read_text(encoding="utf-8") for k in ("rules", "sources", "cuts")}


@lru_cache(maxsize=4)
def _load(rules, sources, cuts):
    return model.load(rules, sources, cuts)


class Files(BaseModel):
    rules: str | None = Field(None, max_length=model.MAX_TEXT)
    sources: str | None = Field(None, max_length=model.MAX_TEXT)
    cuts: str | None = Field(None, max_length=model.MAX_TEXT)
    selected: list[str] | None = Field(None, max_length=model.MAX_CUTS)
    tier: int | None = None
    growth_pct: float | None = Field(None, ge=0, le=200)


def _refuse(message, code=422):
    return JSONResponse({"error": message}, status_code=code)


@app.exception_handler(model.InputError)
async def bad_input(_, exc):
    return _refuse(str(exc))


@app.exception_handler(replay.TooLarge)
async def too_large(_, exc):
    return _refuse(str(exc))


@app.exception_handler(RequestValidationError)
async def bad_request(_, exc):
    first = exc.errors()[0]
    return _refuse(f"{'.'.join(str(p) for p in first['loc'][1:]) or 'request'}: {first['msg']}")


@app.middleware("http")
async def limit_body(request: Request, call_next):
    if request.method == "POST":
        size = request.headers.get("content-length", "")
        if not size.isdigit() or int(size) > MAX_BODY:
            return _refuse("request body missing a length or larger than 800 KB", 413)
    return await call_next(request)


def _prepare(req):
    replay.DEADLINE.set(time.monotonic() + BUDGET_SECONDS)
    files = {k: getattr(req, k) if getattr(req, k) is not None else v for k, v in sample().items()}
    ws = _load(files["rules"], files["sources"], files["cuts"])
    tier = req.tier if req.tier is not None else ws.contract["budget_tier"]
    if tier not in ws.contract["tiers"]:
        raise model.InputError(f"tier {tier} is not in the contract tiers")
    growth = req.growth_pct if req.growth_pct is not None else ws.contract["growth_pct"]
    selected = req.selected if req.selected is not None else ws.proposed
    unknown = [s for s in selected if s not in {c["id"] for c in ws.cuts}]
    if unknown:
        raise model.InputError(f"unknown cut id '{unknown[0][:40]}'")
    return ws, tier, growth, selected


def _answer(ws, tier, growth, result):
    target = tier / (1 + growth / 100)
    return {
        "tier": tier, "growth_pct": growth, "target_gb": round(target, 1),
        "renews_in_days": ws.contract["renews_in_days"], "current_tier": ws.contract["current_tier"],
        "tiers": [{"gb": t, "usd": p} for t, p in ws.contract["tiers"].items()],
        "result": result, "verdict": record.verdict(result, target),
        "money": record.money(ws, result, tier),
        "smallest_tier": record.smallest_tier(ws, result["gb_per_day"], growth),
    }


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/")
def index():
    return FileResponse(HERE / "static" / "index.html")


@app.get("/api/sample")
def get_sample():
    return sample()


@app.post("/api/review")
def review(req: Files):
    ws, tier, growth, selected = _prepare(req)
    out = _answer(ws, tier, growth, replay.evaluate(ws, selected))
    out["cuts"] = [record.card(ws, c) for c in ws.cuts]
    return out


@app.post("/api/plan")
def make_plan(req: Files):
    ws, tier, growth, _ = _prepare(req)
    result = planner.plan(ws, tier / (1 + growth / 100))
    out = _answer(ws, tier, growth, result)
    lowest = result["lowest_without_loss"]
    out["plan"] = {"met": result["met"], "lowest_gb_without_loss": lowest,
                   "lowest_tier_without_loss": record.smallest_tier(ws, lowest, growth)}
    out["cuts"] = [record.card(ws, c) for c in ws.cuts]
    return out


@app.post("/api/record")
def change_record(req: Files):
    ws, tier, growth, selected = _prepare(req)
    result = replay.evaluate(ws, selected)
    return {"record": record.build(ws, result, tier, growth), "config": record.config(ws, result)}

