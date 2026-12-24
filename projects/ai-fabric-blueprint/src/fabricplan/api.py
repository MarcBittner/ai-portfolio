from __future__ import annotations

from pathlib import Path
from typing import Annotated

from fastapi import Depends, FastAPI, HTTPException, Query
from fastapi.responses import FileResponse, PlainTextResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import blueprint, bringup, topology
from .topology import Spec

WEB = Path(__file__).parent / "web"
app = FastAPI(title="AI fabric blueprint")


@app.exception_handler(ValueError)
def bad_value(_, exc: ValueError):
    return Response(content=f'{{"detail":"{exc}"}}', status_code=422, media_type="application/json")


def spec_from(
    gpus: int = 1024,
    platform: str = "roce-400",
    design: str = "rail",
    oversub: int = 1,
    host_run_m: int = 30,
    uplink_run_m: int = 100,
) -> Spec:
    try:
        return Spec(gpus, platform, design, oversub, host_run_m, uplink_run_m)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc


SiteSpec = Annotated[Spec, Depends(spec_from)]


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/api/platforms")
def platforms():
    return [{"key": p.key, "label": p.label} for p in topology.PLATFORMS.values()]


@app.get("/api/design")
def design(spec: SiteSpec):
    f = topology.size(spec)
    return {
        "summary": topology.summary(f),
        "reasons": topology.reasons(f),
        "compare": topology.compare(spec),
        "growth": topology.growth(spec),
    }


@app.get("/api/blueprint")
def plan(spec: SiteSpec):
    return {
        "bom": blueprint.bill_of_materials(spec),
        "addressing": blueprint.addressing(spec),
        "devices": blueprint.devices(spec),
    }


@app.get("/api/ports")
def ports(device: str, spec: SiteSpec):
    rows = blueprint.local_view(blueprint.links_of(spec, device), device)
    if not rows:
        raise HTTPException(404, "no such device in this blueprint")
    return [
        {"port": port, "neighbor": peer, "neighbor_port": peer_port, "speed": x.speed, "media": x.media}
        for port, peer, peer_port, x in rows
    ]


@app.get("/api/config", response_class=PlainTextResponse)
def config(device: str, spec: SiteSpec):
    return blueprint.switch_config(spec, device)


def download(text: str, name: str, kind: str) -> Response:
    headers = {"Content-Disposition": f'attachment; filename="{name}"', "Cache-Control": "private, no-store"}
    return Response(text, media_type=kind, headers=headers)


@app.get("/api/export/portmap")
def export_port_map(spec: SiteSpec):
    return download(blueprint.port_map_csv(spec), "port-map.csv", "text/csv")


@app.get("/api/export/inventory")
def export_inventory(spec: SiteSpec):
    return download(blueprint.ansible_inventory(spec), "inventory.yml", "text/yaml")


class Walk(BaseModel):
    device: str = Field(max_length=64)
    text: str = Field(max_length=40_000)
    min_rx: float = Field(bringup.DEFAULT_MIN_RX_DBM, ge=-30, le=5)


@app.post("/api/bringup/check")
def bringup_check(walk: Walk, spec: SiteSpec):
    return bringup.check(spec, walk.device, walk.text, walk.min_rx)


@app.get("/api/bringup/sample", response_class=PlainTextResponse)
def bringup_sample(spec: SiteSpec, device: Annotated[str, Query(max_length=64)]):
    return bringup.sample(spec, device)


@app.get("/")
def index():
    return FileResponse(WEB / "index.html")


app.mount("/static", StaticFiles(directory=WEB), name="static")
