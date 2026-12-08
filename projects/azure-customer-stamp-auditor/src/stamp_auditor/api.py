from __future__ import annotations

from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field, ValidationError

from . import checks, drill, explain, fleet, llm, onboard
from .evaluate import run as run_eval

app = FastAPI(title="azure-customer-stamp-auditor", version="0.1.0")
STATIC = Path(__file__).parent / "static"
_eval: dict[str, Any] = {}


class FleetReq(BaseModel):
    fleet: dict[str, Any]


class OnboardReq(FleetReq):
    customer: str = Field(max_length=60)
    region: str = Field(max_length=30)


class DrillReq(FleetReq):
    customer: str = Field(max_length=60)


class ExplainReq(FleetReq):
    item: str = Field(max_length=120)
    audience: str = "security"
    use_llm: bool = False


def _fleet(d: dict[str, Any]) -> fleet.Fleet:
    try:
        return fleet.Fleet(**d)
    except ValidationError as e:
        loc = ".".join(str(x) for x in e.errors()[0]["loc"])
        raise HTTPException(400, f"fleet error at {loc}: {e.errors()[0]['msg']}") from None


def _stamp(f: fleet.Fleet, customer: str) -> fleet.Stamp:
    s = next((x for x in f.stamps if x.customer == customer), None)
    if s is None:
        raise HTTPException(404, "unknown customer")
    return s


def _visitor(req: Request) -> str:
    fwd = req.headers.get("x-forwarded-for", "")
    return fwd.split(",")[0].strip() or (req.client.host if req.client else "")


@app.get("/health")
def health() -> dict[str, Any]:
    return {"ok": True, "llm_gateway": llm.enabled()}


@app.get("/api/sample")
def sample() -> dict[str, Any]:
    return {"fleet": fleet.sample_fleet(), "regions": sorted(fleet.PAIRS)}


@app.post("/api/audit")
def audit(req: FleetReq) -> dict[str, Any]:
    f = _fleet(req.fleet)
    found = checks.check_fleet(f)
    return {"summary": checks.summary(f, found), "findings": found}


@app.post("/api/onboard")
def onboard_ep(req: OnboardReq) -> dict[str, Any]:
    try:
        return onboard.onboard(_fleet(req.fleet), req.customer, req.region)
    except onboard.OnboardError as e:
        raise HTTPException(400, str(e)) from None


@app.post("/api/drill")
def drill_ep(req: DrillReq) -> dict[str, Any]:
    f = _fleet(req.fleet)
    return drill.run(_stamp(f, req.customer))


@app.post("/api/explain")
def explain_ep(req: ExplainReq, request: Request) -> dict[str, Any]:
    f = _fleet(req.fleet)
    if req.item.startswith("drill:"):
        item: dict[str, Any] | None = drill.run(_stamp(f, req.item[6:]))
    else:
        item = next((x for x in checks.check_fleet(f) if x["id"] == req.item), None)
    if item is None:
        raise HTTPException(404, "unknown item")
    return explain.explain(item, req.audience, req.use_llm, _visitor(request))


@app.get("/api/eval")
def eval_ep() -> dict[str, Any]:
    if "r" not in _eval:
        _eval["r"] = run_eval()
    return _eval["r"]


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")
