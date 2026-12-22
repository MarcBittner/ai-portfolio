import json
import os
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field, ValidationError

from .agents import investigate
from .ai import handover
from .ledger import Ledger
from .site import Site, load_sites

WEB = Path(os.environ.get("WEB_DIST", Path(__file__).parents[2] / "web" / "dist"))
SITES = load_sites()
LEDGER = Ledger()
app = FastAPI(title="Pump fault to work order")


class Review(BaseModel):
    decision: str
    title: str = Field("", max_length=200)
    reason: str = Field("", max_length=300)


class Outcome(BaseModel):
    found: bool


class Pack(BaseModel):
    text: str = Field(max_length=40_000)


def site_or_404(site_id: str) -> Site:
    if site_id not in SITES:
        raise HTTPException(404, "Unknown site")
    return SITES[site_id]


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "sites": len(SITES)}


@app.get("/api/sites")
def sites() -> list[dict]:
    return [{"id": s.id, "name": s.name, "shift": s.shift,
             "alarms": [{**a.model_dump(), "name": s.asset(a.asset).name} for a in s.alarms]} for s in SITES.values()]


@app.get("/api/sites/{site_id}/pack")
def pack(site_id: str) -> Site:
    return site_or_404(site_id)


@app.post("/api/sites/{site_id}/investigate/{asset}")
def run(site_id: str, asset: str, request: Request) -> dict:
    site = site_or_404(site_id)
    if asset not in {a.asset for a in site.alarms}:
        raise HTTPException(404, "No alarm on that pump")
    case = investigate(site, asset)
    visitor = request.headers.get("x-visitor-id", "")[:64]
    return {**case, "handover": handover(case, visitor), "work_order": LEDGER.draft(site, case)}


@app.post("/api/orders/{key}/review")
def review(key: str, body: Review) -> dict:
    return change(lambda: LEDGER.review(key, body.decision, body.title, body.reason))


@app.post("/api/orders/{key}/outcome")
def outcome(key: str, body: Outcome) -> dict:
    return change(lambda: LEDGER.outcome(key, body.found))


def change(action) -> dict:
    try:
        return action()
    except KeyError:
        raise HTTPException(404, "No such work order") from None
    except ValueError as e:
        raise HTTPException(409, str(e)) from None


@app.get("/api/sites/{site_id}/summary")
def summary(site_id: str) -> dict:
    return LEDGER.summary(site_or_404(site_id))


@app.post("/api/check-pack")
def check_pack(body: Pack) -> dict:
    """Validates a new plant's site pack. Nothing is stored."""
    try:
        site = Site(**json.loads(body.text))
    except ValidationError as e:
        return {"ok": False, "problems": [f"{'.'.join(map(str, x['loc'])) or 'pack'}: {x['msg']}"
                                          for x in e.errors()[:8]]}
    except (ValueError, TypeError) as e:
        return {"ok": False, "problems": [f"Not a JSON site pack: {e}"[:200]]}
    results = [investigate(site, a.asset) for a in site.alarms]
    return {"ok": True, "problems": [],
            "results": [f"{r['asset']}: {r['work_order']['priority']} {r['work_order']['title']}" for r in results]}


@app.post("/api/reset")
def reset() -> dict:
    LEDGER.reset()
    return {"status": "reset"}


if WEB.is_dir():
    app.mount("/", StaticFiles(directory=WEB, html=True), name="web")
