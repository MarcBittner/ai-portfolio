from functools import lru_cache
from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from .warehouse import build, definitions

STATIC = Path(__file__).parent / "static"

LOADS = {
    "clean": ("Normal night", None),
    "cents": ("New Stripe connector sends cents", [
        "Pause the new connector and keep the old one as the source.",
        "Divide amounts by 100 in the staging load, then run both connectors side by side and compare totals.",
        "Reload last night's payments and run every test again.",
    ]),
    "duplicate": ("Stripe page loaded twice", [
        "Delete the rows from the retried batch.",
        "Reload last night's payments, keyed on payment id.",
        "Run every test again.",
    ]),
    "renamed": ("NetSuite renamed the amount column", [
        "Map the new column name in the connector.",
        "Reload last night's invoices.",
        "Run every test again.",
    ]),
    "stale": ("Gong sync stopped three days ago", [
        "Reconnect the Gong sync and backfill from the last loaded day.",
        "Run every test again.",
    ]),
}


class Decision(BaseModel):
    source: str = Field(max_length=20)
    source_key: str = Field(max_length=20)
    sf_id: str = Field(max_length=20)


class Request(BaseModel):
    load: str = Field(default="clean", pattern="^(clean|cents|duplicate|renamed|stale)$")
    decisions: list[Decision] = Field(default_factory=list, max_length=20)


@lru_cache(maxsize=64)
def cached(load, decisions):
    return build(load, decisions)


def state(load, decisions):
    result = cached(load, decisions)
    blockers = [t for t in result["tests"] if t["failures"] and t["severity"] == "error"]
    bad_load = load != "clean" and bool(blockers)
    shown = cached("clean", decisions) if bad_load else result
    title, recovery = LOADS[load]
    return {
        **{k: shown[k] for k in ("tieout", "practices", "differences", "records")},
        "tests": result["tests"],
        "published": not blockers,
        "showing_last_good": bad_load,
        "load": {"id": load, "title": title, "recovery": recovery},
        "warnings": [t["name"] for t in result["tests"] if t["failures"] and t["severity"] == "warn"],
    }


app = FastAPI(title="Practice Customer360", description="Customer model, identity matching and ARR tie-out.")


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/")
def home():
    return FileResponse(STATIC / "index.html")


@app.get("/api/meta")
def meta():
    return {"loads": [{"id": k, "title": v[0]} for k, v in LOADS.items()], "definitions": definitions()}


@app.post("/api/build")
def run_build(request: Request):
    decisions = tuple(sorted({(d.source, d.source_key, d.sf_id) for d in request.decisions}))
    return state(request.load, decisions)
