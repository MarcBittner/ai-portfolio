from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel

from . import baseline, data, fleet, triage
from .evaluate import run as run_eval
from .qualify import qualify

app = FastAPI(title="gpu-npi-fleet-health", version="0.1.0")
STATIC = Path(__file__).parent / "static"


@lru_cache(maxsize=1)
def base() -> dict[str, Any]:
    return baseline.learn(data.golden())


def _visitor(req: Request) -> str:
    fwd = req.headers.get("x-forwarded-for", "")
    return fwd.split(",")[0].strip() or (req.client.host if req.client else "")


def _lot_ticket(lot_name: str, gid: str) -> dict[str, Any]:
    if lot_name not in data.LOTS:
        raise HTTPException(404, f"unknown lot {lot_name}")
    for r in qualify(data.lot(lot_name), base())["gpus"]:
        if r["id"] == gid and r["class"]:
            return triage.lot_ticket(r, lot_name)
    raise HTTPException(404, f"{gid} has no finding in {lot_name}")


def _fleet_ticket(gid: str) -> dict[str, Any]:
    for r in fleet.scan(data.fleet(), base())["gpus"]:
        if r["id"] == gid and r["state"] != "healthy":
            return triage.fleet_ticket(r)
    raise HTTPException(404, f"{gid} is healthy or unknown")


class QualifyReq(BaseModel):
    lot: str = "lot-a"


class TicketReq(BaseModel):
    source: str
    id: str
    use_llm: bool = False


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/api/baseline")
def get_baseline() -> dict[str, Any]:
    return {"sku": data.SKU, **base()}


@app.get("/api/lots")
def lots() -> list[dict[str, str]]:
    return [{"name": k, "title": v["title"]} for k, v in data.LOTS.items()]


@app.post("/api/qualify")
def post_qualify(req: QualifyReq) -> dict[str, Any]:
    if req.lot not in data.LOTS:
        raise HTTPException(404, f"unknown lot {req.lot}")
    return qualify(data.lot(req.lot), base())


@app.get("/api/fleet")
def get_fleet() -> dict[str, Any]:
    return fleet.scan(data.fleet(), base())


@app.post("/api/ticket")
def post_ticket(req: TicketReq, request: Request) -> dict[str, Any]:
    t = _fleet_ticket(req.id) if req.source == "fleet" else _lot_ticket(req.source, req.id)
    if req.use_llm:
        t["summary"] = triage.summarise(t, _visitor(request))
    else:
        t["summary"] = {"text": triage.offline_summary(t), "source": "offline rules (model not requested)"}
    return t


@app.get("/api/eval")
def get_eval() -> dict[str, Any]:
    return run_eval()


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")
